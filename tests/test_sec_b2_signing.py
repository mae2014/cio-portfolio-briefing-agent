"""SEC-B2 activated (owner decisions B-D1 to B-D6, 21 Dec 2026): signed envelopes, from the reviewer's key to the line.

Real Ed25519 keys (``cryptography``). The keychain is an in-memory store accepted for these tests only: the product
accepts the three OS keychains by name and nothing else (tests/test_sec_keystore.py). Each reviewer is given their own
OS account id, as if they signed on their own account. Temporary folders only.
"""

from __future__ import annotations

import base64
import json
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

pytest.importorskip("cryptography")
pytest.importorskip("keyring")

import keychain_helpers  # noqa: E402
import live_session  # noqa: E402
from workspace_helpers import SECOND, workspace  # noqa: E402

from cio_agent import decisions, keystore, ledger, reviewers, signing  # noqa: E402
from cio_agent.integrity import check_workspace  # noqa: E402
from cio_agent.server import _backup_before_signing, decisions_body, make_server  # noqa: E402

memory_keychain = keychain_helpers.memory_keychain          # the fixture
ACCOUNTS = {"ada": "uid:701", "pam": "uid:702", "ann": "uid:703", "abe": "uid:704"}


class Office:
    """One workspace and its operator; every reviewer signs with their own key."""

    def __init__(self, root: Path, monkeypatch) -> None:
        self.root, self.mp = root, monkeypatch
        self.made = workspace(root)
        self.ws = self.made["ws"]
        self.id = signing.workspace_id(self.ws, create=True)
        self.n = 0

    def key(self, who: str) -> Path:
        self.mp.setattr(signing, "os_account", lambda: ACCOUNTS[who])
        path = self.root / f"{who}.enrolment.json"
        path.write_text(json.dumps(signing.enrolment(self.id, who, who.capitalize())), encoding="utf-8")
        return path

    def request(self, *argv: str, now: datetime | None = None) -> dict:
        args = signing.parser().parse_args(list(argv))
        return signing.prepare(self.ws, args.action, args, now=now)

    def sign(self, request: dict, now: datetime | None = None) -> dict:
        sign, _ = keystore.signer(request["workspaceId"], request["signer"])
        return reviewers.sign_request(request, sign, now)

    def file(self, value: dict) -> Path:
        self.n += 1
        path = self.root / f"answer-{self.n}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def submit(self, answer: dict, now: datetime | None = None) -> dict:
        return signing.submit_file(self.ws, self.file(answer), backup_first=lambda: _backup_before_signing(self.ws), now=now)[0]

    def do(self, *argv: str) -> dict:
        return self.submit(self.sign(self.request(*argv)))

    def decisions(self, review: Path) -> dict:
        items = signing.item_ids(self.ws)(review.name)
        return reviewers.verify_decisions(review, reviewers.read_register(self.ws), items)


@pytest.fixture()
def office(tmp_path, memory_keychain, monkeypatch):
    o = Office(tmp_path, monkeypatch)
    genesis = o.sign(o.request("genesis", str(o.key("ada"))))
    record, fingerprint = signing.submit_file(o.ws, o.file(genesis), backup_first=lambda: _backup_before_signing(o.ws))
    o.fingerprint = fingerprint
    for who, role in (("pam", "PROPOSER"), ("ann", "APPROVER"), ("abe", "APPROVER")):
        o.do("enrol", str(o.key(who)), "--roles", role, "--by", "ada")
    o.review = o.made["b"]
    o.do("start", SECOND, "--by", "ada")
    return o


def lines(path: Path) -> bytes:
    return path.read_bytes() if path.exists() else b""


# ---------- the whole exchange ----------

def test_a_decision_is_proposed_and_approved_by_two_people_each_with_their_own_key(office):
    office.do("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "Needs the committee", "--by", "pam")
    office.do("decide", SECOND, "--item", "RE-01", "--decision", "APPROVE", "--comment", "", "--by", "ann")
    state = office.decisions(office.review)
    assert state["ok"] and state["items"]["RE-01"].state == "APPROVED" and state["separation"] == "ENFORCED"
    assert [r.get("authorStatus") for r in state["records"][:4]] == ["SELF_DECLARED"] * 3 + [None]   # history kept, then SIGNING_STARTS     # the history stays as it was
    assert check_workspace(office.ws)["ok"]
    assert reviewers.read_register(office.ws, anchor=office.fingerprint)["anchored"] is True


def test_genesis_writes_a_backup_first_and_gives_the_fingerprint_for_the_minutes(office):
    assert office.fingerprint == reviewers.read_register(office.ws)["heads"][0]
    assert list((office.ws.parent / "backups").glob("cio-control-backup-*.zip"))


def test_genesis_is_refused_without_a_backup_or_on_a_failing_workspace(tmp_path, memory_keychain, monkeypatch):
    o = Office(tmp_path, monkeypatch)
    answer = o.sign(o.request("genesis", str(o.key("ada"))))
    with pytest.raises(signing.SigningError, match="backup"):
        signing.submit_file(o.ws, o.file(answer))
    path = o.made["a"] / "decisions.jsonl"
    path.write_bytes(path.read_bytes().replace(b"Awa", b"Ava", 1))
    with pytest.raises(signing.SigningError, match="fails verification"):
        signing.submit_file(o.ws, o.file(answer), backup_first=lambda: _backup_before_signing(o.ws))
    assert not (o.ws / reviewers.FILENAME).exists()


# ---------- expiry, replay and binding ----------

def test_an_expired_request_is_neither_signed_nor_written(office):
    t = datetime.now(timezone.utc)
    request = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam",
                             "--hours", "2", now=t)
    with pytest.raises(reviewers.Refused) as why:
        office.sign(request, now=t + timedelta(hours=2, seconds=1))
    assert why.value.code == "EXPIRED"
    answer = office.sign(request, now=t)
    before = lines(office.review / decisions.FILENAME)
    with pytest.raises(reviewers.Refused) as why:
        office.submit(answer, now=t + timedelta(hours=3))
    assert why.value.code == "EXPIRED" and lines(office.review / decisions.FILENAME) == before


def test_a_request_is_valid_one_hour_to_twenty_four_hours(office):
    with pytest.raises(SystemExit):
        office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--by", "pam", "--hours", "25")
    line = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam")["record"]
    assert datetime.fromisoformat(line["envelope"]["expiresAt"]) - datetime.fromisoformat(line["recordedAt"]) == timedelta(hours=24)


def test_a_signed_answer_cannot_be_submitted_twice(office):
    answer = office.sign(office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam"))
    office.submit(answer)
    before = lines(office.review / decisions.FILENAME)
    with pytest.raises(ledger.Moved):
        office.submit(answer)
    assert lines(office.review / decisions.FILENAME) == before


def test_a_used_nonce_is_refused_even_at_a_new_place(office):
    first = office.sign(office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam"))
    office.submit(first)
    request = office.request("decide", SECOND, "--item", "RE-02", "--decision", "ESCALATE", "--comment", "y", "--by", "pam")
    request["record"]["envelope"] = first["record"]["envelope"]
    with pytest.raises(reviewers.Refused) as why:
        office.submit(office.sign(request))
    assert why.value.code == "REPLAY"


def test_two_requests_for_the_same_place_the_second_must_be_made_again(office):
    one = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam")
    two = office.request("decide", SECOND, "--item", "RE-02", "--decision", "ESCALATE", "--comment", "y", "--by", "pam")
    office.submit(office.sign(one))
    with pytest.raises(ledger.Moved, match="make the request again"):
        office.submit(office.sign(two))


def test_a_change_to_the_reviewer_register_voids_a_pending_decision_request(office):
    pending = office.sign(office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam"))
    office.do("role", "abe", "--roles", "OBSERVER", "--by", "ada")
    with pytest.raises(ledger.Moved, match="reviewer register changed"):
        office.submit(pending)


@pytest.mark.parametrize("change", [("comment", "Something else"), ("decision", "DEFER"), ("item", "RE-02"), ("signer", "abe")])
def test_a_signed_line_changed_after_signing_is_refused(office, change):
    answer = office.sign(office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam"))
    answer["record"][change[0]] = change[1]
    if change[0] == "signer":
        answer["signer"] = change[1]
    before = lines(office.review / decisions.FILENAME)
    with pytest.raises(ValueError):
        office.submit(answer)
    assert lines(office.review / decisions.FILENAME) == before


def test_a_signature_cannot_be_moved_to_another_review(office):
    answer = office.sign(office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam"))
    other = office.made["a"].name
    office.do("start", other, "--by", "ada")
    moved = {**answer, "scope": other, "record": {**answer["record"], "seq": 5,
                                                  "prev": reviewers.verify_decisions(office.made["a"], reviewers.read_register(office.ws),
                                                                                     signing.item_ids(office.ws)(other))["head"]}}
    with pytest.raises(ValueError):
        office.submit(moved)


def test_another_signers_key_is_refused(office):
    request = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam")
    sign, _ = keystore.signer(office.id, "ann")
    with pytest.raises(reviewers.Refused) as why:
        office.submit(reviewers.sign_request(request, sign))
    assert why.value.code == "BAD_SIGNATURE"


# ---------- enrolment ----------

def test_enrolment_needs_the_new_reviewers_own_signature(office, monkeypatch):
    monkeypatch.setitem(ACCOUNTS, "eve", "uid:705")
    enrolment = json.loads(office.key("eve").read_text(encoding="utf-8"))
    sign, _ = keystore.signer(office.id, "pam")                        # signed by someone else's key
    enrolment["possession"] = base64.b64encode(sign(reviewers.possession_bytes(office.id, enrolment))).decode()
    forged = office.root / "forged.json"
    forged.write_text(json.dumps(enrolment), encoding="utf-8")
    with pytest.raises(reviewers.Refused) as why:
        office.request("enrol", str(forged), "--roles", "APPROVER", "--by", "ada")
    assert why.value.code == "POSSESSION"


def test_a_second_reviewer_on_an_active_account_is_refused(office, monkeypatch):
    monkeypatch.setitem(ACCOUNTS, "eve", ACCOUNTS["pam"])
    with pytest.raises(reviewers.Refused) as why:
        office.request("enrol", str(office.key("eve")), "--roles", "APPROVER", "--by", "ada")
    assert why.value.code == "SHARED_ACCOUNT"


def test_an_enrolment_for_another_workspace_is_refused(office, tmp_path):
    enrolment = json.loads((office.root / "pam.enrolment.json").read_text(encoding="utf-8"))
    enrolment["workspaceId"] = "f" * 32
    path = tmp_path / "other.json"
    path.write_text(json.dumps(enrolment), encoding="utf-8")
    with pytest.raises(signing.SigningError, match="another workspace"):
        office.request("enrol", str(path), "--roles", "APPROVER", "--by", "ada")


def test_only_a_proposer_defers_and_one_reject_closes(office):
    with pytest.raises(reviewers.Refused) as why:
        office.request("decide", SECOND, "--item", "RE-01", "--decision", "DEFER", "--comment", "x", "--by", "ann")
    assert why.value.code == "NOT_PROPOSER"
    office.do("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam")
    office.do("decide", SECOND, "--item", "RE-01", "--decision", "REJECT", "--comment", "No", "--by", "abe")
    assert office.decisions(office.review)["items"]["RE-01"].state == "REJECTED"


# ---------- the product: verify, the page and the API ----------

def test_verify_finds_a_changed_reviewer_register(office):
    path = office.ws / reviewers.FILENAME
    path.write_bytes(path.read_bytes().replace(b'"name":"Pam"', b'"name":"Pat"', 1))
    state = check_workspace(office.ws)
    assert not state["ok"] and state["problems"][0]["journal"] == "reviewers"


def test_the_page_shows_signers_and_records_nothing_itself(office):
    office.do("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam")
    items = sorted(signing.item_ids(office.ws)(SECOND))
    body = decisions_body(office.review, items)
    assert body["signedOnly"] and body["signers"]["pam"] == "Pam" and body["chain"]["ok"]
    assert body["decisions"][-1]["authorStatus"] == "SIGNED" and all(r.get("kind") is None for r in body["decisions"])
    srv = make_server(0, office.ws)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        request = urllib.request.Request(f"http://127.0.0.1:{port}/api/reviews/{SECOND}/decisions", method="POST",
                                         data=json.dumps({"item": "RE-01", "decision": "APPROVE", "author": "X", "comment": ""}).encode(),
                                         headers={**live_session.headers(port), "Content-Type": "application/json"})
        with pytest.raises(urllib.error.HTTPError) as answer:
            urllib.request.urlopen(request)
        assert answer.value.code == 409 and json.loads(answer.value.read())["code"] == "SIGNED_ONLY"
    finally:
        srv.shutdown()
        srv.server_close()
    assert office.decisions(office.review)["ok"]


def test_the_signer_sees_what_they_sign_and_must_type_yes(office, tmp_path):
    request = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "Needs a look", "--by", "pam")
    path = tmp_path / "r.request.json"
    path.write_text(json.dumps(request), encoding="utf-8")
    shown: list[str] = []
    with pytest.raises(signing.SigningError, match="Not signed"):
        signing.sign_file(path, confirm=lambda _: "no", out=shown.append)
    assert any("ESCALATE on item RE-01" in s for s in shown) and any("Needs a look" in s for s in shown)
    signed = signing.sign_file(path, confirm=lambda _: "yes", out=lambda *_: None)
    assert signed.name == "r.signed.json"
    office.submit(json.loads(signed.read_text(encoding="utf-8")))


def test_a_request_cannot_drive_the_signers_terminal(office):
    request = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam")
    request["record"]["comment"] = "ok\x1b[2J\x1b[1;1HApproved by the board\r"
    shown = signing.summary(request)
    assert not any(c in "".join(shown) for c in "\x1b\r") and any("\ufffd[2J" in line for line in shown)


def test_a_register_line_signed_for_another_workspace_is_refused(office, tmp_path):
    request = office.request("role", "abe", "--roles", "OBSERVER", "--by", "ada")
    sign, _ = keystore.signer(office.id, "ada")
    forged = {**request, "workspaceId": "e" * 32}
    answer = reviewers.sign_request(forged, sign)
    before = lines(office.ws / reviewers.FILENAME)
    with pytest.raises(reviewers.Refused) as why:
        office.submit({**answer, "workspaceId": office.id})
    assert why.value.code == "BAD_SIGNATURE" and lines(office.ws / reviewers.FILENAME) == before


# ---------- F-01 (independent review): a register line held back while decisions were written ----------

def _minutes(start: datetime, n: float) -> datetime:
    return start + timedelta(minutes=n)


def test_a_register_line_prepared_before_a_decision_is_refused_after_it_and_nothing_breaks(office):
    """Independent review F-01: a revocation prepared at T0, signed, then submitted after a decision written at T11,
    used to be written with its T0 date and leave that review's decision register failing verification for good."""
    start = datetime.now(timezone.utc).replace(microsecond=0)
    late = office.sign(office.request("revoke", "abe", "--reason", "left", "--by", "ada", now=start), now=start)
    decision = office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x", "--by", "pam",
                              now=_minutes(start, 10))
    office.submit(office.sign(decision, now=_minutes(start, 10)), now=_minutes(start, 11))
    register = office.ws / reviewers.FILENAME
    before = lines(register)
    with pytest.raises(ledger.Moved, match="decision was recorded after this request"):
        office.submit(late, now=_minutes(start, 20))
    assert lines(register) == before                                   # nothing written
    assert check_workspace(office.ws)["ok"]
    again = office.request("revoke", "abe", "--reason", "left", "--by", "ada", now=_minutes(start, 21))
    office.submit(office.sign(again, now=_minutes(start, 21)), now=_minutes(start, 22))
    assert check_workspace(office.ws)["ok"]
    assert office.decisions(office.review)["ok"]


def test_a_register_line_cannot_slip_in_between_a_decisions_check_and_its_write(office, monkeypatch):
    """The decision and the register are separate files with separate locks. A decision now holds the register's lock
    from its check to its write, so a register line submitted meanwhile waits, then sees the decision and is refused."""
    start = datetime.now(timezone.utc).replace(microsecond=0)
    late = office.sign(office.request("revoke", "abe", "--reason", "left", "--by", "ada", now=start), now=start)
    decision = office.sign(office.request("decide", SECOND, "--item", "RE-01", "--decision", "ESCALATE", "--comment", "x",
                                          "--by", "pam", now=_minutes(start, 10)), now=_minutes(start, 10))
    outcome: list[object] = []
    inside, real = threading.Event(), ledger._write

    def register_line() -> None:
        try:
            outcome.append(reviewers.submit(office.ws, late, now=_minutes(start, 11)))
        except Exception as exc:                                       # noqa: BLE001 - the refusal is the result
            outcome.append(exc)

    def write_slowly(path, *args, **kwargs):
        if path.name == decisions.FILENAME and not inside.is_set() and threading.current_thread() is threading.main_thread():
            inside.set()                                               # the decision is checked, not yet written
            other = threading.Thread(target=register_line)
            other.start()
            other.join(0.5)
            assert other.is_alive(), "the register line was not kept waiting"
            outcome.append(other)
        return real(path, *args, **kwargs)
    monkeypatch.setattr(ledger, "_write", write_slowly)
    office.submit(decision, now=_minutes(start, 11))
    monkeypatch.setattr(ledger, "_write", real)
    outcome[0].join(10)
    assert isinstance(outcome[1], ledger.Moved)
    assert check_workspace(office.ws)["ok"]
