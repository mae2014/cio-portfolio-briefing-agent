"""Reviewer identity, roles and separation of duties (SEC-008, Package B2). PREPARED, NOT ACTIVE.

Nothing in CIO Control calls this module yet: decisions are still recorded as SELF_DECLARED by ``cio_agent.decisions``.
Using it changes the format of the decision register, one way, for a workspace. That needs the owner's authorisation
(docs/security/SEC-B2-IDENTITY.md, decisions B-D1 to B-D6).

Two chained registers (cio_agent.ledger), every line signed:

- ``reviewers.jsonl`` (one per workspace): who may sign, with which key and roles, since which line. Its first line,
  GENESIS, is signed by the first OWNER; its fingerprint, kept outside this computer, is the anchor of trust.
- a decision register, from its SIGNING_STARTS line on: signed decisions. Lines before it stay SELF_DECLARED, untouched.

The rules are applied when a line is written and again, on the whole history, when a register is verified. So a line
written by another program that skipped them is found. A signature covers its purpose, the workspace, the review and
the exact line (``seq`` and ``prev`` included): it cannot be moved to another place.

What it cannot do: tell apart two people who share one OS account (they reach the same keys), or detect a complete
rewrite of the workspace when no fingerprint was kept elsewhere.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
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
_COMMON = {"seq", "prev", "kind", "by", "recordedAt", "signature"}
_PERSON = {"reviewer", "name", "publicKey", "osAccount", "assurance", "roles"}
_POLICY = {"quorum", "sharedAccounts"}
_FIELDS = {
    "GENESIS": _COMMON | _PERSON | _POLICY | {"workspaceId"},
    "ENROL": _COMMON | _PERSON,
    "ROLE": _COMMON | {"reviewer", "roles"},
    "REVOKE": _COMMON | {"reviewer", "reason", "compromisedAfter"},
    "EXCEPTION": _COMMON | {"reviewer", "reason"},
    "POLICY": _COMMON | _POLICY,
}
_DECISION = {"seq", "prev", "item", "decision", "signer", "authorStatus", "recordedAt", "comment", "supersedes", "anchors",
             "register", "signature"}
_STARTS = {"seq", "prev", "kind", "signer", "recordedAt", "register", "signature"}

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
    if purpose not in ("decision", "reviewer") or not _WORKSPACE.match(workspace_id) or not scope or "\n" in scope:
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


def _time(value: object) -> datetime:
    when = datetime.fromisoformat(value) if isinstance(value, str) else None
    if when is None or when.tzinfo is None:
        raise ValueError("a time needs a timezone")
    return when


def now_text(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds")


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


@dataclass(frozen=True)
class Register:
    """The people and rules after ``seq`` lines. ``history[k]`` is the state after line k + 1."""
    workspace_id: str = ""
    people: dict[str, Person] = field(default_factory=dict)
    quorum: int = 1
    shared_accounts: bool = False
    seq: int = 0
    time: datetime | None = None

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


def advance(state: Register, record: dict, verify: Verify) -> Register:
    """The register after ``record``, or Refused. Used to write a line and to verify every line."""
    kind = record.get("kind")
    if kind not in _FIELDS or set(record) != _FIELDS[kind] or not isinstance(record["by"], str):
        raise Refused("BAD_LINE", "unexpected record structure")
    if (kind == "GENESIS") != (state.seq == 0):
        raise Refused("GENESIS", "the register starts with one GENESIS line, and has only one")
    when = _time(record["recordedAt"])
    if state.time is not None and when < state.time:
        raise Refused("TIME", "a line cannot be older than the line before it")
    step = {"seq": state.seq + 1, "time": when}
    if kind == "GENESIS":
        if not isinstance(record["workspaceId"], str) or not _WORKSPACE.match(record["workspaceId"]):
            raise Refused("BAD_LINE", "the workspace id is not valid")
        first = _person(record, state)
        if first.roles != {"OWNER"} or record["by"] != first.id:
            raise Refused("GENESIS", "the first reviewer is an OWNER only, and signs the line")
        if not _signed(record, first, "reviewer", record["workspaceId"], "-", verify):
            raise Refused("BAD_SIGNATURE", "the signature does not match")
        return Register(record["workspaceId"], {first.id: first}, **_policy(record), **step)

    signer = state.people.get(record["by"])
    if signer is None or not signer.active or "OWNER" not in signer.roles:
        raise Refused("NOT_OWNER", "only an active OWNER changes the register")
    if not _signed(record, signer, "reviewer", state.workspace_id, "-", verify):
        raise Refused("BAD_SIGNATURE", "the signature does not match")
    if kind == "POLICY":
        return replace(state, **_policy(record), **step)
    if kind == "ENROL":
        person = _person(record, state)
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
        changed = replace(subject, active=False, compromised_after=None if after is None else _time(after))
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
        return ledger.append(Path(workspace) / FILENAME, lambda _: {**record, "recordedAt": now_text(now)}, replay.check,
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

    def __init__(self, register: dict, run_id: str, item_ids: set[str], verify: Verify) -> None:
        if not register["ok"] or not register["history"]:
            raise ledger.ChainError(f"The reviewer register fails verification ({register['error'] or 'it is empty'})")
        self.register, self.run_id, self.item_ids, self.verify = register, run_id, item_ids, verify
        self.items: dict[str, Item] = {}
        self.latest: dict[str, int] = {}
        self.started = False
        self.time: datetime | None = None
        self.cited = 0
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
        people = self._people(record, when)
        signer = people.people.get(record["signer"]) if isinstance(record["signer"], str) else None
        if signer is None:
            raise Refused("UNKNOWN_REVIEWER", "the signer is not in the reviewer register")
        if not _signed(record, signer, "decision", people.workspace_id, self.run_id, self.verify):
            raise Refused("BAD_SIGNATURE", "the signature does not match")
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
    replay = _Replay(register, review.name, item_ids, verify)
    state = _as_written(ledger.verify_file(review / decisions.FILENAME, replay.check))
    signed = [r for r in state["records"] if "signature" in r]
    people = register["history"][-1].people
    disputed = [r["seq"] for r in signed if (after := people[r["signer"]].compromised_after) and _time(r["recordedAt"]) > after]
    separation = "NOT_ENFORCEABLE" if any(register["history"][-1].shared(people[r["signer"]], ever=True) for r in signed) else "ENFORCED"
    return {**state, "items": replay.items, "signedFrom": signed[0]["seq"] if signed else None, "disputed": disputed,
            "separation": separation if signed else None}


def _append(review: Path, register: dict, item_ids: set[str], build: Callable[[list], dict], sign: Sign, verify: Verify) -> dict:
    review = Path(review)
    before = verify_decisions(review, register, item_ids, verify)
    if not before["ok"]:
        raise ledger.ChainError(before["error"])
    replay = _Replay(register, review.name, item_ids, verify)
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
    return _append(review, register, item_ids, lambda _: {
        "kind": "SIGNING_STARTS", "signer": signer, "recordedAt": now_text(now),
        "register": {"seq": register["count"], "head": register["head"]}}, sign, verify)


def append_signed(review: Path, register: dict, item_ids: set[str], request: dict, signer: str, sign: Sign,
                  verify: Verify = ed25519_verify, now: datetime | None = None) -> dict:
    """Record a signed decision: ``request`` is {item, decision, comment}. Refused, with nothing written, if a rule of
    the register, the maker-checker rule or the quorum does not allow it."""
    def build(earlier: list[dict]) -> dict:
        previous = [r["seq"] for r in earlier if r.get("item") == request["item"]]
        return {"item": request["item"], "decision": request["decision"], "comment": request.get("comment", ""), "signer": signer,
                "authorStatus": "SIGNED", "recordedAt": now_text(now), "supersedes": previous[-1] if previous else None,
                "anchors": decisions.anchors(Path(review)), "register": {"seq": register["count"], "head": register["head"]}}
    return _append(review, register, item_ids, build, sign, verify)
