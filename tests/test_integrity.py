"""Every chain is verified at `serve` start-up and by `cio-control verify`; a broken one is named, the others stay readable."""

from __future__ import annotations

import http.client
import json
import threading

import pytest
from analyst_helpers import BASE
from workspace_helpers import SECOND, SECOND_NAME, flip, workspace

from cio_agent.integrity import check_workspace
from cio_agent.server import main, make_server

A = BASE["reporting"]["runId"]


@pytest.fixture()
def ws(tmp_path):
    return workspace(tmp_path)


def test_a_sound_workspace_passes(ws, capsys):
    state = check_workspace(ws["ws"])
    assert state == {"ok": True, "reviews": 2, "journals": 3, "problems": [], "receipts": [],
                     "ineligible": [], "verify_ok": True, "registers": state["registers"]}       # lot 2: three results
    assert [(r["integrity"], r["approved"]) for r in state["registers"]] == [("PASS", []), ("PASS", [])]
    assert main(["verify", "--workspace", str(ws["ws"])]) == 0
    assert "every chain holds" in capsys.readouterr().out


@pytest.mark.parametrize("line", [1, 2])
def test_one_byte_changed_in_a_decision_register_is_found_and_named(ws, capsys, line):
    flip(ws["b"] / "decisions.jsonl", line)
    state = check_workspace(ws["ws"])
    assert not state["ok"] and len(state["problems"]) == 1
    p = state["problems"][0]
    assert p["journal"] == "decisions" and p["file"] == "decisions.jsonl" and p["line"] == line + 1
    assert p["review"] == {"id": SECOND, "institution": SECOND_NAME, "period": BASE["reporting"]["period"]}
    assert main(["verify", "--workspace", str(ws["ws"])]) == 1
    out = capsys.readouterr().out
    assert "VERIFICATION FAILED" in out and SECOND_NAME in out and SECOND in out and f"decisions.jsonl, line {line + 1}" in out
    assert A not in out                                         # the other review is not reported


def test_the_workspace_journals_and_an_unreadable_review_are_named(ws):
    flip(ws["ws"] / "analyst_consent.jsonl", 1)
    (ws["ws"] / "analyst_consent.jsonl").write_bytes((ws["ws"] / "analyst_consent.jsonl").read_bytes() + b'{"seq":2}\n')
    (ws["a"] / "run_output.json").write_text("{", encoding="utf-8")
    problems = {(p["journal"], (p["review"] or {}).get("id")) for p in check_workspace(ws["ws"])["problems"]}
    assert problems == {("analyst_consent", None), ("review", A)}


def request(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path, headers={"Host": f"127.0.0.1:{port}"})
    r = c.getresponse()
    body = json.loads(r.read())
    c.close()
    return r.status, body


def test_serve_checks_at_start_up_and_the_other_reviews_still_read(ws):
    flip(ws["b"] / "decisions.jsonl", 1)
    srv = make_server(0, ws["ws"])
    try:
        assert [p["review"]["id"] for p in srv.integrity["problems"]] == [SECOND]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]
        status, body = request(port, "/api/integrity")
        assert status == 200 and body["ok"] and not body["integrity"]["ok"] and body["integrity"]["problems"][0]["review"]["institution"] == SECOND_NAME
        status, body = request(port, f"/api/reviews/{A}/decisions")
        assert status == 200 and body["chain"]["ok"] and body["decided"] == 3
        status, body = request(port, f"/api/reviews/{SECOND}")
        assert status == 200 and body["run"]["reporting"]["institution"] == SECOND_NAME   # the altered review is still readable
        status, body = request(port, f"/api/reviews/{SECOND}/decisions")
        assert status == 200 and not body["chain"]["ok"]
    finally:
        srv.shutdown()
        srv.server_close()
    log = (ws["ws"] / "logs" / "cio-control.log").read_text(encoding="utf-8")
    assert f"INTEGRITY_FAILED journal=decisions review={SECOND} line=2" in log and SECOND_NAME not in log
