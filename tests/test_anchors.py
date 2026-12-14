"""Anchors: each decision records the heads of the Control journal and of the Analyst call journal, so a receipt of
the decision register also reveals a changed last line or removed final lines in those two journals, in the workspace
and in an archive whose manifest was recomputed."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import pytest
from analyst_helpers import FakeProvider, good_summary
from workspace_helpers import SECOND, decide, workspace

from cio_agent import backup as bk
from cio_agent import receipt
from cio_agent.analyst import generate, load_config, verify_calls
from cio_agent.consent import record_consent, scope_of
from cio_agent.control import control_text, verify_journal
from cio_agent.decisions import JournalError, append_decision, parse_request, verify_chain
from cio_agent.integrity import check_workspace
from cio_agent.ledger import GENESIS
from cio_agent.server import main

MISMATCH = "Lines removed or rewritten after this receipt"
UNANCHORED = "Lines removed or rewritten after decision entry"
JOURNALS = {"controls": "controls.jsonl", "analyst_calls": "analyst_calls.jsonl"}


@pytest.fixture()
def ws(tmp_path):
    """Review B with two Control verdicts and one Analyst call (START, END), then a decision that anchors both."""
    w = workspace(tmp_path)
    control_text("Fine text", w["b"], "test-agent")
    control_text("Another fine text", w["b"], "test-agent")
    cfg = dataclasses.replace(load_config(), provider="fake")
    record_consent(w["ws"], "GRANT", "Awa Ndiaye", scope_of(cfg), cfg)
    out = generate(w["ws"], w["b"], {"kind": "summary"}, FakeProvider(good_summary(w["run_b"])), cfg)
    assert out["status"] == "ACCEPTED", out
    decide(w["b"], w["run_b"], 1)
    w["receipt"] = receipt.of(SECOND, verify_chain(w["b"]))["text"]
    return w


def path_of(w: dict, journal: str) -> Path:
    return (w["b"] if journal == "controls" else w["ws"]) / JOURNALS[journal]


def line(record: dict) -> bytes:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def rewrite_last(path: Path) -> None:
    """A valid change to the last line: a count is altered, the line still passes every check of its journal."""
    lines = path.read_bytes().split(b"\n")
    rec = json.loads(lines[-2])
    key = "textChars" if "textChars" in rec else "outputTokens"
    rec[key] += 1
    lines[-2] = line(rec)
    path.write_bytes(b"\n".join(lines))


def drop_last_two(path: Path) -> None:
    lines = path.read_bytes().split(b"\n")
    path.write_bytes(b"".join(x + b"\n" for x in lines[:-3]))


def reanchor(w: dict) -> None:
    """The careful forger: after altering a journal, rewrite the last decision so that its anchors match again."""
    register = w["b"] / "decisions.jsonl"
    lines = register.read_bytes().split(b"\n")
    rec = json.loads(lines[-2])
    rec["anchors"] = {"controls": verify_journal(w["b"])["head"], "analystCalls": verify_calls(w["ws"])["head"]}
    lines[-2] = line(rec)
    register.write_bytes(b"\n".join(lines))


FORGERIES = [pytest.param(rewrite_last, id="last-line-rewritten"), pytest.param(drop_last_two, id="last-two-removed")]


def test_each_new_decision_records_the_heads_of_both_journals(ws):
    last = verify_chain(ws["b"])["records"][-1]
    assert last["anchors"] == {"controls": verify_journal(ws["b"])["head"], "analystCalls": verify_calls(ws["ws"])["head"]}
    assert last["anchors"]["controls"] != GENESIS and last["anchors"]["analystCalls"] != GENESIS
    assert check_workspace(ws["ws"], dict([receipt.parse(ws["receipt"])]))["ok"]


@pytest.mark.parametrize("journal", JOURNALS)
@pytest.mark.parametrize("forge", FORGERIES)
def test_without_touching_the_register_the_anchor_alone_catches_it(ws, journal, forge):
    forge(path_of(ws, journal))
    assert verify_journal(ws["b"])["ok"] and verify_calls(ws["ws"])["ok"]       # each journal alone still holds
    state = check_workspace(ws["ws"])
    assert not state["ok"] and [(p["file"], p["review"]["id"]) for p in state["problems"]] == [(JOURNALS[journal], SECOND)]
    assert UNANCHORED in state["problems"][0]["error"]


@pytest.mark.parametrize("journal", JOURNALS)
@pytest.mark.parametrize("forge", FORGERIES)
def test_in_the_workspace_a_reanchored_register_is_caught_by_the_receipt(ws, journal, forge, capsys):
    forge(path_of(ws, journal))
    reanchor(ws)
    assert check_workspace(ws["ws"])["ok"]                                   # the gap without a receipt, stated plainly
    state = check_workspace(ws["ws"], dict([receipt.parse(ws["receipt"])]))
    assert not state["ok"] and MISMATCH in state["problems"][0]["error"] and state["problems"][0]["review"]["id"] == SECOND
    assert main(["verify", "--workspace", str(ws["ws"]), "--expect", ws["receipt"]]) == 1
    assert f"Receipt {ws['receipt']}: DOES NOT MATCH" in capsys.readouterr().out


@pytest.mark.parametrize("journal", JOURNALS)
@pytest.mark.parametrize("forge", FORGERIES)
def test_in_an_archive_with_its_manifest_recomputed_the_receipt_refuses_the_restore(ws, tmp_path, journal, forge):
    forge(path_of(ws, journal))
    reanchor(ws)
    forged = bk.backup(ws["ws"], tmp_path / "forged")
    assert bk.restore(forged, tmp_path / "accepted")["reviews"] == 2          # without a receipt: accepted
    with pytest.raises(bk.BackupError, match=MISMATCH):
        bk.restore(forged, tmp_path / "restored", expect=dict([receipt.parse(ws["receipt"])]))
    assert not (tmp_path / "restored").exists()


@pytest.mark.parametrize("journal", JOURNALS)
@pytest.mark.parametrize("forge", FORGERIES)
def test_in_an_archive_without_reanchoring_the_restore_is_refused_even_without_a_receipt(ws, tmp_path, journal, forge):
    forge(path_of(ws, journal))
    forged = bk.backup(ws["ws"], tmp_path / "forged")
    with pytest.raises(bk.BackupError, match=UNANCHORED):
        bk.restore(forged, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()


def test_lines_added_to_both_journals_after_the_decision_are_normal(ws):
    control_text("A later fine text", ws["b"], "test-agent")
    assert check_workspace(ws["ws"], dict([receipt.parse(ws["receipt"])]))["ok"]


def test_a_decision_is_refused_when_a_journal_it_would_anchor_fails(ws):
    before = (ws["b"] / "decisions.jsonl").read_bytes()
    raw = bytearray((ws["b"] / "controls.jsonl").read_bytes())
    raw[raw.index(b"test-agent")] = ord("T")                                  # line 1 no longer matches line 2's prev
    (ws["b"] / "controls.jsonl").write_bytes(bytes(raw))
    items = {r["id"] for r in ws["run_b"]["reviewQueue"]}
    request = parse_request({"item": sorted(items)[0], "decision": "APPROVE", "author": "Awa Ndiaye"}, items)
    with pytest.raises(JournalError, match="The Control journal fails verification"):
        append_decision(ws["b"], request, items)
    assert (ws["b"] / "decisions.jsonl").read_bytes() == before


def test_records_written_before_anchors_existed_stay_valid(ws):
    """Registers from rc2 and earlier have no anchors: they verify as before and are not compared."""
    register = ws["a"] / "decisions.jsonl"
    prev, out = GENESIS, []
    for raw in register.read_bytes().split(b"\n")[:-1]:
        rec = json.loads(raw)
        rec.pop("anchors")
        rec["prev"] = prev
        out.append(line(rec))
        prev = hashlib.sha256(out[-1]).hexdigest()
    register.write_bytes(b"\n".join(out) + b"\n")
    assert verify_chain(ws["a"])["ok"] and check_workspace(ws["ws"])["ok"]
    decide(ws["a"], json.loads((ws["a"] / "run_output.json").read_text(encoding="utf-8")), 1)
    records = verify_chain(ws["a"])["records"]
    assert "anchors" not in records[0] and "anchors" in records[-1] and check_workspace(ws["ws"])["ok"]


@pytest.mark.parametrize("anchors", [{"controls": GENESIS}, {"controls": GENESIS, "analystCalls": "x" * 64}, [], None,
                                     {"controls": GENESIS, "analystCalls": GENESIS, "more": GENESIS}])
def test_a_malformed_anchor_fails_the_register(ws, anchors):
    register = ws["b"] / "decisions.jsonl"
    lines = register.read_bytes().split(b"\n")
    rec = json.loads(lines[-2])
    rec["anchors"] = anchors
    lines[-2] = line(rec)
    register.write_bytes(b"\n".join(lines))
    state = verify_chain(ws["b"])
    assert not state["ok"] and "unexpected anchors" in state["error"]
