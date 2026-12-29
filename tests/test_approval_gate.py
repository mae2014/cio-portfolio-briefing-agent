"""Contract 3.0, lot 2: the approval gate on every unsigned path, and the three results of the replay.

Spec docs/CONTRACT-3.0-SPEC.md section 3.4; exit tests: group 18 (unsigned paths), group 20 (b), the `verify` part of
group 20 (c). Saved run files are the synthetic ones of contract/cases/approval/. Temporary folders only.
"""

from __future__ import annotations

import http.client
import json
import shutil
import threading
from pathlib import Path

import pytest

from cio_agent import approval, decisions, ledger
from cio_agent.decisions import (
    FILENAME,
    ReviewNotCleared,
    RunFileUnreadable,
    append_decision,
    parse_request,
    verify_chain,
)
from cio_agent.integrity import check_workspace
from cio_agent.server import main, make_server

CASES = Path(__file__).resolve().parents[1] / "contract" / "cases" / "approval"
RUN_ID = "20261229T000000Z-0000000000a1"
ITEMS = {"RE-01", "RE-02", "RE-03", "RE-04"}
UNDER_2X = "Approval recorded under contract 2.x — without effect under contract 3.0."

# Group 18: every review that is not cleared, by kind (spec line 881).
NOT_CLEARED = {
    "blocked-3.0.0.json": "BLOCKED_DATA_QUALITY",
    "rejected-c07-3.0.0.json": "REJECTED",          # C07 fault, inputsCleared true
    "rejected-input-set-3.0.0.json": "REJECTED",    # INPUT_SET, inputsCleared true
    "unreadable-truncated.json": "UNREADABLE",
    "unreadable-nan.json": "UNREADABLE",
    "unsupported-2.3.0.json": "REJECTED",           # unsupported version
    "rejected-2.2.0.json": "REJECTED",              # a 2.x file rejected by a 3.0 reader
    "cleared-2.2.0.json": "DATA_QUALITY_CLEARED",   # O-2: a cleared 2.x file
}
UNREADABLE = {"unreadable-truncated.json", "unreadable-nan.json"}
OTHERS = ("DEFER", "REJECT", "ESCALATE")


def review(root: Path, name: str) -> Path:
    folder = root / "workspace" / "reviews" / RUN_ID
    folder.mkdir(parents=True)
    shutil.copyfile(CASES / name, folder / "run_output.json")
    return folder


def request(decision: str, item: str = "RE-01") -> dict:
    return parse_request({"item": item, "decision": decision, "author": "A. Chair",
                          "comment": "" if decision == "APPROVE" else "Synthetic remediation"}, ITEMS)


def add(folder: Path, decision: str, item: str = "RE-01") -> dict:
    return append_decision(folder, request(decision, item), ITEMS)


def by_hand(folder: Path, decision: str = "APPROVE", item: str = "RE-01") -> dict:
    """A line added without the gate, with a valid chain: what an older version, or an edit by hand, leaves."""
    def build(earlier):
        previous = [r["seq"] for r in earlier if r["item"] == item]
        return {**request(decision, item), "authorStatus": "SELF_DECLARED", "recordedAt": "2026-12-29T10:00:00+00:00",
                "supersedes": previous[-1] if previous else None, "anchors": decisions.anchors(folder)}
    return ledger.append(folder / FILENAME, build, decisions._check(ITEMS))


def raw(folder: Path) -> bytes:
    path = folder / FILENAME
    return path.read_bytes() if path.exists() else b""


def verify(folder: Path, capsys) -> tuple[int, str]:
    code = main(["verify", "--workspace", str(folder.parents[1])])
    return code, capsys.readouterr().out


def post(port: int, run_id: str, body: dict) -> tuple[int, dict]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("POST", f"/api/reviews/{run_id}/decisions", body=json.dumps(body).encode(),
                 headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
    r = conn.getresponse()
    out = r.status, json.loads(r.read())
    conn.close()
    return out


@pytest.fixture()
def serve():
    servers = []

    def start(workspace: Path) -> int:
        srv = make_server(0, workspace)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        return srv.server_address[1]
    yield start
    for srv in servers:
        srv.shutdown()
        srv.server_close()


# ---------- the fixtures are what they say ----------

def test_each_saved_run_file_has_the_verdict_it_stands_for(tmp_path):
    def _one(name: str) -> Path:
        folder = tmp_path / name
        folder.mkdir()
        shutil.copyfile(CASES / name, folder / "run_output.json")
        return folder
    expected = json.loads((CASES / "expected.json").read_text(encoding="utf-8"))
    for name, state in {**NOT_CLEARED, "cleared-3.0.0.json": "DATA_QUALITY_CLEARED"}.items():
        assert approval.verdict(_one(name))["state"] == state, name
        assert expected[name]["state"] == state, name





# ---------- group 18: APPROVE refused on every unsigned path, nothing written ----------

@pytest.mark.parametrize("name", sorted(NOT_CLEARED))
def test_direct_register_call_refuses_approve_and_writes_nothing(tmp_path, name):
    folder = review(tmp_path, name)
    with pytest.raises(ReviewNotCleared) as exc:
        add(folder, "APPROVE")
    assert exc.value.code == "REVIEW_NOT_CLEARED" and str(exc.value).startswith("REVIEW_NOT_CLEARED")
    assert raw(folder) == b""


@pytest.mark.parametrize("name", sorted(NOT_CLEARED))
def test_http_route_refuses_approve_and_writes_nothing(tmp_path, serve, name):
    """The page records through this route only; an unparseable file is already refused before the gate."""
    folder = review(tmp_path, name)
    port = serve(folder.parents[1])
    status, body = post(port, RUN_ID, {"item": "RE-01", "decision": "APPROVE", "author": "A. Chair", "comment": ""})
    assert status == 409 and body["ok"] is False
    if name != "unreadable-truncated.json":         # a file that is not JSON is refused when the review is opened
        assert body["code"] == "REVIEW_NOT_CLEARED"
    assert raw(folder) == b""


def test_no_command_line_tool_writes_the_register():
    """Group 18 names a command-line path: cio-control has none (serve, backup, restore, verify); cio-briefing writes
    no decision. Proven on the parsers, so a new writer cannot appear unnoticed."""
    from cio_agent import cli, server
    assert "append_decision" not in Path(server.__file__).read_text(encoding="utf-8").split("def main(")[1]
    assert "append_decision" not in Path(cli.__file__).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", sorted(set(NOT_CLEARED) - UNREADABLE))
def test_remediation_stays_open_on_a_review_that_is_not_cleared(tmp_path, name):
    folder = review(tmp_path, name)
    for decision in OTHERS:
        add(folder, decision)
    assert verify_chain(folder, ITEMS)["count"] == 3


@pytest.mark.parametrize("name", sorted(UNREADABLE))
def test_a_file_that_cannot_be_parsed_refuses_every_decision_and_asks_for_a_new_run(tmp_path, name):
    folder = review(tmp_path, name)
    with pytest.raises(ReviewNotCleared, match=r"^REVIEW_NOT_CLEARED \(UNREADABLE"):
        add(folder, "APPROVE")
    for decision in OTHERS:
        with pytest.raises(RunFileUnreadable, match=r"^RUN_FILE_UNREADABLE \(UNREADABLE"):
            add(folder, decision)
    assert raw(folder) == b""


def test_a_missing_run_file_refuses_every_decision(tmp_path):
    folder = tmp_path / "workspace" / "reviews" / RUN_ID
    folder.mkdir(parents=True)
    with pytest.raises(ReviewNotCleared):
        add(folder, "APPROVE")
    with pytest.raises(RunFileUnreadable):
        add(folder, "DEFER")
    assert raw(folder) == b""


def test_a_cleared_3_0_review_accepts_all_four(tmp_path, serve):
    folder = review(tmp_path, "cleared-3.0.0.json")
    for decision in ("APPROVE", *OTHERS):
        add(folder, decision)
    port = serve(folder.parents[1])
    status, body = post(port, RUN_ID, {"item": "RE-02", "decision": "APPROVE", "author": "A. Chair", "comment": ""})
    assert status == 201 and body["effect"]["approved"] == ["RE-02"] and body["eligibility"]["ineligible"] == []
    assert body["effect"]["inForce"]["RE-01"] == {"line": 4, "decision": "ESCALATE"}
    state = check_workspace(folder.parents[1])
    assert state["ok"] and state["verify_ok"] and state["ineligible"] == []


def test_a_hand_added_approve_on_a_3_0_review_that_is_not_cleared(tmp_path, capsys):
    """Integrity passes, APPROVED_NOT_CLEARED, not in force, verify fails; DEFER, REJECT, ESCALATE still recorded."""
    folder = review(tmp_path, "blocked-3.0.0.json")
    by_hand(folder)
    state = check_workspace(folder.parents[1])
    assert state["ok"] and not state["problems"]                      # integrity
    assert [(i["line"], i["item"], i["code"]) for i in state["ineligible"]] == [(1, "RE-01", "APPROVED_NOT_CLEARED")]
    (reg,) = state["registers"]
    assert reg["integrity"] == "PASS" and reg["approved"] == [] and "RE-01" not in reg["in_force"]
    assert state["verify_ok"] is False
    code, out = verify(folder, capsys)
    assert code == 1 and "decisions.jsonl, line 1, item RE-01: APPROVED_NOT_CLEARED. (BLOCKED_DATA_QUALITY)" in out
    assert "Verified" not in out
    for decision in OTHERS:
        add(folder, decision, "RE-02")
    assert verify_chain(folder, ITEMS)["count"] == 4


def test_unsigned_approve_then_reject_puts_the_reject_in_force(tmp_path):
    folder = review(tmp_path, "cleared-3.0.0.json")
    add(folder, "APPROVE")
    add(folder, "REJECT")
    (reg,) = check_workspace(folder.parents[1])["registers"]
    assert reg["in_force"]["RE-01"] == {"line": 2, "decision": "REJECT"} and reg["approved"] == []


def test_a_cleared_3_0_approval_is_in_force(tmp_path):
    folder = review(tmp_path, "cleared-3.0.0.json")
    add(folder, "APPROVE")
    (reg,) = check_workspace(folder.parents[1])["registers"]
    assert reg["approved"] == ["RE-01"] and reg["in_force"]["RE-01"] == {"line": 1, "decision": "APPROVE"}


# ---------- the time between check and write ----------

def test_the_run_file_changed_after_the_page_was_opened(tmp_path, serve):
    """The page opened a cleared review; its file is then replaced: the gate reads the bytes at the write."""
    folder = review(tmp_path, "cleared-3.0.0.json")
    port = serve(folder.parents[1])
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("GET", f"/api/reviews/{RUN_ID}/decisions", headers={"Host": f"127.0.0.1:{port}"})
    assert conn.getresponse().status == 200
    conn.close()
    shutil.copyfile(CASES / "blocked-3.0.0.json", folder / "run_output.json")
    status, body = post(port, RUN_ID, {"item": "RE-01", "decision": "APPROVE", "author": "A. Chair", "comment": ""})
    assert status == 409 and body["code"] == "REVIEW_NOT_CLEARED" and raw(folder) == b""


def test_the_file_changed_inside_the_write_is_read_at_the_write(tmp_path, monkeypatch):
    """The last read of the run file comes after everything else the writer does under the lock."""
    folder = review(tmp_path, "cleared-3.0.0.json")
    real = decisions.anchors

    def swap(review_folder):
        heads = real(review_folder)
        shutil.copyfile(CASES / "blocked-3.0.0.json", review_folder / "run_output.json")
        return heads
    monkeypatch.setattr(decisions, "anchors", swap)
    with pytest.raises(ReviewNotCleared):
        add(folder, "APPROVE")
    assert raw(folder) == b""


def test_two_concurrent_writers(tmp_path, monkeypatch):
    """Writer A holds the register's lock; the file is replaced; writer B's APPROVE waits, then reads the new bytes."""
    folder = review(tmp_path, "cleared-3.0.0.json")
    inside, release = threading.Event(), threading.Event()
    real = decisions.anchors

    def slow(review_folder):
        if threading.current_thread().name == "A":
            inside.set()
            assert release.wait(10)
        return real(review_folder)
    monkeypatch.setattr(decisions, "anchors", slow)
    results: dict[str, object] = {}

    def run(name, decision):
        try:
            results[name] = add(folder, decision)["decision"]
        except Exception as exc:  # noqa: BLE001 (the test reads the class)
            results[name] = exc

    a = threading.Thread(target=run, args=("A", "DEFER"), name="A")
    b = threading.Thread(target=run, args=("B", "APPROVE"), name="B")
    a.start()
    assert inside.wait(10)
    b.start()
    b.join(0.3)
    assert b.is_alive()                                   # B waits for the lock
    shutil.copyfile(CASES / "blocked-3.0.0.json", folder / "run_output.json")
    release.set()
    a.join(10)
    b.join(10)
    assert results["A"] == "DEFER" and isinstance(results["B"], ReviewNotCleared)
    assert [r["decision"] for r in verify_chain(folder, ITEMS)["records"]] == ["DEFER"]


# ---------- group 20 (b): a 2.x register with an earlier APPROVE ----------

@pytest.mark.parametrize("version", ["2.0.0", "2.1.0", "2.2.0"])
def test_a_2x_register_with_an_earlier_approve(tmp_path, capsys, version):
    folder = review(tmp_path, "cleared-2.2.0.json")
    if version != "2.2.0":
        run = json.loads((folder / "run_output.json").read_text(encoding="utf-8"))
        (folder / "run_output.json").write_text(json.dumps({**run, "contractVersion": version}), encoding="utf-8")
    verdict = approval.verdict(folder)["state"]
    by_hand(folder)
    state = check_workspace(folder.parents[1])
    assert state["ok"] and state["verify_ok"]                           # integrity PASS; verify passes for this alone
    assert [(i["line"], i["item"], i["code"]) for i in state["ineligible"]] == [(1, "RE-01", "APPROVED_UNDER_2X")]
    (reg,) = state["registers"]
    assert reg["approved"] == [] and "RE-01" not in reg["in_force"]     # never in force, never counted
    code, out = verify(folder, capsys)
    assert code == 0
    assert f"line 1, item RE-01: APPROVED_UNDER_2X. {UNDER_2X} ({verdict})" in out
    with pytest.raises(ReviewNotCleared):
        add(folder, "APPROVE", "RE-02")
    add(folder, "DEFER", "RE-02")
    assert verify_chain(folder, ITEMS)["count"] == 2


@pytest.mark.parametrize("version", ["1.0.0", "2.3.0", "2.2", "3.0.1", None])
def test_any_other_version_than_the_three_historical_ones_is_not_cleared(tmp_path, version):
    """Directive E: only 2.0.0, 2.1.0 and 2.2.0 are historical; everything else is APPROVED_NOT_CLEARED."""
    folder = review(tmp_path, "cleared-2.2.0.json")
    run = json.loads((folder / "run_output.json").read_text(encoding="utf-8"))
    (folder / "run_output.json").write_text(json.dumps({**run, "contractVersion": version}), encoding="utf-8")
    by_hand(folder)
    state = check_workspace(folder.parents[1])
    assert [i["code"] for i in state["ineligible"]] == ["APPROVED_NOT_CLEARED"] and state["verify_ok"] is False


def test_one_byte_changed_in_that_line_fails_integrity_not_eligibility(tmp_path, capsys):
    folder = review(tmp_path, "cleared-2.2.0.json")
    by_hand(folder)
    by_hand(folder, "DEFER", "RE-02")
    data = bytearray(raw(folder))
    data[data.index(b"A. Chair")] = ord("B")
    (folder / FILENAME).write_bytes(bytes(data))
    state = check_workspace(folder.parents[1])
    assert not state["ok"] and state["verify_ok"] is False
    (problem,) = state["problems"]
    assert problem["journal"] == "decisions" and "APPROVED" not in problem["error"]
    # eligibility is computed independently: the line is still named, flagged as not vouched for by the chain
    assert [(i["line"], i["code"], i["vouched"]) for i in state["ineligible"]] == [(1, "APPROVED_UNDER_2X", False)]
    code, out = verify(folder, capsys)
    failure = next(line for line in out.splitlines() if "decisions.jsonl, line 2:" in line)
    assert code == 1 and "VERIFICATION FAILED" in out and "APPROVED" not in failure     # the cause is integrity


# ---------- group 20 (c), verify part: no global result hides an ineligible approval ----------

@pytest.mark.parametrize("name, code", [("cleared-2.2.0.json", "APPROVED_UNDER_2X"), ("blocked-3.0.0.json", "APPROVED_NOT_CLEARED")])
def test_verify_never_says_all_is_well_without_the_count_and_each_line(tmp_path, capsys, name, code):
    folder = review(tmp_path, name)
    by_hand(folder, "APPROVE", "RE-01")
    by_hand(folder, "APPROVE", "RE-03")
    _, out = verify(folder, capsys)
    lines = out.strip().splitlines()
    for word in ("All passed", "Verified", "verified", " OK"):
        assert word not in out, word
    assert "Approvals without effect: 2" in lines[-1] and code in lines[-1]          # the final summary line counts them
    for line, item in ((1, "RE-01"), (2, "RE-03")):
        assert f"decisions.jsonl, line {line}, item {item}: {code}" in out


# ---------- fixes asked by the coordinating session before the commit ----------

def test_an_unreadable_file_that_claims_2x_is_not_cleared_not_under_2x(tmp_path):
    """The version is the validator's own reading (None for an UNREADABLE file), never a laxer second parse."""
    folder = tmp_path / "workspace" / "reviews" / RUN_ID
    folder.mkdir(parents=True)
    (folder / "run_output.json").write_bytes(b'{"contractVersion":"2.2.0","x":NaN}')
    by_hand(folder)
    (entry,) = check_workspace(folder.parents[1])["ineligible"]
    assert entry["code"] == "APPROVED_NOT_CLEARED" and entry["verdict"] == "UNREADABLE"


def test_ineligible_approvals_are_named_when_integrity_fails(tmp_path, capsys):
    """Chain broken at line 1, APPROVE at line 2, 2.2 review: integrity FAIL, and the approval is still named."""
    folder = review(tmp_path, "cleared-2.2.0.json")
    by_hand(folder, "DEFER", "RE-02")
    by_hand(folder, "APPROVE", "RE-01")
    data = bytearray(raw(folder))
    data[data.index(b"Synthetic remediation")] = ord("s")             # line 1 altered: line 2 no longer matches
    (folder / FILENAME).write_bytes(bytes(data))
    state = check_workspace(folder.parents[1])
    (reg,) = state["registers"]
    assert reg["integrity"] == "FAIL" and reg["in_force"] == {} and reg["approved"] == []
    assert [(i["line"], i["item"], i["code"], i["vouched"]) for i in state["ineligible"]] == [(2, "RE-01", "APPROVED_UNDER_2X", False)]
    _, out = verify(folder, capsys)
    assert "line 2, item RE-01: APPROVED_UNDER_2X" in out and "Approvals without effect: 1" in out.strip().splitlines()[-1]


def test_approvals_of_a_review_that_cannot_be_read_are_named(tmp_path, capsys):
    folder = review(tmp_path, "cleared-3.0.0.json")
    add(folder, "APPROVE")
    (folder / "run_output.json").write_bytes(b"{ not json")
    state = check_workspace(folder.parents[1])
    assert any(p["journal"] == "review" for p in state["problems"])
    assert [(i["line"], i["item"], i["code"]) for i in state["ineligible"]] == [(1, "RE-01", "APPROVED_NOT_CLEARED")]
    code, out = verify(folder, capsys)
    assert code == 1 and "line 1, item RE-01: APPROVED_NOT_CLEARED" in out


def test_a_validator_that_fails_refuses_approve_but_not_remediation(tmp_path, monkeypatch):
    """An installation fault: APPROVE refused, DEFER, REJECT and ESCALATE recorded, nothing called unreadable."""
    from cio_agent import contract_v3

    def broken(raw):
        raise FileNotFoundError("validate_contract.py")
    folder = review(tmp_path, "cleared-3.0.0.json")
    monkeypatch.setattr(contract_v3, "validate_bytes", broken)
    with pytest.raises(ReviewNotCleared) as exc:
        add(folder, "APPROVE")
    assert str(exc.value) == "REVIEW_NOT_CLEARED (VERDICT_NOT_COMPUTED)" and "UNREADABLE" not in str(exc.value)
    for decision in OTHERS:
        add(folder, decision)
    assert verify_chain(folder, ITEMS)["count"] == 3


def test_page_and_api_messages_are_code_verdict_and_version_only(tmp_path, serve):
    folder = review(tmp_path, "cleared-2.2.0.json")
    port = serve(folder.parents[1])
    status, body = post(port, RUN_ID, {"item": "RE-01", "decision": "APPROVE", "author": "A. Chair", "comment": ""})
    assert (status, body["code"], body["error"]) == (409, "REVIEW_NOT_CLEARED", "REVIEW_NOT_CLEARED (DATA_QUALITY_CLEARED, contract 2.2.0)")


@pytest.fixture()
def ineligible_workspace(tmp_path):
    folder = review(tmp_path, "blocked-3.0.0.json")
    by_hand(folder)
    return folder


def test_backup_names_the_approvals_without_effect(ineligible_workspace, tmp_path, capsys):
    ws = ineligible_workspace.parents[1]
    assert main(["backup", "--workspace", str(ws), "--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert any("line 1, item RE-01: APPROVED_NOT_CLEARED" in line for line in out) and out[-1].startswith("Approvals without effect: 1")


def test_restore_never_says_every_chain_verified_alone(ineligible_workspace, tmp_path, capsys):
    ws = ineligible_workspace.parents[1]
    assert main(["backup", "--workspace", str(ws), "--out", str(tmp_path / "out")]) == 0
    capsys.readouterr()
    (archive,) = (tmp_path / "out").iterdir()
    assert main(["restore", str(archive), "--workspace", str(tmp_path / "restored")]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert "every chain verified" in out[0]
    assert any("line 1, item RE-01: APPROVED_NOT_CLEARED" in line for line in out) and out[-1].startswith("Approvals without effect: 1")


def test_start_up_names_the_approvals_without_effect(ineligible_workspace, capsys):
    from cio_agent.server import print_integrity
    srv = make_server(0, ineligible_workspace.parents[1])
    try:
        print_integrity(srv.integrity)                      # what `serve` prints at start-up
    finally:
        srv.server_close()
    out = capsys.readouterr().out.strip().splitlines()
    assert "Verified" not in "\n".join(out) and out[-1].startswith("Approvals without effect: 1")


def test_integrity_and_decisions_routes_carry_the_three_results(ineligible_workspace, serve):
    port = serve(ineligible_workspace.parents[1])
    for path in ("/api/integrity", f"/api/reviews/{RUN_ID}/decisions"):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        conn.request("GET", path, headers={"Host": f"127.0.0.1:{port}"})
        body = json.loads(conn.getresponse().read())
        conn.close()
        if path == "/api/integrity":
            state = body["integrity"]
            assert state["ok"] and state["verify_ok"] is False
            assert [(i["line"], i["item"], i["code"]) for i in state["ineligible"]] == [(1, "RE-01", "APPROVED_NOT_CLEARED")]
        else:
            assert [(i["line"], i["code"]) for i in body["eligibility"]["ineligible"]] == [(1, "APPROVED_NOT_CLEARED")]
            assert body["effect"] == {"inForce": {}, "approved": []}


def test_only_the_three_historical_versions_are_2x():
    """Directive E, pinned on the constant itself: the validator reads an unsupported version as None, so no file can
    reach an extra entry of this list."""
    assert approval.HISTORICAL == ("2.0.0", "2.1.0", "2.2.0")


def test_a_file_the_validator_finds_unreadable_refuses_every_decision_even_if_python_parses_it(tmp_path):
    """1e999 is parsed by Python's json (as infinity) but is UNREADABLE to both validators (spec 2.5): no decision."""
    folder = tmp_path / "workspace" / "reviews" / RUN_ID
    folder.mkdir(parents=True)
    text = (CASES / "cleared-3.0.0.json").read_text(encoding="utf-8")
    (folder / "run_output.json").write_text(text.replace('"totalMarketValue": 120000000.0', '"totalMarketValue": 1e999', 1), encoding="utf-8")
    assert approval.verdict(folder)["state"] == "UNREADABLE"
    with pytest.raises(RunFileUnreadable):
        add(folder, "DEFER")
    assert raw(folder) == b""
