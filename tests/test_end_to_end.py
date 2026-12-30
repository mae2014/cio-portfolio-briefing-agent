"""End to end: CSV inputs -> real engine run -> run_output.json -> contract validator.

Every figure in the export is checked against what the engine itself computed for the same inputs,
and against the briefing and audit evidence written by the same run.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from cio_agent import contract_v3 as v3
from cio_agent.briefing import decision_items
from cio_agent.cli import main
from cio_agent.loader import load_inputs
from cio_agent.rules import allocations, collect_exceptions, liquidity_outlook

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "example.yaml"
SAMPLE = ROOT / "data" / "sample"

_spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contract)


def run(tmp_path: Path, data_dir: Path = SAMPLE) -> tuple[int, Path]:
    out = tmp_path / "out"
    code = main(["--config", str(CONFIG), "--data-dir", str(data_dir), "--output", str(out / "briefing.md"),
                 "--run-output", str(out / "run_output.json")])
    return code, out


@pytest.fixture
def completed(tmp_path):
    code, out = run(tmp_path)
    assert code == 0
    export = json.loads((out / "run_output.json").read_text(encoding="utf-8"))
    audit = json.loads(next((out / "audit").glob("*.json")).read_text(encoding="utf-8"))
    return out, export, audit


def test_export_passes_the_contract_and_is_cleared(completed):
    out, export, _ = completed
    # Lot 3: the engine writes 3.0.0, read by the 3.0 validator (the 2.2 validator keeps 2.x files: history tests)
    report = v3.validate(export)
    assert report["state"] == "DATA_QUALITY_CLEARED", report
    assert (report["file_version"], report["codes"], report["warning_codes"]) == ("3.0.0", [], [])
    assert v3.main([str(out / "run_output.json"), "--report", str(out / "validation_report.json")]) == 0
    assert json.loads((out / "validation_report.json").read_text())["state"] == "DATA_QUALITY_CLEARED"


def test_export_is_bound_to_this_run_briefing_and_audit(completed):
    out, export, audit = completed
    briefing = (out / "briefing.md").read_bytes()
    assert export["reporting"]["runId"] == audit["run_id"]
    assert export["artifacts"]["briefingSha256"] == audit["briefing_sha256"] == hashlib.sha256(briefing).hexdigest()
    assert {i["file"]: i["sha256"] for i in export["inputs"]} == {k: v for k, v in audit["source_sha256"].items()
                                                                 if k not in ("data_manifest.json", "config")}
    assert export["manifest"]["fullHash"] == audit["source_sha256"]["data_manifest.json"]
    assert export["runs"][0]["id"] == audit["run_id"] and export["runs"][0]["findings"] == audit["exception_count"]


def test_exported_figures_equal_engine_results(completed):
    _, export, audit = completed
    inputs = load_inputs(CONFIG, SAMPLE)
    engine_alloc = {a.asset_class: a for a in allocations(inputs)}
    assert {p["asset"] for p in export["policy"]} == set(engine_alloc)
    for p in export["policy"]:
        a = engine_alloc[p["asset"]]
        assert p["current"] == pytest.approx(a.weight_pct) and p["drift"] == pytest.approx(a.drift_pp)
        assert (p["target"], p["min"], p["max"], p["status"]) == (a.target_pct, a.min_pct, a.max_pct, a.status)
    engine_liq = liquidity_outlook(inputs)
    assert [(r["period"], r["projectedCash"], r["status"]) for r in export["liquidity"]] == \
        [(r.period, r.projected_cash, r.status) for r in engine_liq]
    # the sample's known facts, as documented in README and asserted in tests/test_rules.py
    pe = next(p for p in export["policy"] if p["asset"] == "Private Equity")
    assert pe["current"] == pytest.approx(25) and pe["status"] == "BREACH"
    assert export["liquidity"][0]["projectedCash"] == pytest.approx(2_200_000)


def test_every_engine_exception_is_exported_once_in_order(completed):
    _, export, audit = completed
    inputs = load_inputs(CONFIG, SAMPLE)
    assert collect_exceptions(inputs) == audit["exceptions"]
    assert len(export["exceptions"]) == audit["exception_count"] == 6
    kinds = {"allocation_or_concentration": ("Allocation", "Concentration"), "liquidity": ("Liquidity",),
             "compliance": ("Compliance",), "manager_watch": ("Manager Oversight",)}
    for engine_item, exported in zip(audit["exceptions"], export["exceptions"]):
        assert exported["category"] in kinds[engine_item["type"]]
        assert exported["facts"]["run"] == audit["run_id"]
    compliance = {e["id"]: e["materiality"] for e in export["exceptions"] if e["category"] == "Compliance"}
    assert compliance == {"CMP-002": "HIGH", "CMP-001": "MEDIUM"}
    # nothing the engine does not rate receives a severity
    assert all(e["severity"] is None for e in export["exceptions"] if e["category"] != "Compliance")


def test_review_queue_is_the_briefing_decision_table(completed):
    out, export, _ = completed
    items = decision_items(load_inputs(CONFIG, SAMPLE))
    assert [(r["item"], r["owner"], r["authority"], r["due"]) for r in export["reviewQueue"]] == \
        [(d["decision"], d["owner"], d["authority"], d["deadline"]) for d in items]
    briefing = (out / "briefing.md").read_text(encoding="utf-8")
    shown = {"Review policy breach: Private Equity": "Policy breach: Private Equity", "Liquidity shortfall review": "Cash shortfall to review",
             "Manager watch: Credit Fund Alpha": "Manager on watch list", "Compliance escalation: CMP-002": "Compliance item, high materiality"}
    for r in export["reviewQueue"]:
        assert shown[r["item"]] in briefing


def test_blocked_run_writes_no_export_and_removes_a_previous_one(tmp_path):
    code, out = run(tmp_path)
    assert code == 0 and (out / "run_output.json").exists()
    tampered = tmp_path / "tampered"
    shutil.copytree(SAMPLE, tampered)
    (tampered / "portfolio.csv").write_text((tampered / "portfolio.csv").read_text() + "\n", encoding="utf-8")
    code, out = run(tmp_path, tampered)
    assert code == 2
    assert not (out / "run_output.json").exists()
    statuses = sorted(json.loads(p.read_text())["status"] for p in (out / "audit").glob("*.json"))
    assert statuses == ["BLOCKED_DATA_QUALITY", "DRAFT_CREATED"]


def test_run_history_includes_blocked_runs(tmp_path):
    tampered = tmp_path / "tampered"
    shutil.copytree(SAMPLE, tampered)
    (tampered / "portfolio.csv").write_text((tampered / "portfolio.csv").read_text() + "\n", encoding="utf-8")
    assert run(tmp_path, tampered)[0] == 2
    code, out = run(tmp_path)
    assert code == 0
    export = json.loads((out / "run_output.json").read_text())
    assert [r["status"] for r in export["runs"]] == ["DRAFT_CREATED", "BLOCKED_DATA_QUALITY"]
    assert "SHA-256 mismatch" in export["runs"][1]["errorDetail"]
    assert v3.validate(export)["state"] == "DATA_QUALITY_CLEARED"     # lot 3: the 3.0 validator, as above
