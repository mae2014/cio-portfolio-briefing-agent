"""Receipts of the decision register: a changed last line or removed final lines, invisible to the chain alone, are
caught against a receipt kept elsewhere, in the workspace and in an archive whose manifest was recomputed."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from analyst_helpers import BASE
from workspace_helpers import SECOND, decide, workspace

from cio_agent import backup as bk
from cio_agent import receipt
from cio_agent.decisions import verify_chain
from cio_agent.integrity import check_workspace
from cio_agent.server import main, make_server

A = BASE["reporting"]["runId"]
MISMATCH = "Lines removed or rewritten after this receipt"


@pytest.fixture()
def ws(tmp_path):
    return workspace(tmp_path)


def receipt_now(folder: Path) -> str:
    return receipt.of(folder.name, verify_chain(folder))["text"]


def last_defer_to_approve(path: Path) -> None:
    """The forgery that was accepted: DEFER becomes APPROVE in the last line (still a valid record)."""
    lines = path.read_bytes().split(b"\n")
    assert b'"decision":"DEFER"' in lines[-2]
    lines[-2] = lines[-2].replace(b'"decision":"DEFER"', b'"decision":"APPROVE"')
    path.write_bytes(b"\n".join(lines))


def drop_last_two(path: Path) -> None:
    lines = path.read_bytes().split(b"\n")
    path.write_bytes(b"\n".join(lines[:-3]) + b"\n")


FORGERIES = [pytest.param(last_defer_to_approve, id="last-line-rewritten"), pytest.param(drop_last_two, id="last-two-removed")]


def test_the_receipt_is_the_short_head_and_the_time_of_the_last_decision(ws):
    state = verify_chain(ws["b"])
    r = receipt.of(SECOND, state)
    assert r["fingerprint"] == state["head"][:12] and len(r["fingerprint"]) == 12
    assert r["text"] == f"{SECOND}={state['head'][:12]}" and r["recordedAt"] == state["records"][-1]["recordedAt"]
    assert r["count"] == 3 and receipt.parse(r["text"]) == (SECOND, r["fingerprint"])
    assert receipt.of(SECOND, verify_chain(ws["b"].parent / "nowhere")) is None        # nothing recorded: no receipt


@pytest.mark.parametrize("forge", FORGERIES)
def test_in_the_workspace_the_chain_alone_misses_it_and_the_receipt_catches_it(ws, forge, capsys):
    kept = receipt_now(ws["b"])
    forge(ws["b"] / "decisions.jsonl")
    assert check_workspace(ws["ws"])["ok"]                                  # the gap, stated plainly
    state = check_workspace(ws["ws"], dict([receipt.parse(kept)]))
    assert not state["ok"] and [p["review"]["id"] for p in state["problems"]] == [SECOND]
    assert state["problems"][0]["file"] == "decisions.jsonl" and MISMATCH in state["problems"][0]["error"]
    assert main(["verify", "--workspace", str(ws["ws"]), "--expect", kept]) == 1
    out = capsys.readouterr().out
    assert "VERIFICATION FAILED" in out and f"Receipt {kept}: DOES NOT MATCH" in out and MISMATCH in out


@pytest.mark.parametrize("forge", FORGERIES)
def test_in_an_archive_with_its_manifest_recomputed_the_receipt_refuses_the_restore(ws, tmp_path, forge, capsys):
    kept = receipt_now(ws["b"])
    forge(ws["b"] / "decisions.jsonl")
    forged = bk.backup(ws["ws"], tmp_path / "forged")                   # manifest rebuilt to match the forgery
    assert bk.restore(forged, tmp_path / "accepted")["reviews"] == 2      # without a receipt: accepted, as reported
    with pytest.raises(bk.BackupError, match=f"decisions.jsonl of review {SECOND} \\({MISMATCH}"):
        bk.restore(forged, tmp_path / "restored", expect=dict([receipt.parse(kept)]))
    assert not (tmp_path / "restored").exists()
    assert main(["restore", str(forged), "--workspace", str(tmp_path / "cli"), "--expect", kept]) == 1
    assert MISMATCH in capsys.readouterr().err and not (tmp_path / "cli").exists()


def test_decisions_recorded_after_the_receipt_are_counted_not_refused(ws, tmp_path, capsys):
    kept = receipt_now(ws["a"])
    decide(ws["a"], BASE, 2)                                              # two more entries, legitimately
    assert main(["verify", "--workspace", str(ws["ws"]), "--expect", kept]) == 0
    assert f"Receipt {kept}: matches the register after entry 3 (2 entries recorded since)." in capsys.readouterr().out
    archive = bk.backup(ws["ws"], tmp_path / "out")
    assert bk.restore(archive, tmp_path / "restored", expect=dict([receipt.parse(kept)]))["reviews"] == 2


def test_the_full_fingerprint_and_capitals_are_accepted(ws, capsys):
    full = verify_chain(ws["a"])["head"]
    assert main(["verify", "--workspace", str(ws["ws"]), "--expect", f" {A} = {full.upper()} "]) == 0
    assert "no entry recorded since" in capsys.readouterr().out


@pytest.mark.parametrize("text", ["", "abc", f"{A}=12345", f"{A}=zzzzzzzzzzzz", f"{A}={'a' * 65}", "review=0123456789ab", f"{A}:0123456789ab"])
def test_a_badly_written_receipt_is_refused_with_its_form(ws, text, capsys):
    with pytest.raises(SystemExit):
        main(["verify", "--workspace", str(ws["ws"]), "--expect", text])
    assert "<review>=<fingerprint>" in capsys.readouterr().err


def test_a_receipt_for_a_missing_review_or_a_different_review_fails(ws, capsys):
    assert main(["verify", "--workspace", str(ws["ws"]), "--expect", "20200101T000000Z-000000000000=0123456789ab"]) == 1
    assert "not in the workspace" in capsys.readouterr().out
    decide(ws["b"], ws["run_b"], 1)
    other = receipt_now(ws["b"]).split("=")[1]
    assert main(["verify", "--workspace", str(ws["ws"]), "--expect", f"{A}={other}"]) == 1       # B's receipt is not A's


def test_expect_is_only_for_verify_and_restore_and_one_receipt_per_review(ws, tmp_path):
    with pytest.raises(SystemExit):
        main(["backup", "--workspace", str(ws["ws"]), "--out", str(tmp_path), "--expect", receipt_now(ws["a"])])
    with pytest.raises(SystemExit):
        main(["verify", "--workspace", str(ws["ws"]), "--expect", f"{A}=0123456789ab", "--expect", f"{A}=ba9876543210"])


def test_the_local_api_compares_a_receipt_and_gives_the_current_one(ws):
    kept = receipt_now(ws["b"])
    last_defer_to_approve(ws["b"] / "decisions.jsonl")
    srv = make_server(0, ws["ws"])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        def get(path):
            try:
                with urllib.request.urlopen(urllib.request.Request(base + path, headers=live_session.headers(srv.server_address[1]))) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        status, body = get("/api/integrity?expect=" + urllib.request.quote(kept))
        assert status == 200 and not body["integrity"]["ok"] and MISMATCH in body["integrity"]["receipts"][0]["error"]
        status, body = get("/api/integrity?expect=" + urllib.request.quote(receipt_now(ws["a"])))
        assert status == 200 and body["integrity"]["ok"] and body["integrity"]["receipts"][0]["entry"] == 3
        status, body = get("/api/integrity?expect=nope")
        assert status == 400 and "<review>=<fingerprint>" in body["error"]
        status, body = get(f"/api/reviews/{A}/decisions")
        assert body["receipt"]["text"] == receipt_now(ws["a"]) and body["receipt"]["recordedAt"] == body["decisions"][-1]["recordedAt"]
    finally:
        srv.shutdown()
        srv.server_close()
