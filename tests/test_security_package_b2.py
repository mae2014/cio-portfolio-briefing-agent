"""Package B2 (SEC-008), prepared and not active: reviewer identity, roles, separation of duties, signed decisions.

Most tests sign with a keyed hash (``Key``), so they need no new dependency: the rules do not depend on the
algorithm. The last tests use real Ed25519 keys and run where ``cryptography`` is installed (decision C-D2).
"""

from __future__ import annotations

import ast
import base64
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cio_agent import decisions, ledger, reviewers
from cio_agent.reviewers import Refused, append_register, append_signed, read_register, start_signing, verify_decisions

ROOT = Path(__file__).resolve().parents[1]
WS = "0123456789abcdef0123456789abcdef"
RUN = "20261126T090000Z-0123456789ab"
ITEMS = {"RE-01", "LQ-01"}
T0 = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)


class Key:
    """A test key. Not a signature scheme: anyone holding the public part could sign."""

    def __init__(self, name: str) -> None:
        self.public = hashlib.sha256(name.encode()).digest()

    def sign(self, message: bytes) -> bytes:
        return hashlib.sha512(self.public + message).digest()


def check(key: bytes, signature: bytes, message: bytes) -> bool:
    return hashlib.sha512(key + message).digest() == signature


KEYS = {n: Key(n) for n in ("ada", "olu", "pam", "ann", "abe", "eve")}


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


def person(name: str, *roles: str, account: str | None = None) -> dict:
    return {"reviewer": name, "name": name.capitalize(), "publicKey": base64.b64encode(KEYS[name].public).decode(),
            "osAccount": account or f"uid:{500 + list(KEYS).index(name)}", "assurance": "KEYCHAIN", "roles": sorted(roles)}


class World:
    def __init__(self, root: Path, quorum: int = 1, shared: bool = False) -> None:
        self.ws, self.review, self.clock = root, root / "reviews" / RUN, 0
        self.review.mkdir(parents=True)
        # the saved review a signed decision is bound to (F-04): its items are ITEMS
        (self.review / "run_output.json").write_text(json.dumps({"reviewQueue": [
            {"id": i, "item": f"Item {i}", "nextStep": "Look", "owner": "CIO", "authority": "Committee", "due": "2026-12-31",
             "rationale": "Synthetic", "linked": [], "state": "PROPOSED"} for i in sorted(ITEMS)]}), encoding="utf-8")
        self.reg("ada", kind="GENESIS", workspaceId=WS, quorum=quorum, sharedAccounts=shared, **person("ada", "OWNER"))

    def tick(self) -> datetime:
        self.clock += 1
        return at(self.clock)

    def reg(self, by: str, **line) -> dict:
        if line.get("kind") == "ENROL" and "possession" not in line:     # the new reviewer proves they hold the key (B2)
            key = next((k for k in KEYS.values() if base64.b64encode(k.public).decode() == line.get("publicKey")), None)
            if key is not None:
                line["possession"] = base64.b64encode(key.sign(reviewers.possession_bytes(WS, line))).decode()
        return append_register(self.ws, {**line, "by": by}, KEYS[by].sign, check, self.tick())

    def register(self) -> dict:
        return read_register(self.ws, check)

    def start(self, by: str = "ada") -> dict:
        return start_signing(self.review, self.register(), ITEMS, by, KEYS[by].sign, check, self.tick())

    def decide(self, by: str, decision: str, item: str = "RE-01", comment: str = "Because", key: str | None = None) -> dict:
        return append_signed(self.review, self.register(), ITEMS, {"item": item, "decision": decision, "comment": comment},
                             by, KEYS[key or by].sign, check, self.tick())

    def state(self) -> dict:
        return verify_decisions(self.review, self.register(), ITEMS, check)

    def lines(self) -> list[bytes]:
        return (self.review / decisions.FILENAME).read_bytes().splitlines()


@pytest.fixture()
def world(tmp_path):
    w = World(tmp_path / "ws")
    for name, role in (("pam", "PROPOSER"), ("ann", "APPROVER"), ("abe", "APPROVER")):
        w.reg("ada", kind="ENROL", **person(name, role))
    w.start()
    return w


def refused(code: str, call, *a, **k) -> None:
    with pytest.raises(Refused) as why:
        call(*a, **k)
    assert why.value.code == code


# ---------- separation of duties ----------

def test_one_person_proposes_and_another_approves(world):
    world.decide("pam", "ESCALATE")
    world.decide("ann", "APPROVE")
    state = world.state()
    assert state["ok"] and state["items"]["RE-01"].state == "APPROVED" and state["separation"] == "DECLARED_SEPARATE"


@pytest.mark.parametrize("by,decision,code", [
    ("ann", "APPROVE", "NOT_PROPOSED"), ("pam", "APPROVE", "NOT_APPROVER"), ("ann", "DEFER", "NOT_PROPOSER"),
    ("ada", "APPROVE", "NOT_APPROVER"), ("eve", "ESCALATE", "UNKNOWN_REVIEWER")])
def test_a_role_that_does_not_allow_it_writes_nothing(world, by, decision, code):
    before = world.lines()
    refused(code, world.decide, by, decision)
    assert world.lines() == before


def test_the_maker_cannot_be_the_checker_even_with_both_roles(world):
    world.reg("ada", kind="ROLE", reviewer="pam", roles=["APPROVER", "PROPOSER"])
    world.decide("pam", "ESCALATE")
    for decision in ("APPROVE", "REJECT"):
        refused("MAKER_CHECKER", world.decide, "pam", decision)
    world.decide("ann", "REJECT")
    assert world.state()["items"]["RE-01"].state == "REJECTED"


def test_a_person_with_a_new_key_is_still_the_maker(world):
    world.decide("pam", "ESCALATE")
    world.reg("ada", kind="REVOKE", reviewer="pam", reason="Key lost", compromisedAfter=None)
    world.reg("ada", kind="ENROL", **person("eve", "APPROVER", account=person("pam")["osAccount"]))
    refused("MAKER_CHECKER", world.decide, "eve", "APPROVE")


def test_every_maker_of_the_round_is_excluded_and_a_new_proposal_restarts_the_count(tmp_path):
    w = World(tmp_path / "ws", quorum=2)
    for name, roles in (("pam", ["PROPOSER"]), ("ann", ["APPROVER", "PROPOSER"]), ("abe", ["APPROVER"]), ("eve", ["APPROVER"])):
        w.reg("ada", kind="ENROL", **person(name, *roles))
    w.start()
    w.decide("pam", "ESCALATE")
    w.decide("abe", "APPROVE")
    assert w.state()["items"]["RE-01"].state == "PROPOSED"          # one of two
    refused("ALREADY_APPROVED", w.decide, "abe", "APPROVE")
    w.decide("ann", "DEFER")                                         # a second maker: the approval was for another proposal
    refused("MAKER_CHECKER", w.decide, "ann", "APPROVE")
    w.decide("abe", "APPROVE")
    w.decide("eve", "APPROVE")
    assert w.state()["items"]["RE-01"].state == "APPROVED"


def test_a_closed_item_needs_a_new_proposal(world):
    world.decide("pam", "ESCALATE")
    world.decide("ann", "APPROVE")
    refused("NOT_PROPOSED", world.decide, "abe", "REJECT")
    line = world.decide("pam", "DEFER")
    assert line["supersedes"] == 3 and world.state()["items"]["RE-01"].state == "PROPOSED"


def test_two_reviewers_on_one_os_account_are_refused(tmp_path):
    """B-D5 (21 Dec 2026): refused at enrolment, and a policy allowing it is refused. Before that decision a shared
    account was refused at the first decision, or allowed and reported NOT_ENFORCEABLE."""
    w = World(tmp_path / "ws")
    w.reg("ada", kind="ENROL", **person("pam", "PROPOSER", account="uid:501"))
    refused("SHARED_ACCOUNT", w.reg, "ada", kind="ENROL", **person("ann", "APPROVER", account="uid:501"))
    refused("SHARED_ACCOUNT", w.reg, "ada", kind="POLICY", quorum=1, sharedAccounts=True)
    refused("SHARED_ACCOUNT", World, tmp_path / "shared", shared=True)
    w.reg("ada", kind="REVOKE", reviewer="pam", reason="Left", compromisedAfter=None)
    w.reg("ada", kind="ENROL", **person("ann", "APPROVER", account="uid:501"))    # the account is free again
    assert w.register()["ok"]


# ---------- the reviewer register ----------

def test_only_another_owner_changes_a_role(world):
    refused("NOT_OWNER", world.reg, "pam", kind="ROLE", reviewer="ann", roles=["PROPOSER"])
    refused("OWN_ROLE", world.reg, "ada", kind="ROLE", reviewer="ada", roles=["APPROVER"])
    refused("OWN_ROLE", world.reg, "ada", kind="REVOKE", reviewer="ada", reason="Leaving", compromisedAfter=None)


def test_an_owner_approves_only_after_a_written_exception_by_another_owner(world):
    world.reg("ada", kind="ENROL", **person("olu", "OWNER"))
    refused("OWNER_APPROVER", world.reg, "ada", kind="ROLE", reviewer="olu", roles=["APPROVER", "OWNER"])
    refused("OWNER_APPROVER", world.reg, "ada", kind="ENROL", **person("eve", "OWNER", "APPROVER"))
    refused("OWN_ROLE", world.reg, "olu", kind="EXCEPTION", reviewer="olu", reason="Small office")
    world.reg("ada", kind="EXCEPTION", reviewer="olu", reason="Small office")
    world.reg("ada", kind="ROLE", reviewer="olu", roles=["APPROVER", "OWNER"])
    world.decide("pam", "ESCALATE")
    world.decide("olu", "APPROVE")


def test_an_id_or_a_key_is_never_reused(world):
    refused("ALREADY_ENROLLED", world.reg, "ada", kind="ENROL", **person("pam", "PROPOSER"))
    refused("ALREADY_ENROLLED", world.reg, "ada", kind="ENROL", **{**person("pam", "PROPOSER"), "reviewer": "pam-2"})


@pytest.mark.parametrize("change", [{"roles": ["CHAIR"]}, {"roles": []}, {"roles": ["PROPOSER", "APPROVER"]}, {"reviewer": "Eve"}, {"name": ""},
                                    {"name": "E\u202eve"}, {"publicKey": "AAAA"}, {"osAccount": "eve"}, {"assurance": "NONE"}])
def test_a_malformed_enrolment_is_refused(world, change):
    before = (world.ws / reviewers.FILENAME).read_bytes()
    with pytest.raises(ValueError):
        world.reg("ada", kind="ENROL", **{**person("eve", "PROPOSER"), **change})
    assert (world.ws / reviewers.FILENAME).read_bytes() == before


def test_revocation_takes_effect_at_its_line_and_earlier_decisions_stay(world):
    world.decide("pam", "ESCALATE")
    world.decide("ann", "APPROVE")
    world.reg("ada", kind="REVOKE", reviewer="ann", reason="Left", compromisedAfter=None)
    assert world.state()["ok"] and world.state()["items"]["RE-01"].state == "APPROVED"
    world.decide("pam", "ESCALATE", item="LQ-01")
    refused("REVOKED", world.decide, "ann", "APPROVE", item="LQ-01")


def test_decisions_after_a_key_was_compromised_are_shown_as_disputed(world):
    world.decide("pam", "ESCALATE")
    before = at(world.clock).isoformat()
    world.decide("ann", "APPROVE")
    world.reg("ada", kind="REVOKE", reviewer="ann", reason="Laptop stolen", compromisedAfter=before)
    state = world.state()
    assert state["ok"] and state["disputed"] == [3]


def test_an_older_state_of_the_register_cannot_be_cited(world):
    """A reviewer whose role was withdrawn cannot act by pointing at the register as it was."""
    world.decide("pam", "ESCALATE")
    old = world.register()
    world.reg("ada", kind="ROLE", reviewer="ann", roles=["OBSERVER"])
    append_signed(world.review, old, ITEMS, {"item": "RE-01", "decision": "APPROVE", "comment": ""}, "ann", KEYS["ann"].sign, check, world.tick())
    state = world.state()
    assert not state["ok"] and "already changed" in state["error"]


def test_the_anchor_tells_the_original_register_from_a_consistent_copy(world, tmp_path):
    anchor = world.register()["heads"][0]
    assert world.register()["anchored"] is None                      # consistent; nothing says it is the original
    assert read_register(world.ws, check, anchor)["anchored"]
    fake = World(tmp_path / "fake", quorum=2)
    state = read_register(fake.ws, check, anchor)
    assert fake.register()["ok"] and not state["ok"] and "replaced" in state["error"]


# ---------- signatures and the chain ----------

def test_a_line_signed_with_another_key_is_refused(world):
    refused("BAD_SIGNATURE", world.decide, "pam", "ESCALATE", key="ann")


def rechain(lines: list[dict]) -> bytes:
    """Rewrite a register with a valid chain, as a program that knows the format would. Signatures are kept."""
    out, prev = b"", ledger.GENESIS
    for n, rec in enumerate(lines, 1):
        raw = json.dumps({**rec, "seq": n, "prev": prev}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        out, prev = out + raw + b"\n", hashlib.sha256(raw).hexdigest()
    return out


@pytest.mark.parametrize("name,value", [("decision", "REJECT"), ("comment", "Changed"), ("item", "LQ-01"), ("signer", "abe"),
                                        ("recordedAt", at(500).isoformat())])
def test_a_changed_line_is_found_even_when_the_chain_is_recomputed(world, name, value):
    world.decide("pam", "ESCALATE")
    world.decide("ann", "APPROVE")
    lines = [json.loads(x) for x in world.lines()]
    lines[-1][name] = value
    (world.review / decisions.FILENAME).write_bytes(rechain(lines))
    assert not world.state()["ok"]


def test_a_removed_signed_line_is_found_even_when_the_chain_is_recomputed(world):
    world.decide("pam", "ESCALATE")
    world.decide("pam", "ESCALATE", item="LQ-01")
    world.decide("ann", "APPROVE")
    lines = [json.loads(x) for x in world.lines()]
    del lines[2]
    (world.review / decisions.FILENAME).write_bytes(rechain(lines))
    assert "signature" in world.state()["error"]


def test_a_signed_register_cannot_be_moved_to_another_review(world):
    world.decide("pam", "ESCALATE")
    other = world.ws / "reviews" / "20261127T090000Z-0123456789ab"
    other.mkdir()
    (other / decisions.FILENAME).write_bytes((world.review / decisions.FILENAME).read_bytes())
    assert "signature" in verify_decisions(other, world.register(), ITEMS, check)["error"]


def test_purposes_and_workspaces_never_share_signed_bytes():
    record = {"seq": 1}
    seen = {reviewers.signed_bytes(p, w, s, record) for p in ("decision", "reviewer") for w in (WS, WS[::-1]) for s in ("-", RUN)}
    assert len(seen) == 8
    for bad in (("receipt", WS, "-"), ("decision", "short", "-"), ("decision", WS, "a\nb"), ("decision", WS, "")):
        with pytest.raises(ValueError):
            reviewers.signed_bytes(*bad, record)


def test_the_signed_form_is_pinned():
    """A change here would make every existing signature invalid."""
    got = reviewers.signed_bytes("decision", WS, RUN, {"seq": 1, "comment": "Déjà vu", "item": "RE-01", "signature": "x"})
    assert got == (f"cio-control/decision/v2\n{WS}\n{RUN}\n" + '{"comment":"Déjà vu","item":"RE-01","seq":1}').encode()
    with pytest.raises(ValueError, match="floating"):
        reviewers.canonical({"a": [{"b": 1.5}]})


def test_a_line_spelled_another_way_is_refused(world):
    world.decide("pam", "ESCALATE")
    path = world.review / decisions.FILENAME
    lines = path.read_bytes().splitlines()
    lines[-1] = lines[-1].replace(b'"decision":"ESCALATE"', b'"decision":"APPROVE","decision":"ESCALATE"')
    path.write_bytes(b"\n".join(lines) + b"\n")
    assert "signed form" in world.state()["error"]


# ---------- existing registers, and downgrade ----------

def test_self_declared_history_stays_as_it_is_and_no_unsigned_line_follows_signing(tmp_path):
    w = World(tmp_path / "ws")
    w.reg("ada", kind="ENROL", **person("pam", "PROPOSER"))
    old = {"item": "RE-01", "decision": "APPROVE", "author": "A. Chair", "comment": ""}
    decisions.append_decision(w.review, old, ITEMS, at(0))
    before = w.lines()
    w.start()
    line = w.decide("pam", "ESCALATE")
    assert w.lines()[:1] == before and line["supersedes"] == 1
    state = w.state()
    assert state["ok"] and state["signedFrom"] == 2 and state["records"][0]["authorStatus"] == "SELF_DECLARED"
    lines = [json.loads(x) for x in w.lines()]
    lines.append({**{k: v for k, v in lines[0].items()}, "supersedes": 3})
    (w.review / decisions.FILENAME).write_bytes(rechain(lines))
    assert "unsigned line" in w.state()["error"]


def test_the_current_program_does_not_extend_a_signed_register(world):
    """Before the upgrade is released, a signed register is refused by the current reader, never misread."""
    assert not decisions.verify_chain(world.review, ITEMS)["ok"]
    with pytest.raises(ledger.ChainError):
        decisions.append_decision(world.review, {"item": "RE-01", "decision": "APPROVE", "author": "X", "comment": ""}, ITEMS)


def test_signing_starts_once_and_only_by_an_owner(tmp_path):
    w = World(tmp_path / "ws")
    w.reg("ada", kind="ENROL", **person("pam", "PROPOSER"))
    refused("NOT_OWNER", w.start, "pam")
    refused("SIGNING", w.decide, "pam", "ESCALATE")
    w.start()
    refused("SIGNING", w.start)


def test_only_the_signing_commands_and_the_integrity_check_use_this_module():
    """Activated by the owner's decisions B-D1 to B-D6 (21 Dec 2026). Before that this test said nothing used it."""
    users = set()
    for path in sorted((ROOT / "src" / "cio_agent").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, (ast.Import, ast.ImportFrom)) else []
            if any("reviewers" in n for n in [*names, getattr(node, "module", None) or ""]):
                users.add(path.name)
    assert users == {"reviewers.py", "signing.py", "integrity.py"} - {"reviewers.py"}


# ---------- real keys ----------

def test_the_same_rules_hold_with_ed25519_keys(tmp_path, monkeypatch):
    ed = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    class Real:
        def __init__(self) -> None:
            self.private = ed.Ed25519PrivateKey.generate()
            self.public = self.private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
            self.sign = self.private.sign
    for name in KEYS:
        monkeypatch.setitem(KEYS, name, Real())
    monkeypatch.setitem(globals(), "check", reviewers.ed25519_verify)
    w = World(tmp_path / "ws")
    for name, role in (("pam", "PROPOSER"), ("ann", "APPROVER")):
        w.reg("ada", kind="ENROL", **person(name, role))
    w.start()
    w.decide("pam", "ESCALATE")
    refused("BAD_SIGNATURE", w.decide, "ann", "APPROVE", key="pam")
    w.decide("ann", "APPROVE")
    assert w.state()["items"]["RE-01"].state == "APPROVED"
    path = w.review / decisions.FILENAME
    path.write_bytes(path.read_bytes().replace(b"Because", b"BECAUSE", 1))
    assert not w.state()["ok"]


def test_a_signed_line_cannot_claim_a_time_before_the_line_it_follows(world):
    """F-03, chain order (S-3): signed lines are in time order (F-01), so a line written after one dated after the
    compromise cannot claim an earlier time: it is refused, and any line it could be is dated after the compromise."""
    world.decide("pam", "ESCALATE")
    world.decide("pam", "ESCALATE", item="LQ-01")
    world.clock -= 2
    refused("TIME", world.decide, "ann", "APPROVE")
