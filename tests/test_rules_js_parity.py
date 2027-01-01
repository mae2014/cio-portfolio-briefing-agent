"""The browser's contract rules (frontend/src/contract_rules.js) and the Python validator agree, case by case.

Runs the JavaScript module under Node (no browser needed) on the reference examples and on targeted
mutations, each aimed at one rule, and compares state, error IDs, warning IDs and failing inputs.
Skipped when ``node`` is not on PATH.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RULES_JS = ROOT / "frontend" / "src" / "contract_rules.js"
EXAMPLES = ROOT / "contract" / "examples"
_spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contract)

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

BASE = json.loads((EXAMPLES / "valid_with_findings.json").read_text(encoding="utf-8"))


def mutate(fn):
    d = copy.deepcopy(BASE)
    fn(d)
    return d


def _pe(d):
    return next(p for p in d["policy"] if p["asset"] == "Private Equity")


def _opening_breach(fn=lambda d: None):
    """A real engine run whose cash is already below the floor at the data cutoff (LIQ-001, FIN-002). Since lot 3 the
    engine writes 3.0.0, so these 2.2 cases read the 2.2.0 output of the engine at f7b9615, frozen (not a release):
    contract/cases/history/opening-breach-2.2.0.json."""
    d = json.loads((ROOT / "contract" / "cases" / "history" / "opening-breach-2.2.0.json").read_text(encoding="utf-8"))
    fn(d)
    return d


def _drop_opening_exception(d):
    d["exceptions"] = [e for e in d["exceptions"] if e["id"] != "LIQ-OPENING"]
    d["reviewQueue"] = [r for r in d["reviewQueue"] if r["linked"] != "LIQ-OPENING"]
    d["runs"][0]["findings"] = len(d["exceptions"])


CASES = {
    **{name: json.loads((EXAMPLES / name).read_text(encoding="utf-8")) for name in
       ("valid_with_findings.json", "zero_exceptions.json", "stale_inputs.json", "corrupted.json")},
    "C01 duplicate exception": mutate(lambda d: d["exceptions"].append(copy.deepcopy(d["exceptions"][0]))),
    "C02 broken link": mutate(lambda d: d["reviewQueue"][0].update(linked="NOPE")),
    "C03 foreign run": mutate(lambda d: d["exceptions"][0]["facts"].update(run="OTHER")),
    "C04 approved run": mutate(lambda d: d["runs"][0].update(approval="APPROVED")),
    "C05 band order": mutate(lambda d: _pe(d).update(min=30)),
    "C06 current sum": mutate(lambda d: (_pe(d).update(current=_pe(d)["current"] + 1, drift=_pe(d)["drift"] + 1))),
    "C07 status vs floor": mutate(lambda d: d["liquidity"][0].update(status="OK")),
    "C08 timestamp": mutate(lambda d: d["inputs"][0].update(asOf="13/11/2026 14:00")),
    "C09 unknown severity": mutate(lambda d: d["exceptions"][3].update(severity="SEVERE")),
    "C10 concentration": mutate(lambda d: d["concentration"][0].update(status="breach")),
    "C11 target sum": mutate(lambda d: (_pe(d).update(target=21, drift=_pe(d)["drift"] - 1))),
    "C12 status": mutate(lambda d: _pe(d).update(status="OK")),
    "C13 hash": mutate(lambda d: d["manifest"].update(fullHash="abc")),
    "C14 stress gap": mutate(lambda d: d["liquidityStress"][2].update(fundingGap=0)),
    "C14 stress path": mutate(lambda d: d["liquidityStress"][0]["path"][0].update(outflows=1)),
    "W01 missing allocation finding": mutate(lambda d: d["exceptions"][0].update(title="renamed")),
    "W03 declared age": mutate(lambda d: d["inputs"][1].update(freshness="30h")),
    "W06 findings count": mutate(lambda d: d["runs"][0].update(findings=9)),
    "hash not verified": mutate(lambda d: d["inputs"][2].update(sha256Verified=False)),
    "structure: missing block": mutate(lambda d: d.pop("liquidity")),
    "structure: wrong type": mutate(lambda d: _pe(d).update(current="25")),
    "structure: old major": mutate(lambda d: d.update(contractVersion="1.0.0")),
    "2.0 file without stress": mutate(lambda d: (d.pop("liquidityStress"), d.update(contractVersion="2.0.0"))),
    "W07 2.1 file without opening": mutate(lambda d: (d.pop("liquidityOpening"), d.update(contractVersion="2.1.0"))),
    "structure: 2.2 file without opening": mutate(lambda d: d.pop("liquidityOpening")),
    "structure: opening of the wrong type": mutate(lambda d: d["liquidityOpening"].update(cash="6000000")),
    "C15 opening not on the cutoff date": mutate(lambda d: d["liquidityOpening"].update(asOf="2026-11-14")),
    "C15 negative shortfall": mutate(lambda d: d["liquidityOpening"].update(shortfall=-1.0)),
    "cash exactly on the floor (cents)": mutate(lambda d: d["liquidity"][1].update(floor=d["liquidity"][1]["projectedCash"] - 1e-9, status="OK")),
    "C15 opening status": mutate(lambda d: d["liquidityOpening"].update(status="CONSTRAINT")),
    "C15 opening cash": mutate(lambda d: d["liquidityOpening"].update(cash=1)),
    "opening below the floor": _opening_breach(),
    "C14 opening gap ignored": _opening_breach(lambda d: d["liquidityStress"][0].update(fundingGap=0)),
    "W02 opening without exception": _opening_breach(_drop_opening_exception),
}

NODE_RUNNER = r"""
const rules = require(process.argv[1]);
const fs = require('fs');
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = {};
for (const [name, d] of Object.entries(cases)) out[name] = rules.evaluate(d);
process.stdout.write(JSON.stringify(out));
"""


def python_verdict(d):
    r = contract.validate(d)
    return {"state": r["state"],
            "errors": sorted(c["id"] for c in r["invariants"] if c["level"] == "error" and c["violations"]),
            "warnings": sorted(c["id"] for c in r["invariants"] if c["level"] == "warning" and c["violations"]),
            "failing_inputs": sorted(r["failing_inputs"]) if r["contract_accepted"] or r["invariants"] else [],
            "structure": sorted(e["path"] for e in r["structure_errors"])}


@pytest.fixture(scope="module")
def js_verdicts(tmp_path_factory):
    path = tmp_path_factory.mktemp("cases") / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    run = subprocess.run([NODE, "-e", NODE_RUNNER, str(RULES_JS), str(path)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@pytest.mark.parametrize("name", list(CASES))
def test_same_verdict_in_python_and_javascript(js_verdicts, name):
    py = python_verdict(CASES[name])
    js = js_verdicts[name]
    assert js["state"] == py["state"]
    assert sorted(js["errors"]) == py["errors"]
    assert sorted(js["warnings"]) == py["warnings"]
    assert sorted(js["structure_errors"]) == py["structure"]
    if py["state"] != "REJECTED" or py["errors"]:
        assert sorted(js["failing_inputs"]) == py["failing_inputs"]


def test_each_targeted_case_trips_its_rule():
    for name, d in CASES.items():
        rule = name.split()[0]
        if rule[:1] in "CW" and rule[1:].isdigit():
            r = python_verdict(d)
            assert rule in r["errors"] + r["warnings"], (name, r)
