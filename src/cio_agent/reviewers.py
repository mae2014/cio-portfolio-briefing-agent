"""Reviewer identity, roles and separation of duties (SEC-008, Package B2). Active from the owner's decisions B-D1 to
B-D6 of 21 Dec 2026 (docs/security/SEC-B2-IDENTITY.md), one way and per workspace: once a workspace holds a reviewer
register, its decisions are signed (cio_agent.signing) and self-declared decisions are refused.

Two chained registers (cio_agent.ledger), every line signed:

- ``reviewers.jsonl`` (one per workspace): who may sign, with which key and roles, since which line. Its first line,
  GENESIS, is signed by the first OWNER; its fingerprint, kept outside this computer, is the anchor of trust.
- a decision register, from its SIGNING_STARTS line on: signed decisions. Lines before it stay SELF_DECLARED, untouched.

The rules are applied when a line is written and again, on the whole history, when a register is verified. So a line
written by another program that skipped them is found. A signature covers its purpose, the workspace, the review and
the exact line (``seq`` and ``prev`` included): it cannot be moved to another place.

Every signed line also carries an envelope: a random nonce, never seen before in its file, and an expiry at most
24 hours after the line's time. A signature is therefore bound to one request, one place in one file, one review and one
state of the reviewer register (B-D6, signed envelopes); a request that waited too long, or a register that moved, means
a new request.

Every signed line of a decision register also carries ``content``: the SHA-256 of the exact bytes of the saved review
(``run_output.json``) and, for a decision, of the item decided (canonical JSON). A review whose saved content changed
after a signature fails verification: an approval never carries over to content its signer did not see (F-04).

What it cannot do: tell apart two people who share one OS account (they reach the same keys; such registers are
refused, B-D5), or detect a complete rewrite of the workspace when no fingerprint was kept elsewhere.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import decisions, ledger

FILENAME = "reviewers.jsonl"
ROLES = ("OWNER", "PROPOSER", "APPROVER", "OBSERVER")
ASSURANCE = ("KEYCHAIN", "HARDWARE")
PROPOSALS = frozenset({"ESCALATE", "DEFER"})     # open or keep open an item: the maker
CLOSINGS = frozenset({"APPROVE", "REJECT"})      # close it: the checker
MAX_QUORUM = 5

_ID = re.compile(r"[a-z0-9][a-z0-9-]{1,39}\Z")
_WORKSPACE = re.compile(r"[0-9a-f]{32}\Z")
_ACCOUNT = re.compile(r"(uid:\d{1,10}|sid:S-[0-9-]{3,180})\Z")
_COMMON = {"seq", "prev", "kind", "by", "recordedAt", "envelope", "signature"}
_PERSON = {"reviewer", "name", "publicKey", "osAccount", "assurance", "roles"}
_POLICY = {"quorum", "sharedAccounts"}
_FIELDS = {
    "GENESIS": _COMMON | _PERSON | _POLICY | {"workspaceId"},
    "ENROL": _COMMON | _PERSON | {"possession"},
    "ROLE": _COMMON | {"reviewer", "roles"},
    "REVOKE": _COMMON | {"reviewer", "reason", "compromisedAfter"},
    "EXCEPTION": _COMMON | {"reviewer", "reason"},
    "POLICY": _COMMON | _POLICY,
}
_DECISION = {"seq", "prev", "item", "decision", "signer", "authorStatus", "recordedAt", "comment", "supersedes", "anchors",
             "register", "content", "envelope", "signature"}
_STARTS = {"seq", "prev", "kind", "signer", "recordedAt", "register", "content", "envelope", "signature"}
RUN_FILE = "run_output.json"
_NONCE = re.compile(r"[0-9a-f]{32}\Z")
_RUN = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")
_HEX64 = re.compile(r"[0-9a-f]{64}\Z")
MAX_TTL = timedelta(hours=24)
REQUEST = "cio-control-sign-request"
_UNSIGNED = base64.b64encode(bytes(64)).decode()     # stands for the signature while a request is checked, never written

Verify = Callable[[bytes, bytes, bytes], bool]
"""(public key, signature, signed bytes) -> valid"""
Sign = Callable[[bytes], bytes]


class Refused(ValueError):
    """The rules do not allow this line; nothing is written. ``code`` is stable, the text is for people."""

    def __init__(self, code: str, text: str) -> None:
        super().__init__(text)
        self.code = code


# ---------- signatures ----------

def canonical(record: dict) -> bytes:
    """The bytes the ledger writes, without the signature. No floating-point number: amounts are exact (LIQ-002)."""
    def exact(value: object) -> None:
        if isinstance(value, float):
            raise ValueError("A signed record holds no floating-point number")
        for inner in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
            exact(inner)
    exact(record)
    return json.dumps({k: v for k, v in record.items() if k != "signature"}, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def signed_bytes(purpose: str, workspace_id: str, scope: str, record: dict) -> bytes:
    """Purpose, workspace and scope (the review id, or ``-`` for the register) separate every use of a key."""
    if purpose not in ("decision", "reviewer", "possession") or not _WORKSPACE.match(workspace_id) or not scope or "\n" in scope:
        raise ValueError("Unknown signing context")
    return f"cio-control/{purpose}/v2\n{workspace_id}\n{scope}\n".encode() + canonical(record)


def ed25519_verify(key: bytes, signature: bytes, message: bytes) -> bool:
    """Ed25519 through the ``cryptography`` library, which is not a dependency yet (decision C-D2)."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(signature, message)
        return True
    except (InvalidSignature, ValueError):
        return False


def _b64(value: object, size: int) -> bytes | None:
    try:
        raw = base64.b64decode(value, validate=True) if isinstance(value, str) else b""
    except (binascii.Error, ValueError):
        return None
    return raw if len(raw) == size and base64.b64encode(raw).decode() == value else None   # one spelling only


def seal(purpose: str, workspace_id: str, scope: str, sign: Sign) -> Callable[[dict], dict]:
    return lambda record: {**record, "signature": base64.b64encode(sign(signed_bytes(purpose, workspace_id, scope, record))).decode()}


def _signed(record: dict, person: Person, purpose: str, workspace_id: str, scope: str, verify: Verify) -> bool:
    signature = _b64(record.get("signature"), 64)
    return signature is not None and verify(person.key, signature, signed_bytes(purpose, workspace_id, scope, record))


def digest(value: object) -> str:
    """SHA-256 of a JSON value in canonical form (sorted keys, no spaces, UTF-8). For the item a decision is about."""
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Content:
    """The saved review a decision register belongs to: the digest of its exact bytes and its items by id."""
    run: str
    items: dict

    def item_digest(self, item_id: object) -> str | None:
        found = self.items.get(item_id) if isinstance(item_id, str) else None
        return None if found is None else digest(found)


def read_content(review: Path) -> Content | None:
    """The saved review of ``review`` (workspace/reviews/<run id>), or None when it is missing or unreadable."""
    try:
        raw = (Path(review) / RUN_FILE).read_bytes()
        queue = json.loads(raw)["reviewQueue"]
        items = {item["id"]: item for item in queue}
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return Content(hashlib.sha256(raw).hexdigest(), items)


def _content_of(content: Content | None, item: str | None) -> dict:
    if content is None:
        raise Refused("CONTENT", "the saved review cannot be read, so no decision on it can be signed or verified")
    if item is None:
        return {"run": content.run}
    found = content.item_digest(item)
    if found is None:
        raise Refused("CONTENT", "this item is not in the saved review")
    return {"run": content.run, "item": found}


def _time(value: object) -> datetime:
    when = datetime.fromisoformat(value) if isinstance(value, str) else None
    if when is None or when.tzinfo is None:
        raise ValueError("a time needs a timezone")
    return when


def now_text(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds")


def stamp(now: datetime | None = None, ttl: timedelta = MAX_TTL) -> dict:
    """``recordedAt`` and a new envelope for a line about to be signed."""
    if not timedelta(minutes=1) <= ttl <= MAX_TTL:
        raise ValueError("A request is valid for 1 minute to 24 hours")
    when = _time(now_text(now))
    return {"recordedAt": now_text(when), "envelope": {"nonce": secrets.token_hex(16), "expiresAt": now_text(when + ttl)}}


def _envelope(record: dict, when: datetime, seen: frozenset[str] | set[str]) -> str:
    """The line's nonce, once its envelope is checked: a new nonce, an expiry after the line's time and within 24 h."""
    envelope = record["envelope"]
    if not isinstance(envelope, dict) or set(envelope) != {"nonce", "expiresAt"} or not isinstance(envelope["nonce"], str) \
            or not _NONCE.match(envelope["nonce"]):
        raise Refused("ENVELOPE", "the request envelope is not valid")
    expires = _time(envelope["expiresAt"])
    if not when < expires <= when + MAX_TTL:
        raise Refused("ENVELOPE", "a request expires after its time, and within 24 hours")
    if envelope["nonce"] in seen:
        raise Refused("REPLAY", "this request was already used")
    return envelope["nonce"]


def possession_bytes(workspace_id: str, record: dict) -> bytes:
    """What a new reviewer signs with their own key, on their own account, to prove they hold it (B2 enrolment)."""
    return signed_bytes("possession", workspace_id, record["reviewer"],
                        {k: record[k] for k in ("reviewer", "name", "publicKey", "osAccount", "assurance")})


# ---------- the reviewer register ----------

@dataclass(frozen=True)
class Person:
    id: str
    name: str
    key: bytes
    account: str
    assurance: str
    roles: frozenset[str]
    active: bool = True
    both: bool = False                       # an OWNER allowed to approve, by a written exception
    compromised_after: datetime | None = None
    sealed: dict | None = None               # REVOKE: each review's decision register as it stood then (F-03)


@dataclass(frozen=True)
class Register:
    """The people and rules after ``seq`` lines. ``history[k]`` is the state after line k + 1."""
    workspace_id: str = ""
    people: dict[str, Person] = field(default_factory=dict)
    quorum: int = 1
    shared_accounts: bool = False
    seq: int = 0
    time: datetime | None = None
    nonces: frozenset[str] = frozenset()
    genesis_seal: dict | None = None         # GENESIS: each review's decision register when signing began (F-05)

    def shared(self, person: Person, *, ever: bool = False) -> bool:
        """Another active reviewer (``ever``: any reviewer, revoked ones included) uses the same OS account."""
        return any(p.account == person.account and p.id != person.id and (ever or p.active) for p in self.people.values())

    def same(self, person: Person, others: tuple[str, ...]) -> bool:
        """``person`` is one of ``others``, or uses the OS account of one: the same person with a new key, for example."""
        return any(o == person.id or (not self.shared_accounts and self.people[o].account == person.account) for o in others)

    def owners(self) -> list[Person]:
        return [p for p in self.people.values() if p.active and "OWNER" in p.roles]


def _roles(value: object) -> frozenset[str]:
    if not isinstance(value, list) or not value or value != sorted(set(value) & set(ROLES)):
        raise Refused("BAD_ROLES", f"roles must be a sorted list from {', '.join(ROLES)}")
    return frozenset(value)


def _policy(record: dict) -> dict:
    if type(record["quorum"]) is not int or not 1 <= record["quorum"] <= MAX_QUORUM or type(record["sharedAccounts"]) is not bool:
        raise Refused("BAD_POLICY", f"quorum is 1 to {MAX_QUORUM}; sharedAccounts is true or false")
    if record["sharedAccounts"]:
        raise Refused("SHARED_ACCOUNT", "reviewers sharing an OS account are refused (B-D5): signatures could not tell them apart")
    return {"quorum": record["quorum"], "shared_accounts": record["sharedAccounts"]}


def _person(record: dict, state: Register) -> Person:
    key = _b64(record["publicKey"], 32)
    if not isinstance(record["reviewer"], str) or not _ID.match(record["reviewer"]):
        raise Refused("BAD_REVIEWER", "a reviewer id is 2 to 40 lower-case letters, digits or hyphens")
    if key is None or not isinstance(record["osAccount"], str) or not _ACCOUNT.match(record["osAccount"]) or record["assurance"] not in ASSURANCE:
        raise Refused("BAD_REVIEWER", "the key, the OS account or the assurance level is not valid")
    name = decisions._clean(record["name"], "Name", decisions.MAX_AUTHOR)
    if not name or name != record["name"]:
        raise Refused("BAD_REVIEWER", "a name is required, without spaces around it")
    if record["reviewer"] in state.people or any(p.key == key for p in state.people.values()):
        raise Refused("ALREADY_ENROLLED", "this reviewer id or this key is already in the register; neither is ever reused")
    return Person(record["reviewer"], name, key, record["osAccount"], record["assurance"], _roles(record["roles"]))


def _reason(record: dict) -> None:
    if not decisions._clean(record["reason"], "Reason", decisions.MAX_COMMENT, multiline=True):
        raise Refused("REASON_REQUIRED", "a reason is required")


def _sealed(value: object) -> dict:
    """A REVOKE line's ``sealed``: {run id: {count, head}} of every review's decision register when it was written."""
    if not isinstance(value, dict) or not all(
            isinstance(k, str) and _RUN.match(k) and isinstance(v, dict) and set(v) == {"count", "head"}
            and type(v["count"]) is int and v["count"] >= 0 and isinstance(v["head"], str) and _HEX64.match(v["head"])
            for k, v in value.items()):
        raise Refused("BAD_LINE", "the decision registers sealed by this revocation are not valid")
    return dict(value)


def seal_reviews(workspace: Path) -> dict:
    """Every review's decision register as it stands: {run id: {count, head}}. Written into a REVOKE line, it makes any
    later line signed by the revoked reviewer detectable, whatever date it claims (F-03)."""
    sealed = {}
    for path in sorted((Path(workspace) / "reviews").glob(f"*/{decisions.FILENAME}")):
        if _RUN.match(path.parent.name):
            state = ledger.verify_file(path, lambda *a: None)
            sealed[path.parent.name] = {"count": state["count"], "head": state["head"]}
    return sealed


def advance(state: Register, record: dict, verify: Verify, *, check_signature: bool = True) -> Register:
    """The register after ``record``, or Refused. Used to write a line and to verify every line. ``check_signature``
    False only checks a request before it is signed; the proof of possession is still checked."""
    kind = record.get("kind")
    fields = _FIELDS.get(kind, set()) | ({"sealed"} if kind in ("GENESIS", "REVOKE") and "sealed" in record else set())
    if kind not in _FIELDS or set(record) != fields or not isinstance(record["by"], str):
        raise Refused("BAD_LINE", "unexpected record structure")
    if (kind == "GENESIS") != (state.seq == 0):
        raise Refused("GENESIS", "the register starts with one GENESIS line, and has only one")
    when = _time(record["recordedAt"])
    if state.time is not None and when < state.time:
        raise Refused("TIME", "a line cannot be older than the line before it")
    step = {"seq": state.seq + 1, "time": when, "nonces": state.nonces | {_envelope(record, when, state.nonces)}}
    if kind == "GENESIS":
        if not isinstance(record["workspaceId"], str) or not _WORKSPACE.match(record["workspaceId"]):
            raise Refused("BAD_LINE", "the workspace id is not valid")
        first = _person(record, state)
        if first.roles != {"OWNER"} or record["by"] != first.id:
            raise Refused("GENESIS", "the first reviewer is an OWNER only, and signs the line")
        if check_signature and not _signed(record, first, "reviewer", record["workspaceId"], "-", verify):
            raise Refused("BAD_SIGNATURE", "the signature does not match")
        return Register(record["workspaceId"], {first.id: first}, **_policy(record), **step,
                        genesis_seal=_sealed(record["sealed"]) if "sealed" in record else None)

    signer = state.people.get(record["by"])
    if signer is None or not signer.active or "OWNER" not in signer.roles:
        raise Refused("NOT_OWNER", "only an active OWNER changes the register")
    if check_signature and not _signed(record, signer, "reviewer", state.workspace_id, "-", verify):
        raise Refused("BAD_SIGNATURE", "the signature does not match")
    if kind == "POLICY":
        return replace(state, **_policy(record), **step)
    if kind == "ENROL":
        person = _person(record, state)
        proof = _b64(record["possession"], 64)
        if proof is None or not verify(person.key, proof, possession_bytes(state.workspace_id, record)):
            raise Refused("POSSESSION", "the new reviewer's own key did not sign this enrolment (proof of possession)")
        if state.shared(person):
            raise Refused("SHARED_ACCOUNT", "an active reviewer already uses this OS account (B-D5)")
        if {"OWNER", "APPROVER"} <= person.roles:
            raise Refused("OWNER_APPROVER", "an OWNER is not an APPROVER without a written exception by another OWNER")
        return replace(state, people={**state.people, person.id: person}, **step)

    subject = state.people.get(record["reviewer"]) if isinstance(record["reviewer"], str) else None
    if subject is None or not subject.active:
        raise Refused("UNKNOWN_REVIEWER", "this reviewer is not active in the register")
    if subject.id == signer.id:
        raise Refused("OWN_ROLE", "nobody changes their own roles, exception or revocation")
    if kind == "EXCEPTION":
        _reason(record)
        changed = replace(subject, both=True)
    elif kind == "ROLE":
        roles = _roles(record["roles"])
        if {"OWNER", "APPROVER"} <= roles and not subject.both:
            raise Refused("OWNER_APPROVER", "an OWNER is not an APPROVER without a written exception by another OWNER")
        changed = replace(subject, roles=roles)
    else:
        _reason(record)
        after = record["compromisedAfter"]
        changed = replace(subject, active=False, compromised_after=None if after is None else _time(after),
                          sealed=_sealed(record["sealed"]) if "sealed" in record else None)
    new = replace(state, people={**state.people, subject.id: changed}, **step)
    if not new.owners():       # cannot happen while nobody acts on themselves; kept if that rule ever changes
        raise Refused("LAST_OWNER", "the last OWNER cannot be removed")
    return new


class _RegisterReplay:
    """The reviewer register, line by line."""

    def __init__(self, verify: Verify) -> None:
        self.verify, self.history, self.refusal = verify, [], None

    def check(self, record: dict, seq: int, earlier: list[dict]) -> str | None:
        try:
            if type(record.get("seq")) is not int or record["seq"] != seq:
                raise Refused("BAD_LINE", f"sequence number is not {seq}")
            self.history.append(advance(self.history[-1] if self.history else Register(), record, self.verify))
        except (ValueError, TypeError) as exc:      # Refused is a ValueError
            self.refusal = exc
            return str(exc)
        return None


def _as_written(state: dict) -> dict:
    """Every signed line must be spelled exactly as this program writes it. A repeated key or another spacing could
    otherwise show one thing to this program and another to a different reader, under a valid signature."""
    for n, (record, head) in enumerate(zip(state["records"], state["heads"]), start=1):
        if "signature" in record:
            line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            if hashlib.sha256(line).hexdigest() != head:
                return {**state, "ok": False, "error": f"Line {n} is not written in the signed form", "line": n}
    return state


def read_register(workspace: Path, verify: Verify = ed25519_verify, anchor: str | None = None) -> dict:
    """The verified register: the ledger state, plus ``history`` (one Register per line) and ``anchored``.

    ``anchor`` is the GENESIS fingerprint kept outside this computer. Without it a register can only be said to be
    consistent, never to be the original: ``anchored`` is then None."""
    replay = _RegisterReplay(verify)
    state = _as_written(ledger.verify_file(Path(workspace) / FILENAME, replay.check))
    state = {**state, "history": replay.history[:state["count"]], "anchored": None}
    if anchor is not None:
        state["anchored"] = bool(state["heads"]) and state["heads"][0] == anchor.lower()
        if state["ok"] and not state["anchored"]:
            state.update(ok=False, error="The register does not start with the expected GENESIS line: it was replaced", line=1)
    return state


def append_register(workspace: Path, record: dict, sign: Sign, verify: Verify = ed25519_verify, now: datetime | None = None) -> dict:
    """Add one signed line (``kind``, ``by`` and the fields of that kind). Refused if a rule does not allow it."""
    state = read_register(workspace, verify)
    if not state["ok"]:
        raise ledger.ChainError(state["error"])
    workspace_id = state["history"][-1].workspace_id if state["history"] else record.get("workspaceId")
    if not isinstance(workspace_id, str) or not _WORKSPACE.match(workspace_id):
        raise Refused("GENESIS", "the register starts with a GENESIS line that names its workspace")
    replay = _RegisterReplay(verify)
    try:
        return ledger.append(Path(workspace) / FILENAME, lambda _: {**record, **stamp(now)}, replay.check,
                             seal("reviewer", workspace_id, "-", sign))
    except ValueError as exc:
        raise replay.refusal or exc from exc


# ---------- decisions ----------

@dataclass(frozen=True)
class Item:
    """One review item: OPEN -> PROPOSED -> APPROVED or REJECTED. A new proposal after that opens a new round."""
    state: str = "OPEN"
    makers: tuple[str, ...] = ()
    approvals: tuple[str, ...] = ()


def decide(item: Item, decision: str, signer: Person, register: Register) -> Item:
    """The item after ``decision`` by ``signer``, or Refused. The whole of the separation of duties is here."""
    if not signer.active:
        raise Refused("REVOKED", "this reviewer is revoked")
    if register.shared(signer) and not register.shared_accounts:
        raise Refused("SHARED_ACCOUNT", "this reviewer shares an OS account with another: signatures cannot tell them apart")
    if decision in PROPOSALS:
        if "PROPOSER" not in signer.roles:
            raise Refused("NOT_PROPOSER", f"{decision} needs the PROPOSER role")
        if item.state == "PROPOSED":         # another proposal in the same round: approvals so far were for the earlier one
            return Item("PROPOSED", (*item.makers, *(() if signer.id in item.makers else (signer.id,))))
        return Item("PROPOSED", (signer.id,))
    if decision not in CLOSINGS:
        raise Refused("BAD_DECISION", "unknown decision")
    if "APPROVER" not in signer.roles:
        raise Refused("NOT_APPROVER", f"{decision} needs the APPROVER role")
    if item.state != "PROPOSED":
        raise Refused("NOT_PROPOSED", "there is no open proposal on this item: another person proposes first")
    if register.same(signer, item.makers):
        raise Refused("MAKER_CHECKER", "the person who proposed cannot approve or reject")
    if register.same(signer, item.approvals):
        raise Refused("ALREADY_APPROVED", "this reviewer has already approved: the quorum counts different people")
    if decision == "REJECT":
        return replace(item, state="REJECTED")
    approvals = (*item.approvals, signer.id)
    return replace(item, approvals=approvals, state="APPROVED" if len(approvals) >= register.quorum else "PROPOSED")


class _Replay:
    """The state of a decision register, line by line, checked against the reviewer register."""

    def __init__(self, register: dict, run_id: str, item_ids: set[str], verify: Verify, content: Content | None = None) -> None:
        if not register["ok"] or not register["history"]:
            raise ledger.ChainError(f"The reviewer register fails verification ({register['error'] or 'it is empty'})")
        self.register, self.run_id, self.item_ids, self.verify = register, run_id, item_ids, verify
        self.content = content
        self.items: dict[str, Item] = {}
        self.latest: dict[str, int] = {}
        self.started = False
        self.time: datetime | None = None
        self.cited = 0
        self.nonces: set[str] = set()
        self.check_signature = True
        self.refusal: Exception | None = None

    def _people(self, record: dict, when: datetime) -> Register:
        """The reviewer register as it stood when the line was written. Citing an older state, to act with a role
        since withdrawn, is refused: no register line after the cited one may be older than the decision."""
        cited, history, heads = record["register"], self.register["history"], self.register["heads"]
        if (not isinstance(cited, dict) or set(cited) != {"seq", "head"} or type(cited["seq"]) is not int
                or not 1 <= cited["seq"] <= len(history) or cited["head"] != heads[cited["seq"] - 1]):
            raise Refused("REGISTER", "the reviewer register this line refers to is not the one in the workspace")
        if cited["seq"] < self.cited or when < history[cited["seq"] - 1].time:
            raise Refused("REGISTER", "this line refers to a state of the reviewer register that does not fit its time")
        if cited["seq"] < len(history) and history[cited["seq"]].time < when:
            raise Refused("REGISTER", "the reviewer register had already changed when this line was written")
        self.cited = cited["seq"]
        return history[cited["seq"] - 1]

    def step(self, record: dict, seq: int) -> None:
        if not isinstance(record, dict) or record.get("signature") is None:
            if self.started:
                raise Refused("DOWNGRADE", "an unsigned line after signing started")
            problem = decisions._record_problem(record, seq, self.latest, self.item_ids)
            if problem:
                raise Refused("BAD_LINE", problem)
            genesis = self.register["history"][0]                                     # F-05
            written_after = genesis.genesis_seal is not None and seq > genesis.genesis_seal.get(self.run_id, {"count": 0})["count"]
            if written_after or _time(record["recordedAt"]) > genesis.time:
                raise Refused("DOWNGRADE", "a self-declared line written or dated after this workspace started signing: from "
                                           "GENESIS on, every decision is signed")
            self.latest[record["item"]] = seq
            return
        starts = record.get("kind") == "SIGNING_STARTS"
        if set(record) != (_STARTS if starts else _DECISION) or type(record["seq"]) is not int or record["seq"] != seq:
            raise Refused("BAD_LINE", "unexpected record structure")
        if starts == self.started:
            raise Refused("SIGNING", "signing starts once, before the first signed decision")
        when = _time(record["recordedAt"])
        if self.time is not None and when < self.time:
            raise Refused("TIME", "a line cannot be older than the signed line before it")
        nonce = _envelope(record, when, self.nonces)
        people = self._people(record, when)
        signer = people.people.get(record["signer"]) if isinstance(record["signer"], str) else None
        if signer is None:
            raise Refused("UNKNOWN_REVIEWER", "the signer is not in the reviewer register")
        now = self.register["history"][-1].people.get(signer.id)
        if now is not None and now.sealed is not None and seq > now.sealed.get(self.run_id, {"count": 0})["count"]:
            raise Refused("REVOKED", "this line was written after its signer's revocation, whatever date it gives")
        self.nonces.add(nonce)
        if self.check_signature and not _signed(record, signer, "decision", people.workspace_id, self.run_id, self.verify):
            raise Refused("BAD_SIGNATURE", "the signature does not match")
        if record["content"] != _content_of(self.content, None if starts else record["item"]):
            raise Refused("CONTENT", "the saved review changed after this line was signed: its decision does not apply to it")
        if starts:
            if not signer.active or "OWNER" not in signer.roles:
                raise Refused("NOT_OWNER", "only an active OWNER starts signing")
            self.started, self.time = True, when
            return
        request = decisions.parse_request({"item": record["item"], "decision": record["decision"], "author": signer.name,
                                           "comment": record["comment"]}, self.item_ids)
        anchors = record["anchors"]
        if (record["authorStatus"] != "SIGNED" or request["comment"] != record["comment"]
                or record["supersedes"] != self.latest.get(record["item"]) or not isinstance(anchors, dict)
                or set(anchors) != set(decisions.ANCHORS)
                or not all(isinstance(v, str) and decisions.HEX64.match(v) for v in anchors.values())):
            raise Refused("BAD_LINE", "unexpected record content")
        self.items[record["item"]] = decide(self.items.get(record["item"], Item()), record["decision"], signer, people)
        self.latest[record["item"]] = seq
        self.time = when

    def check(self, record: dict, seq: int, earlier: list[dict]) -> str | None:
        """For the ledger, which calls it once per line, in order."""
        try:
            self.step(record, seq)
        except (ValueError, TypeError, KeyError) as exc:
            self.refusal = exc
            return str(exc)
        return None


def verify_decisions(review: Path, register: dict, item_ids: set[str], verify: Verify = ed25519_verify) -> dict:
    """The ledger state of a decision register, plus ``items`` (state per item), ``signedFrom``, and ``disputed``: the
    lines signed with a key after the time it is reported compromised. They are shown, never removed."""
    review = Path(review)
    replay = _Replay(register, review.name, item_ids, verify, read_content(review))
    state = _as_written(ledger.verify_file(review / decisions.FILENAME, replay.check))
    signed = [r for r in state["records"] if "signature" in r]
    people = register["history"][-1].people
    disputed = [r["seq"] for r in signed if (after := people[r["signer"]].compromised_after) and _time(r["recordedAt"]) > after]
    # F-07: each OS account is declared by the reviewer's own program, not attested by the system. Distinct accounts
    # are therefore reported as DECLARED_SEPARATE, never as enforced: one person holding two keys passes this check.
    separation = "NOT_ENFORCEABLE" if any(register["history"][-1].shared(people[r["signer"]], ever=True) for r in signed) else "DECLARED_SEPARATE"
    return {**state, "items": replay.items, "signedFrom": signed[0]["seq"] if signed else None, "disputed": disputed,
            "separation": separation if signed else None}


def _append(review: Path, register: dict, item_ids: set[str], build: Callable[[list], dict], sign: Sign, verify: Verify) -> dict:
    review = Path(review)
    before = verify_decisions(review, register, item_ids, verify)
    if not before["ok"]:
        raise ledger.ChainError(before["error"])
    replay = _Replay(register, review.name, item_ids, verify, read_content(review))
    try:
        return ledger.append(review / decisions.FILENAME, build, replay.check,
                             seal("decision", register["history"][-1].workspace_id, review.name, sign))
    except ledger.LedgerFull as exc:
        raise Refused("FULL", "The decision register has reached its size limit") from exc
    except ValueError as exc:
        raise replay.refusal or exc from exc


def start_signing(review: Path, register: dict, item_ids: set[str], signer: str, sign: Sign, verify: Verify = ed25519_verify,
                  now: datetime | None = None) -> dict:
    """From this line on, only signed decisions. One way."""
    return _append(review, register, item_ids, _starts(review, register, signer, now), sign, verify)


def _starts(review: Path, register: dict, signer: str, now: datetime | None, ttl: timedelta = MAX_TTL) -> Callable[[list], dict]:
    return lambda _: {"kind": "SIGNING_STARTS", "signer": signer, **stamp(now, ttl),
                      "register": {"seq": register["count"], "head": register["head"]},
                      "content": _content_of(read_content(review), None)}


def append_signed(review: Path, register: dict, item_ids: set[str], request: dict, signer: str, sign: Sign,
                  verify: Verify = ed25519_verify, now: datetime | None = None) -> dict:
    """Record a signed decision: ``request`` is {item, decision, comment}. Refused, with nothing written, if a rule of
    the register, the maker-checker rule or the quorum does not allow it."""
    return _append(review, register, item_ids, _decision(review, register, request, signer, now), sign, verify)


def _decision(review: Path, register: dict, request: dict, signer: str, now: datetime | None,
              ttl: timedelta = MAX_TTL) -> Callable[[list], dict]:
    def build(earlier: list[dict]) -> dict:
        previous = [r["seq"] for r in earlier if r.get("item") == request["item"]]
        return {"item": request["item"], "decision": request["decision"], "comment": request.get("comment", ""), "signer": signer,
                "authorStatus": "SIGNED", **stamp(now, ttl), "supersedes": previous[-1] if previous else None,
                "anchors": decisions.anchors(Path(review)), "register": {"seq": register["count"], "head": register["head"]},
                "content": _content_of(read_content(review), request["item"])}
    return build


# ---------- signed envelopes (B-D6): prepared here, signed on the reviewer's own account, submitted here ----------

def prepare_register(workspace: Path, record: dict, verify: Verify = ed25519_verify, now: datetime | None = None,
                     ttl: timedelta = MAX_TTL) -> dict:
    """A request to sign one line of the reviewer register: ``record`` is ``kind``, ``by`` and that kind's fields. Every
    rule but the signature is checked now, so a request that could not be written is never sent to be signed."""
    workspace = Path(workspace)
    state = read_register(workspace, verify)
    if not state["ok"]:
        raise ledger.ChainError(state["error"])
    history = state["history"]
    workspace_id = history[-1].workspace_id if history else record.get("workspaceId")
    if not isinstance(workspace_id, str) or not _WORKSPACE.match(workspace_id):
        raise Refused("GENESIS", "the register starts with a GENESIS line that names its workspace")
    line = {**record, **stamp(now, ttl), "seq": state["count"] + 1, "prev": state["head"]}
    if record.get("kind") in ("GENESIS", "REVOKE") and "sealed" not in record:
        line["sealed"] = seal_reviews(workspace)
    advance(history[-1] if history else Register(), {**line, "signature": _UNSIGNED}, verify, check_signature=False)
    return {"format": REQUEST, "version": 1, "purpose": "reviewer", "workspaceId": workspace_id, "scope": "-",
            "signer": record["by"], "record": line, "register": {"seq": state["count"], "head": state["head"]}}


def prepare_decision(review: Path, register: dict, item_ids: set[str], signer: str, request: dict | None = None,
                     verify: Verify = ed25519_verify, now: datetime | None = None, ttl: timedelta = MAX_TTL) -> dict:
    """A request to sign one line of a review's decision register: a decision (``request`` = {item, decision, comment})
    or, with ``request`` None, the SIGNING_STARTS line of that review."""
    review = Path(review)
    content = read_content(review)
    replay = _Replay(register, review.name, item_ids, verify, content)
    state = _as_written(ledger.verify_file(review / decisions.FILENAME, replay.check))
    if not state["ok"]:
        raise ledger.ChainError(state["error"])
    build = _starts(review, register, signer, now, ttl) if request is None else _decision(review, register, request, signer, now, ttl)
    line = {**build(state["records"]), "seq": state["count"] + 1, "prev": state["head"]}
    replay.check_signature = False
    replay.step({**line, "signature": _UNSIGNED}, line["seq"])
    shown = {} if request is None else {"subject": content.items[line["item"]]}    # what the signer reads before signing
    return {"format": REQUEST, "version": 1, "purpose": "decision", "workspaceId": register["history"][-1].workspace_id,
            "scope": review.name, "signer": signer, "record": line, "register": line["register"],
            "decisions": {"count": state["count"], "head": state["head"]}, **shown}


def _last_signed_decision(workspace: Path) -> datetime | None:
    """The latest time of a signed line in any review of this workspace (read under the register's lock: every signed
    decision is written while that lock is held, see ``submit``). Damaged lines are left to verification."""
    latest = None
    for path in sorted((Path(workspace) / "reviews").glob(f"*/{decisions.FILENAME}")):
        for raw in path.read_bytes().splitlines():
            try:
                record = json.loads(raw)
                when = _time(record["recordedAt"]) if isinstance(record, dict) and "signature" in record else None
            except (ValueError, KeyError, TypeError):
                continue
            if when is not None and (latest is None or when > latest):
                latest = when
    return latest


def _request(value: object) -> dict:
    if (not isinstance(value, dict) or value.get("format") != REQUEST or value.get("version") != 1
            or value.get("purpose") not in ("reviewer", "decision") or not isinstance(value.get("record"), dict)
            or not isinstance(value.get("workspaceId"), str) or not _WORKSPACE.match(value["workspaceId"])
            or not isinstance(value.get("scope"), str) or not isinstance(value.get("signer"), str)):
        raise Refused("BAD_REQUEST", "this is not a CIO Control signing request")
    record = value["record"]
    if record.get("by", record.get("signer")) != value["signer"]:
        raise Refused("BAD_REQUEST", "the request names another signer than its line")
    return value


def check_subject(request: dict, run: bytes | None = None) -> None:
    """On the signer's side: the item shown is the item whose digest the line carries; with ``run`` (the bytes of the
    saved review, when the signer has it), the line's review digest is that file's and the item is the file's item."""
    if request["purpose"] != "decision" or request["record"].get("kind") == "SIGNING_STARTS":
        if run is not None and request["purpose"] == "decision" and request["record"].get("content", {}).get("run") != hashlib.sha256(run).hexdigest():
            raise Refused("CONTENT", "this request is not about the saved review given")
        return
    content, subject = request["record"].get("content"), request.get("subject")
    if not isinstance(content, dict) or not isinstance(subject, dict) or subject.get("id") != request["record"].get("item"):
        raise Refused("CONTENT", "this request does not show the item it asks you to decide on")
    try:
        same = digest(subject) == content.get("item")
    except ValueError:
        same = False
    if not same:
        raise Refused("CONTENT", "the item shown is not the item this line would sign: do not sign it")
    if run is not None:
        given = Content(hashlib.sha256(run).hexdigest(), {})
        try:
            items = {i["id"]: i for i in json.loads(run)["reviewQueue"]}
        except (ValueError, KeyError, TypeError):
            items = {}
        if content.get("run") != given.run or items.get(subject["id"]) != subject:
            raise Refused("CONTENT", "this request is not about the saved review given")


def expiry(request: dict) -> datetime:
    return _time(_request(request)["record"]["envelope"]["expiresAt"])


def sign_request(request: dict, sign: Sign, now: datetime | None = None) -> dict:
    """The answer to a request: the same request, its line signed. Refused once the request has expired."""
    request = _request(request)
    record = {k: v for k, v in request["record"].items() if k != "signature"}
    if (now or datetime.now(timezone.utc)) > expiry(request):
        raise Refused("EXPIRED", "this request has expired: ask for a new one")
    check_subject(request)
    signature = sign(signed_bytes(request["purpose"], request["workspaceId"], request["scope"], record))
    return {**request, "record": {**record, "signature": base64.b64encode(signature).decode()}}


def submit(workspace: Path, answer: dict, item_ids: Callable[[str], set[str]] | None = None, verify: Verify = ed25519_verify,
           now: datetime | None = None) -> dict:
    """Write a signed line returned by its signer. Refused, nothing written, if it expired, was already used, does not
    verify, or if the register, the review's decisions or the reviewer register moved since the request was made.
    ``item_ids(run id)`` gives the items of a review (decision requests only)."""
    workspace, answer = Path(workspace), _request(answer)
    record = answer["record"]
    try:
        when, current = _time(record["recordedAt"]), now or datetime.now(timezone.utc)
        if current > expiry(answer):
            raise Refused("EXPIRED", "this request has expired: make it again")
        if current < when - timedelta(minutes=5):
            raise Refused("TIME", "this request is dated in the future: check the computer's clock")
    except (KeyError, TypeError) as exc:
        raise Refused("BAD_REQUEST", "the request has no valid time or envelope") from exc
    if answer["purpose"] == "reviewer":
        if answer["scope"] != "-":
            raise Refused("BAD_REQUEST", "a register request has no review")
        replay = _RegisterReplay(verify)

        def no_decision_since() -> None:     # F-01: a line dated before a written decision would break its review
            last = _last_signed_decision(workspace)
            if last is not None and last > when:
                raise ledger.Moved("A decision was recorded after this request was made: make the request again")
            if record.get("kind") in ("GENESIS", "REVOKE") and "sealed" in record and record["sealed"] != seal_reviews(workspace):
                raise ledger.Moved("A decision was recorded after this request was prepared: make the request again")
        try:     # the workspace id is in the signed bytes: a line signed for another workspace fails its signature
            return ledger.append_prepared(workspace / FILENAME, record, replay.check, no_decision_since)
        except ledger.ChainError:
            raise
        except ValueError as exc:
            raise replay.refusal or exc from exc
    if item_ids is None or not re.fullmatch(r"[0-9A-Za-z-]{1,64}", answer["scope"]):
        raise Refused("BAD_REQUEST", "the review of this request is not valid")
    review = workspace / "reviews" / answer["scope"]
    register = read_register(workspace, verify)
    if not register["ok"] or not register["history"]:
        raise ledger.ChainError(f"The reviewer register fails verification ({register['error'] or 'it is empty'})")
    if register["history"][-1].workspace_id != answer["workspaceId"]:
        raise Refused("BAD_REQUEST", "this request belongs to another workspace")

    def unchanged() -> None:
        latest = read_register(workspace, verify)
        if record.get("register") != {"seq": latest["count"], "head": latest["head"]}:
            raise ledger.Moved("The reviewer register changed since this request was made: make the request again")
    replay = _Replay(register, review.name, item_ids(review.name), verify, read_content(review))
    try:    # the register's lock first, then the review's: no register line can be written between check and write
        with ledger.exclusive(workspace):
            return ledger.append_prepared(review / decisions.FILENAME, record, replay.check, unchanged)
    except ledger.LedgerFull as exc:
        raise Refused("FULL", "The decision register has reached its size limit") from exc
    except ledger.ChainError:
        raise
    except ValueError as exc:
        raise replay.refusal or exc from exc
