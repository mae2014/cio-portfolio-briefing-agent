"""LIQ-001R: the validation evidence of both LIQ-001 packages, replayed on the canonical implementation.

- Package A's independent threshold set (T01-T17) and opening set (O01-O05), unchanged in ``liq001_cases.py``;
- Package A's systematic sweep (280 base and 191 stress trajectories landing exactly on the floor), plus the mirror that
  Package A lacked: the same trajectories one cent and a tenth of a cent below the floor must be breaches;
- the exact replay of the contract validators (LIQ-001-SPEC P7): every engine output above is accepted by Python and by
  the browser rules, and a falsification of any size is rejected by both;
- the decimal each side reads from a double is the same in Python (repr) and JavaScript (String).

References are computed here with ``decimal`` only, never by the engine (LIQ-001-SPEC §5).
"""

from __future__ import annotations

import copy
import datetime as dt
import importlib.util
import itertools
import json
import shutil
import subprocess
from decimal import Decimal as D
from decimal import Inexact
from pathlib import Path

import pandas as pd
import pytest
from declared_dates import declared
from liq001_cases import OPENING, TH

from cio_agent.loader import Inputs, Settings, StressScenario
from cio_agent.rules import EXACT, collect_exceptions, exact, liquidity_outlook, opening_position
from cio_agent.server import run_engine
from cio_agent.stress import liquidity_stress

ROOT = Path(__file__).resolve().parents[1]
CUTOFF = dt.datetime(2026, 11, 13, 17, 0, tzinfo=dt.timezone.utc)
OPEN_DATE = "2026-11-13"
FIRST = dt.date(2026, 11, 14)
_spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contract)
RULES_JS = ROOT / "frontend" / "src" / "contract_rules.js"
NODE = shutil.which("node")


def make(cash: str, floor: str, flows, scenarios=()) -> Inputs:
    """Package A's in-memory inputs (harness.py), unchanged."""
    s = Settings("t", dt.date(2026, 11, 9), dt.date(2026, 11, 13), CUTOFF, dt.date(2026, 11, 17), "USD", 1.0, float(floor), 7,
                 "Cash", 100.0, "IC", tuple(StressScenario(n, float(m), float(h)) for n, m, h in scenarios))
    pf = pd.DataFrame({"asset_class": ["Cash", "Other"], "market_value": [float(cash), 1.0e9], "period_return_pct": [0.0, 0.0],
                       "benchmark_return_pct": [0.0, 0.0], "valuation_asof": [OPEN_DATE] * 2})
    pol = pd.DataFrame({"asset_class": ["Cash", "Other"], "target_pct": [0.0, 100.0], "min_pct": [0.0, 0.0], "max_pct": [100.0, 100.0]})
    liq = pd.DataFrame({"period": [(FIRST + dt.timedelta(days=i)).isoformat() for i in range(len(flows))],
                        "expected_inflows": [float(a) for a, _ in flows], "expected_outflows": [float(b) for _, b in flows],
                        "notes": [""] * len(flows)})
    managers = pd.DataFrame(columns=["manager", "asset_class", "status", "watchlist", "update", "action", "owner", "due_date"])
    compliance = pd.DataFrame(columns=["exception_id", "category", "description", "policy_limit", "observed_value", "materiality",
                                       "status", "owner", "due_date", "source_ref"])
    return Inputs(s, pf, pol, liq, managers, compliance, {})


def reference(cash: str, floor: str, flows, mult: str = "1", haircut: str = "0") -> dict:
    """Package A's exact reference: opening point at the cutoff, floor effective there, strict comparison."""
    keep, c, f = 1 - D(haircut) / 100, D(cash), D(floor)
    points = [(OPEN_DATE, c)]
    for i, (a, b) in enumerate(flows):
        c = c + D(a) * keep - D(b) * D(mult)
        points.append(((FIRST + dt.timedelta(days=i)).isoformat(), c))
    low_date, low = min(points, key=lambda p: (p[1], p[0]))
    breaches = [d for d, v in points if v < f]
    return {"points": points, "statuses": ["CONSTRAINT" if v < f else "OK" for _, v in points], "min": low, "min_date": low_date,
            "first_breach": breaches[0] if breaches else None, "gap": max(D(0), f - low), "closing": points[-1][1]}


# ---------- Package A's 22 cases, through the canonical engine ----------

@pytest.mark.parametrize("case", TH + OPENING, ids=[c[0] for c in TH + OPENING])
def test_package_a_case_matches_the_exact_reference(case):
    _, _, cash, floor, flows, sc = case
    ref = reference(cash, floor, flows, *(sc or ("1", "0")))
    inputs = make(cash, floor, flows, [("S", *sc)] if sc else ())
    opening = opening_position(inputs)
    assert (opening.as_of, opening.cash, opening.status) == (OPEN_DATE, float(D(cash)), ref["statuses"][0])
    assert opening.shortfall == float(max(D(0), D(floor) - D(cash)))
    if sc:
        r = liquidity_stress(inputs)[0]
        assert [p.status for p in r.path] == ref["statuses"][1:]
        assert (r.lowest_cash, r.lowest_period) == (float(ref["min"]), ref["min_date"])
        assert (r.first_breach, r.funding_gap) == (ref["first_breach"], float(ref["gap"]))
        assert r.path[-1].projected_cash == float(ref["closing"])
    else:
        rows = liquidity_outlook(inputs)
        assert [p.status for p in rows] == ref["statuses"][1:]
        assert [p.projected_cash for p in rows] == [float(v) for _, v in ref["points"][1:]]
        found = [e.get("as_of") or e.get("period") for e in collect_exceptions(inputs) if e["type"].startswith("liquidity")]
        assert (found[0] if found else None) == ref["first_breach"]


# ---------- Package A's sweep, and its missing mirror ----------

def _base_grid():
    floors = ["10000000.00", "2500000.00", "0.30", "123456789.10"]
    steps = ["0.01", "0.03", "0.07", "0.10", "0.15", "0.20", "0.30", "0.70", "1.10", "33.33"]
    return [(f, v, k) for f, v, k in itertools.product(floors, steps, [1, 2, 3, 5, 7, 10, 25])]


def _stress_grid():
    out = [("calls", f, o, m) for f, o, m in itertools.product(["9900000.00", "5000000.00", "884.99", "1000000.00"],
                                                                 ["1000000.00", "100.01", "333333.33", "250000.10"],
                                                                 ["1.1", "1.15", "1.2", "1.25", "1.3", "1.5", "1.7", "2.1"])]
    return out + [("haircut", f, i, h) for f, i, h in itertools.product(["9100000.00", "1000.00", "750000.00"],
                                                                          ["3000000.00", "100.10", "333333.30"],
                                                                          ["10", "15", "30", "33", "45", "70", "90"])]


def test_the_sweep_has_the_sizes_package_a_reported():
    assert (len(_base_grid()), len(_stress_grid())) == (280, 191)


@pytest.mark.parametrize("below", ["0", "0.01", "0.001"], ids=["on the floor", "one cent below", "a tenth of a cent below"])
def test_base_sweep_lands_where_the_decimal_says(below):
    expected = "OK" if below == "0" else "CONSTRAINT"
    wrong = []
    for f, v, k in _base_grid():
        opening = D(f) + D(v) * k - D(below)
        last = liquidity_outlook(make(str(opening), f, [("0", v)] * k))[-1]
        if last.status != expected or last.projected_cash != float(D(f) - D(below)):
            wrong.append((f, v, k, last.status, last.projected_cash))
    assert wrong == []


@pytest.mark.parametrize("below", ["0", "0.01", "0.001"], ids=["on the floor", "one cent below", "a tenth of a cent below"])
def test_stress_sweep_lands_where_the_decimal_says(below):
    expected = "OK" if below == "0" else "CONSTRAINT"
    wrong = []
    for kind, f, amount, factor in _stress_grid():
        if kind == "calls":
            opening = D(f) + D(amount) * D(factor) - D(below)
            r = liquidity_stress(make(str(opening), f, [("0", amount)], [("S", factor, "0")]))[0]
        else:
            opening = D(f) - D(amount) * (1 - D(factor) / 100) - D(below)
            r = liquidity_stress(make(str(opening), f, [(amount, "0")], [("S", "1", factor)]))[0]
        last = r.path[-1]
        if last.status != expected or last.projected_cash != float(D(f) - D(below)):
            wrong.append((kind, f, amount, factor, last.status, last.projected_cash))
    assert wrong == []


# ---------- precision of the arithmetic itself (LIQ-001-SPEC P5) ----------

def test_the_context_refuses_to_round_and_never_needs_to_for_doubles():
    with pytest.raises(Inexact):
        EXACT.divide(D(1), D(3))
    smallest, largest = exact(5e-324), exact(1.7976931348623157e308)
    total = EXACT.add(EXACT.multiply(largest, exact(10.0)), EXACT.multiply(smallest, smallest))  # widest span two doubles reach
    assert EXACT.subtract(total, EXACT.multiply(largest, exact(10.0))) == EXACT.multiply(smallest, smallest)
    assert len(total.as_tuple().digits) < EXACT.prec


# ---------- the validators replay exactly: engine outputs accepted, falsifications of any size rejected ----------

FILES = {
    "portfolio.csv": "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n"
                     "Cash,{cash},0,0,2026-12-31\nPublic Equity,60000000,0,0,2026-12-31\n",
    "policy.csv": "asset_class,target_pct,min_pct,max_pct\nCash,20,0,100\nPublic Equity,80,0,100\n",
    "managers.csv": "manager,asset_class,status,watchlist,update,action,owner,due_date\nM1,Public Equity,Active,no,ok,none,Team,2027-01-15\n",
    "compliance.csv": "exception_id,category,description,policy_limit,observed_value,materiality,status,owner,due_date,source_ref\n"
                      "C1,Ops,none,none,none,Low,Closed,Ops,2027-01-15,ref\n",
}
SETTINGS = {"institution": "LIQ-001R (synthetic)", "reporting_period_start": "2026-12-28", "reporting_period_end": "2026-12-31",
            "data_cutoff": "2026-12-31T17:00:00+00:00", "committee_date": "2027-01-04", "currency": "USD",
            "source_dates": declared("2026-12-31")}


def engine_run(cash: str, floor: str, flows) -> dict:
    rows = "".join(f"2027-01-{10 + i:02d},{a},{b},r{i}\n" for i, (a, b) in enumerate(flows))
    files = {**FILES, "portfolio.csv": FILES["portfolio.csv"].format(cash=cash),
             "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n" + rows}
    status, body = run_engine({**SETTINGS, "liquidity_floor": float(floor)}, files)
    assert status == 200, body
    return body["run"]


def errors(d: dict) -> list[str]:
    v = contract.validate(d)
    return sorted({e["path"] for e in v["structure_errors"]} | {c["id"] for c in v["invariants"] if c["level"] == "error" and c["violations"]})


RUN_CASES = [c for c in TH + OPENING if c[5] is None and D(c[3]) > 0 and len(c[4]) <= 22] + [
    ("SUB", "opening a tenth of a cent short", "9999999.999", "10000000", [("10000000", "0")], None),
    ("ULP", "shortfall below the double's resolution", "9999999.99", "10000000", [("0.0099999999", "0")], None),
]


@pytest.fixture(scope="module")
def runs():
    return {c[0]: engine_run(c[2], c[3], c[4]) for c in RUN_CASES}


def falsify(d: dict) -> dict | None:
    """Hide every breach of the run by the smallest change that flips it: raise the cash (opening and every point) to the
    floor where it is below, mark everything OK, drop the liquidity findings. None when the run has no breach."""
    d = copy.deepcopy(d)
    floor = d["validationPolicy"]["liquidityFloor"]
    o = d["liquidityOpening"]
    hidden = o["status"] == "CONSTRAINT" or any(r["status"] == "CONSTRAINT" for r in d["liquidity"])
    if not hidden:
        return None
    o.update(cash=max(o["cash"], floor), status="OK", shortfall=0.0)
    for rows in [d["liquidity"]] + [s["path"] for s in d["liquidityStress"]]:
        for r in rows:
            r.update(projectedCash=max(r["projectedCash"], floor), status="OK")
    for s in d["liquidityStress"]:
        pts = [(o["cash"], o["asOf"])] + [(p["projectedCash"], p["period"]) for p in s["path"]]
        s["lowestCash"], s["lowestPeriod"] = min(pts)
        s.update(startingCash=o["cash"], firstBreach=None, fundingGap=0.0)
    gone = {e["id"] for e in d["exceptions"] if e["category"] == "Liquidity"}
    d["exceptions"] = [e for e in d["exceptions"] if e["id"] not in gone]
    d["reviewQueue"] = [r for r in d["reviewQueue"] if r["linked"] not in gone]
    for r in d["runs"]:
        if r["id"] == d["reporting"]["runId"]:
            r["findings"] = len(d["exceptions"])
    return d


# Lot 3: the engine writes 3.0.0. Its outputs are read by the 3.0 validators, with the exact list of codes each forgery
# gets (stage 5 in every case); the 2.2 assertions below keep running on the 2.2.0 outputs of the engine at f7b9615,
# frozen in contract/cases/history/liq001-runs-2.2.0.json (not a release).
C07_C14_C15 = (["C07", "C14", "C15"], ["C07", "C15"])
FORGED_V3 = {"T02": (["C15"], ["C15"]), **{cid: C07_C14_C15 for cid in ("T07", "T11", "T15", "O01", "O04", "O05", "SUB", "ULP")}}
FROZEN_22 = json.loads((ROOT / "contract" / "cases" / "history" / "liq001-runs-2.2.0.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("cid", [c[0] for c in RUN_CASES])
def test_every_engine_output_is_accepted_and_every_hidden_breach_rejected(runs, cid):
    from cio_agent import contract_v3 as v3
    run = runs[cid]
    r = v3.validate(run)
    assert (r["file_version"], r["state"], r["codes"], r["warning_codes"]) == ("3.0.0", "DATA_QUALITY_CLEARED", [], []), cid
    forged = falsify(run)
    assert (forged is not None) == (cid in FORGED_V3), cid
    if forged is not None:
        no_stress = copy.deepcopy(forged)
        no_stress.pop("liquidityStress")
        got = [(v3.validate(d)["state"], v3.validate(d)["stage"], v3.validate(d)["codes"]) for d in (forged, no_stress)]
        assert got == [("REJECTED", "5", FORGED_V3[cid][0]), ("REJECTED", "5", FORGED_V3[cid][1])], cid


@pytest.mark.parametrize("cid", [c[0] for c in RUN_CASES])
def test_every_2_2_0_output_is_accepted_and_every_hidden_breach_rejected(cid):
    """The 2.2 assertions of before lot 3, unchanged, on the frozen 2.2.0 output of the same case."""
    run = FROZEN_22[cid]
    assert run["contractVersion"] == "2.2.0"
    assert errors(run) == [], cid
    forged = falsify(run)
    if forged is not None:
        assert {"C07", "C15"} & set(errors(forged)), cid
        no_stress = copy.deepcopy(forged)
        no_stress.pop("liquidityStress")
        assert {"C07", "C15"} & set(errors(no_stress)), cid


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_the_browser_rules_give_the_same_verdicts(runs, tmp_path):
    """2.2 rules: the frozen 2.2.0 outputs and their forgeries, Python and the browser alike (as before lot 3). 3.0 rules:
    the engine's 3.0.0 outputs and their forgeries, the whole report in both (added in lot 3)."""
    import sys
    sys.path.insert(0, str(ROOT / "contract" / "tests"))
    from test_rules_js_parity import NODE_RUNNER, python_verdict
    from v3_support import javascript_views, view

    from cio_agent import contract_v3 as v3

    def with_forgeries(source):
        cases = {}
        for cid, run in source.items():
            cases[cid] = run
            forged = falsify(run)
            if forged is not None:
                cases[cid + " forged"] = forged
                cases[cid + " forged, no stress"] = {k: v for k, v in forged.items() if k != "liquidityStress"}
        return cases

    cases = with_forgeries(FROZEN_22)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(cases), encoding="utf-8")
    js = json.loads(subprocess.run([NODE, "-e", NODE_RUNNER, str(RULES_JS), str(path)], capture_output=True, text=True,
                                   check=True).stdout)
    for name, d in cases.items():
        py = python_verdict(d)
        assert (js[name]["state"], sorted(js[name]["errors"])) == (py["state"], py["errors"]), name
    fresh = with_forgeries(runs)
    texts = [json.dumps(d).encode("utf-8") for d in fresh.values()]
    assert javascript_views(texts, tmp_path) == [view(v3.validate_bytes(t)) for t in texts]


DOUBLES = [0.1, 0.2, 0.1 + 0.2, 1.005, 2.675, 10.075, -1.005, -2.675, 0.125, 9999999999999.995, 1234567.895, 123456789012.34,
           9999999.999999998, 1e21, 1.5e-7, 5e-324, 1.7976931348623157e308, 884.99, 1100884.99, 4000267.67, 0.0, 100.01 * 1.15]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_python_and_javascript_read_the_same_decimal_from_each_double(tmp_path):
    script = ("const r = require(process.argv[1]); const xs = JSON.parse(process.argv[2]);"
              "process.stdout.write(JSON.stringify(xs.map(x => { const d = r.X(x); return [d.m.toString(), d.e, r.xNum(d) === x]; })))")
    got = json.loads(subprocess.run([NODE, "-e", script, str(RULES_JS), json.dumps(DOUBLES)], capture_output=True, text=True,
                                    check=True).stdout)
    for x, (mantissa, exponent, round_trip) in zip(DOUBLES, got):
        assert D(int(mantissa)).scaleb(exponent) == exact(x), x
        assert round_trip, x
