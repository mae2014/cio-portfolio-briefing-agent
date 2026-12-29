"""Decision API of the local workspace server: recording, access checks, tamper reports, engine output untouched."""

from __future__ import annotations

import hashlib
import http.client
import json
import threading
from pathlib import Path

import pytest
from declared_dates import declared

from cio_agent.server import CSV_FILES, MAX_DECISION_BYTES, RequestError, make_server, run_engine, save_review

CLEARED_RUN = Path(__file__).resolve().parents[1] / "contract" / "cases" / "approval" / "cleared-3.0.0.json"

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
SETTINGS = {
    "institution": "Test Office", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13",
    "data_cutoff": "2026-11-13T17:00:00+03:00", "committee_date": "2026-11-17", "currency": "USD", "liquidity_floor": 5000000,
    "source_dates": declared("2026-11-13"),
}
OK = {"item": "RE-01", "decision": "APPROVE", "author": "A. Chair", "comment": ""}


def call(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    data = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
    conn.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", **(headers or {})})
    r = conn.getresponse()
    out = r.status, json.loads(r.read())
    conn.close()
    return out


@pytest.fixture()
def review(tmp_path):
    files = {n: (SAMPLE / n).read_text(encoding="utf-8") for n in CSV_FILES}
    status, body = run_engine(SETTINGS, files, tmp_path / "ws")
    assert status == 200
    srv = make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    folder = Path(body["savedTo"])
    yield srv.server_address[1], f"/api/reviews/{folder.name}/decisions", folder, body, files
    srv.shutdown()
    srv.server_close()


@pytest.fixture()
def cleared(tmp_path):
    """Contract 3.0, lot 2: a saved cleared 3.0.0 review (the engine writes 2.2.0 until lot 3, where APPROVE is refused).
    Same shape as ``review``: port, route, folder, {"run": run}, None."""
    run = json.loads(CLEARED_RUN.read_text(encoding="utf-8"))
    folder = tmp_path / "ws" / "reviews" / run["reporting"]["runId"]
    folder.mkdir(parents=True)
    (folder / "run_output.json").write_bytes(CLEARED_RUN.read_bytes())
    srv = make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], f"/api/reviews/{folder.name}/decisions", folder, {"run": run}, None
    srv.shutdown()
    srv.server_close()


def test_empty_then_recorded_then_corrected(cleared):
    review = cleared
    port, path, folder, run, _ = review
    status, body = call(port, "GET", path)
    total = len(run["run"]["reviewQueue"])
    assert status == 200 and (body["decided"], body["total"], body["decisions"]) == (0, total, []) and body["chain"]["ok"]
    assert not (folder / "decisions.jsonl").exists()
    status, body = call(port, "POST", path, OK)
    assert status == 201 and body["decided"] == 1 and body["record"]["authorStatus"] == "SELF_DECLARED"
    assert body["record"]["recordedAt"].endswith("+00:00")
    status, body = call(port, "POST", path, {**OK, "decision": "REJECT", "comment": "Corrected"})
    assert status == 201 and body["decided"] == 1 and body["current"] == {"RE-01": 2} and body["record"]["supersedes"] == 1
    assert len(call(port, "GET", path)[1]["decisions"]) == 2


def test_engine_output_is_never_modified(review):
    port, path, folder, _, _ = review

    def digest():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file() and p.name != "decisions.jsonl"}

    before = digest()
    assert {"run_output.json", "briefing.md"} <= set(before)
    # Lot 2: the engine writes 2.2.0 until lot 3, so APPROVE is refused here (REVIEW_NOT_CLEARED). Lot 3: APPROVE on a
    # cleared engine review must give 201 again (hand-over note).
    for d in ("REJECT", "DEFER", "ESCALATE"):
        assert call(port, "POST", path, {**OK, "decision": d, "comment": "x"})[0] == 201
    status, body = call(port, "POST", path, {**OK, "decision": "APPROVE", "comment": "x"})
    assert (status, body["code"]) == (409, "REVIEW_NOT_CLEARED")
    assert digest() == before


def test_saved_review_cannot_be_overwritten(review):
    _, _, folder, body, files = review
    with pytest.raises(RequestError, match="already saved"):
        save_review(folder.parents[1], body["run"], "other", SETTINGS, files)
    assert (folder / "briefing.md").read_text(encoding="utf-8") == body["briefing"]


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("headers", [{"Host": "evil.example"}, {"Origin": "http://evil.example"}, {"Origin": "null"}])
def test_foreign_requests_are_refused(review, method, headers):
    port, path, folder, _, _ = review
    assert call(port, method, path, OK if method == "POST" else None, headers)[0] == 403
    assert not (folder / "decisions.jsonl").exists()


def test_same_origin_is_accepted(cleared):
    port, path, *_ = cleared
    assert call(port, "POST", path, OK, {"Origin": f"http://127.0.0.1:{port}"})[0] == 201


@pytest.mark.parametrize("rid", ["..%2F..%2Fetc", "..", "20261122T000000Z-zzzzzzzzzzzz", "20261122T000000Z-000000000000"])
@pytest.mark.parametrize("method", ["GET", "POST"])
def test_unknown_or_invalid_review_ids(review, rid, method):
    assert call(review[0], method, f"/api/reviews/{rid}/decisions", OK if method == "POST" else None)[0] == 404


@pytest.mark.parametrize("body, status", [
    (b"{", 400), (b"[]", 400), (b"\xff", 400), (b"[" * 8000, 400), (b"", 413), (b" " * (MAX_DECISION_BYTES + 1), 413),
    ({**OK, "item": "RE-99"}, 400), ({**OK, "decision": "EXECUTE"}, 400), ({**OK, "author": ""}, 400),
    ({**OK, "decision": "DEFER"}, 400), ({**OK, "recordedAt": "2020-01-01T00:00:00+00:00"}, 400),
    (b'{"item":"RE-01","decision":"APPROVE","author":"\\ud800"}', 400),
])
def test_bad_bodies_record_nothing(review, body, status):
    port, path, folder, _, _ = review
    assert call(port, "POST", path, body)[0] == status
    assert not (folder / "decisions.jsonl").exists()


def test_content_type_is_required(review):
    assert call(review[0], "POST", review[1], OK, {"Content-Type": "text/plain"})[0] == 415


def test_alteration_is_reported_and_blocks_recording(cleared):
    port, path, folder, _, _ = cleared
    for item in ("RE-01", "RE-02"):
        assert call(port, "POST", path, {**OK, "item": item})[0] == 201
    log = folder / "decisions.jsonl"
    log.write_bytes(log.read_bytes().replace(b"A. Chair", b"B. Chair", 1))
    altered = log.read_bytes()
    status, body = call(port, "GET", path)
    assert status == 200 and body["chain"]["ok"] is False and body["chain"]["line"] == 2
    assert body["decided"] == 0 and body["current"] == {}      # an altered register supports no count
    assert call(port, "POST", path, OK)[0] == 409
    assert log.read_bytes() == altered


def test_expected_head_detects_truncation(cleared):
    port, path, folder, _, _ = cleared
    call(port, "POST", path, OK)
    head = call(port, "POST", path, OK)[1]["chain"]["head"]
    log = folder / "decisions.jsonl"
    log.write_bytes(log.read_bytes().splitlines(keepends=True)[0])
    assert call(port, "GET", path)[1]["chain"]["ok"] is True
    assert call(port, "GET", f"{path}?head={head}")[1]["chain"]["ok"] is False
    assert call(port, "GET", f"{path}?head=bad")[0] == 400


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
def test_no_edit_or_delete_method(review, method):
    conn = http.client.HTTPConnection("127.0.0.1", review[0], timeout=10)
    conn.request(method, review[1], headers={"Host": f"127.0.0.1:{review[0]}"})
    assert conn.getresponse().status == 501
    conn.close()


@pytest.mark.parametrize("journal", ["controls", "analyst_calls"])
def test_a_corrupted_journal_the_decision_would_anchor_answers_409_and_records_nothing(cleared, journal):
    """AUD-020: JournalError (a ChainError, not a ValueError) reaches its own 409 handler through the real API, and the
    decision register is left byte for byte as it was."""
    port, path, folder, _, _ = cleared
    assert call(port, "POST", path, OK)[0] == 201
    register = (folder / "decisions.jsonl").read_bytes()
    target = folder / "controls.jsonl" if journal == "controls" else folder.parent.parent / "analyst_calls.jsonl"
    target.write_bytes(b"not a journal line\n")
    status, body = call(port, "POST", path, {**OK, "decision": "REJECT", "comment": "Corrected"})
    label = "Control journal" if journal == "controls" else "Analyst call journal"
    assert status == 409 and not body["ok"] and body["error"].startswith(f"Nothing was recorded: The {label} fails verification"), body
    assert (folder / "decisions.jsonl").read_bytes() == register
    status, body = call(port, "GET", path)
    assert status == 200 and len(body["decisions"]) == 1 and body["chain"]["ok"]


def test_defer_then_approve_on_a_cleared_review_supersedes_and_is_in_force(cleared):
    """Lot 2 condition (b): the DEFER -> APPROVE correction, at API level, while no page test can approve (lot 4)."""
    port, path, *_ = cleared
    assert call(port, "POST", path, {**OK, "decision": "DEFER", "comment": "Wait"})[0] == 201
    status, body = call(port, "POST", path, OK)
    assert status == 201 and body["record"]["supersedes"] == 1 and body["current"] == {"RE-01": 2}
    assert body["effect"]["inForce"]["RE-01"] == {"line": 2, "decision": "APPROVE"} and body["effect"]["approved"] == ["RE-01"]
    assert body["eligibility"]["ineligible"] == []
