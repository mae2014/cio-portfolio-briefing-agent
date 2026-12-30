"""LIQ-001: the floor applies from the data cutoff, and cash is compared with it exactly (docs/LIQ-001-SPEC.md).

Regression tests for the two defects confirmed by the CIO-001B audit:
- FIN-002 (GAP-01): an opening balance below the floor raised no finding, and stress gave a funding gap of 0;
- FIN-004 (GAP-02): a balance ending exactly on the floor after binary arithmetic was reported below it.

Expected values are written by hand from the specification (cases R1-R13) or computed here with Python's decimal module,
independently of the engine (T01-T17, long trajectories). Nothing in this file uses a tolerance on a status.
"""

from __future__ import annotations

import importlib.util
import random
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from declared_dates import declared

from cio_agent import contract_v3 as v3
from cio_agent.briefing import decision_items, generate_briefing
from cio_agent.loader import StressScenario, load_inputs
from cio_agent.rules import collect_exceptions, liquidity_outlook, opening_position
from cio_agent.server import run_engine
from cio_agent.stress import liquidity_stress, run_scenario

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contract)
NEUTRAL = StressScenario("neutral", 1.0, 0.0)
CUTOFF = "2026-11-13"                                   # local date of the sample cutoff


@pytest.fixture(scope="module")
def sample():
    return load_inputs(ROOT / "config" / "example.yaml", ROOT / "data" / "sample")


def days(n: int, start: date = date(2026, 11, 14)) -> list[str]:
    return [(start + timedelta(days=k)).isoformat() for k in range(n)]


def case(inputs, cash, floor, flows: list[tuple[str, object, object]]):
    """The sample review with its cash, floor and forecast replaced. Amounts are given as decimal text, as in a file."""
    portfolio = inputs.portfolio.copy()
    portfolio.loc[portfolio.asset_class == inputs.settings.cash_asset_class, "market_value"] = float(cash)
    liquidity = pd.DataFrame({"period": [p for p, _, _ in flows], "expected_inflows": [float(i) for _, i, _ in flows],
                              "expected_outflows": [float(o) for _, _, o in flows], "notes": [""] * len(flows)})
    return replace(inputs, portfolio=portfolio, liquidity=liquidity, settings=replace(inputs.settings, liquidity_floor=float(floor)))


def statuses(inputs) -> list[str]:
    return [opening_position(inputs).status] + [r.status for r in liquidity_outlook(inputs)]


# ---------- R1, R2: opening below the floor (FIN-002) ----------

def test_r1_fin002_opening_shortfall_survives_a_later_inflow(sample):
    inputs = case(sample, "5000000", "10000000", [("2026-11-20", "10000000", "0")])
    o = opening_position(inputs)
    assert (o.as_of, o.cash, o.floor, o.status, o.shortfall) == (CUTOFF, 5_000_000, 10_000_000, "CONSTRAINT", 5_000_000)
    [row] = liquidity_outlook(inputs)
    assert (row.projected_cash, row.status) == (15_000_000, "OK")                       # closing cash unchanged
    assert {"type": "liquidity_opening", "as_of": CUTOFF, "cash": 5_000_000} in collect_exceptions(inputs)
    for scenario in (NEUTRAL, StressScenario("calls", 1.5, 0.0), StressScenario("no distributions", 1.0, 100.0)):
        r = run_scenario(inputs, scenario)
        assert (r.lowest_cash, r.lowest_period, r.first_breach, r.funding_gap) == (5_000_000, CUTOFF, CUTOFF, 5_000_000)


def test_r2_a_deeper_later_low_wins_and_the_first_breach_stays_at_the_opening(sample):
    inputs = case(sample, "5000000", "10000000", [("2026-11-20", "0", "3000000")])
    r = run_scenario(inputs, NEUTRAL)
    assert (r.lowest_cash, r.lowest_period, r.first_breach, r.funding_gap) == (2_000_000, "2026-11-20", CUTOFF, 8_000_000)


def test_r1_one_liquidity_decision_for_the_committee_and_the_briefing(sample):
    inputs = case(sample, "5000000", "10000000", [("2026-11-20", "10000000", "0"), ("2026-12-01", "0", "0")])
    liquidity = [d for d in decision_items(inputs) if d["ref"][0] == "liquidity"]
    assert [d["ref"] for d in liquidity] == [("liquidity", "opening")]
    assert liquidity[0]["deadline"] == inputs.settings.committee_date.isoformat()
    text = generate_briefing(inputs)
    assert "| Start, at the data cutoff | — | — | — | 5.00 | Below cash floor | — |" in text
    assert "Liquidity: projected cash of 5.00 m USD on 13 Nov 2026, cash floor 10.0 m USD" in text


def test_an_opening_above_the_floor_changes_nothing(sample):
    o = opening_position(sample)
    assert (o.cash, o.status, o.shortfall) == (6_000_000, "OK", 0.0)
    assert not [e for e in collect_exceptions(sample) if e["type"] == "liquidity_opening"]
    assert all(r.lowest_period != CUTOFF for r in liquidity_stress(sample))


# ---------- R3-R13: threshold semantics (FIN-004 and the mandatory cases) ----------

@pytest.mark.parametrize("name, cash, floor, flows, expected", [
    ("R3 0.3-0.1 vs 0.2", "0.3", "0.2", [("2026-11-20", "0", "0.1")], ["OK", "OK"]),
    ("R4 equality", "4000267.77", "4000267.67", [("2026-11-20", "0", "0.10")], ["OK", "OK"]),
    ("R5 one cent below", "4000267.77", "4000267.67", [("2026-11-20", "0", "0.11")], ["OK", "CONSTRAINT"]),
    ("R6 one cent above", "4000267.77", "4000267.67", [("2026-11-20", "0", "0.09")], ["OK", "OK"]),
    ("R7 sub-cent below", "10000000", "10000000", [("2026-11-20", "0", "0.001")], ["OK", "CONSTRAINT"]),
    ("R9 large, equal", "9999999999999.99", "9999999999000.00", [("2026-11-20", "0", "999.99")], ["OK", "OK"]),
    ("R9 large, one cent below", "9999999999999.99", "9999999999000.00", [("2026-11-20", "0", "1000.00")], ["OK", "CONSTRAINT"]),
    ("R11 negative cash", "1000000", "500000", [("2026-11-20", "0", "1250000")], ["OK", "CONSTRAINT"]),
    ("R12 zero cash, zero floor", "0", "0", [("2026-11-20", "0", "0")], ["OK", "OK"]),
    ("R12 zero cash, floor 1", "0", "1", [("2026-11-20", "1", "0")], ["CONSTRAINT", "OK"]),
    ("R13 row dated on the cutoff", "10000000", "10000000", [(CUTOFF, "0", "0.01")], ["OK", "CONSTRAINT"]),
])
def test_threshold_semantics(sample, name, cash, floor, flows, expected):
    inputs = case(sample, cash, floor, flows)
    assert statuses(inputs) == expected
    r = run_scenario(inputs, NEUTRAL)
    breach = None if "CONSTRAINT" not in expected else (CUTOFF if expected[0] == "CONSTRAINT" else flows[0][0])
    assert r.first_breach == breach


@pytest.mark.parametrize("cash, outflow, floor, shortfall", [
    ("4000267.77", "0.11", "4000267.67", 0.01),
    ("10000000", "0.001", "10000000", 0.001),
    ("9999999999999.99", "1000.00", "9999999999000.00", 0.01),
    ("1000000", "1250000", "500000", 750_000),                    # R11: floor 500,000 + overdraft 250,000
])
def test_shortfall_is_the_exact_distance_to_the_floor(sample, cash, outflow, floor, shortfall):
    r = run_scenario(case(sample, cash, floor, [("2026-11-20", "0", outflow)]), NEUTRAL)
    assert r.funding_gap == shortfall                              # exact value, converted once to a double
    assert r.funding_gap == float(Decimal(floor) - (Decimal(cash) - Decimal(outflow)))


def test_r8_repeated_fractions_land_exactly_on_the_floor(sample):
    dates = days(1001)
    flows = [(d, "0", "0.10") for d in dates[:1000]] + [(dates[1000], "0", "0.01")]
    out = liquidity_outlook(case(sample, "1000100.00", "1000000.00", flows))
    assert (out[999].projected_cash, out[999].status) == (1_000_000.0, "OK")
    assert (out[1000].projected_cash, out[1000].status) == (999_999.99, "CONSTRAINT")
    floating = 1_000_100.00
    for _ in range(1000):
        floating -= 0.10
    assert floating != 1_000_000.0                                 # binary floating point drifts here; the engine does not


def test_r10_long_trajectory_matches_an_independent_decimal_path(sample):
    rng = random.Random(2026)
    amounts = [Decimal(rng.randrange(-5_000_000_00, 5_000_000_00)) / 100 for _ in range(3649)]
    amounts.append(-sum(amounts))                                  # 3,650 days that sum to exactly zero
    flows = [(d, str(a) if a > 0 else "0", str(-a) if a < 0 else "0") for d, a in zip(days(3650), amounts)]
    out = liquidity_outlook(case(sample, "250000000.00", "250000000.00", flows))
    cash = Decimal("250000000.00")
    for row, a in zip(out, amounts):
        cash += a
        assert row.projected_cash == float(cash)
        assert row.status == ("CONSTRAINT" if cash < Decimal("250000000.00") else "OK")
    assert (out[-1].projected_cash, out[-1].status) == (250_000_000.0, "OK")


def test_extreme_magnitudes_stay_exact(sample):
    """1e300 minus 1e-300 is below a floor of 1e300: binary floating point says equal, the exact engine does not."""
    inputs = case(sample, "1e300", "1e300", [("2026-11-20", "0", "1e-300")])
    assert statuses(inputs) == ["OK", "CONSTRAINT"]


# ---------- T01-T17: the 17 audited threshold cases (CIO-001B, fin_extra.py, random.Random(7)) ----------

def audited_cases() -> list[tuple[str, Decimal, list[Decimal], Decimal]]:
    rng = random.Random(7)
    out = []
    for k in range(17):
        floor = Decimal(rng.randrange(1_000_000_00, 50_000_000_00)) / 100
        flows = [Decimal(rng.randrange(1, 2_000_000_00)) / 100 for _ in range(3)]
        out.append((f"T{k + 1:02d}", floor + sum(flows), flows, floor))
    return out


def test_the_audited_draws_are_the_ones_reported():
    cases = audited_cases()
    assert (cases[3][1], cases[3][3]) == (Decimal("6862539.81"), Decimal("4000267.67"))           # T04
    assert (cases[14][1], cases[14][3]) == (Decimal("51010175.61"), Decimal("47465319.03"))       # T15
    assert (cases[16][1], cases[16][3]) == (Decimal("7083369.35"), Decimal("4143953.42"))         # T17


@pytest.mark.parametrize("name, opening, flows, floor", audited_cases(), ids=[c[0] for c in audited_cases()])
def test_audited_threshold_case_ends_ok(sample, name, opening, flows, floor):
    inputs = case(sample, str(opening), str(floor), [(d, "0", str(x)) for d, x in zip(days(3), flows)])
    out = liquidity_outlook(inputs)
    assert [r.status for r in out] == ["OK", "OK", "OK"]
    assert out[-1].projected_cash == float(floor)
    assert run_scenario(inputs, NEUTRAL).first_breach is None
    assert not [e for e in collect_exceptions(inputs) if e["type"].startswith("liquidity")]
    below = case(sample, str(opening - Decimal("0.01")), str(floor), [(d, "0", str(x)) for d, x in zip(days(3), flows)])
    assert [r.status for r in liquidity_outlook(below)][-1] == "CONSTRAINT"                    # one cent less is a breach


# ---------- the whole engine, the export and the contract ----------

FILES = {
    "portfolio.csv": "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n"
                     "Cash,5000000,0,0,2026-12-31\nPublic Equity,60000000,0,0,2026-12-31\n",
    "policy.csv": "asset_class,target_pct,min_pct,max_pct\nCash,20,0,100\nPublic Equity,80,0,100\n",
    "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n2027-01-10,10000000,0,inflow\n",
    "managers.csv": "manager,asset_class,status,watchlist,update,action,owner,due_date\nM1,Public Equity,Active,no,ok,none,Team,2027-01-15\n",
    "compliance.csv": "exception_id,category,description,policy_limit,observed_value,materiality,status,owner,due_date,source_ref\n"
                      "C1,Ops,none,none,none,Low,Closed,Ops,2027-01-15,ref\n",
}
SETTINGS = {"institution": "Opening test (synthetic)", "reporting_period_start": "2026-12-28", "reporting_period_end": "2026-12-31",
            "data_cutoff": "2026-12-31T17:00:00+00:00", "committee_date": "2027-01-04", "currency": "USD", "liquidity_floor": 10_000_000,
            "source_dates": declared("2026-12-31")}


def test_r1_end_to_end_export_and_contract():
    status, body = run_engine(SETTINGS, FILES)
    assert status == 200, body
    run = body["run"]
    assert run["liquidityOpening"] == {"asOf": "2026-12-31", "cash": 5_000_000, "floor": 10_000_000, "status": "CONSTRAINT",
                                       "shortfall": 5_000_000, "assetClass": "Cash"}
    assert [(r["projectedCash"], r["status"]) for r in run["liquidity"]] == [(15_000_000, "OK")]
    exc = next(e for e in run["exceptions"] if e["id"] == "LIQ-OPENING")
    assert exc["category"] == "Liquidity" and "2026-12-31" in exc["title"] and exc["facts"]["shortfall"] == 5_000_000
    assert any(r["linked"] == "LIQ-OPENING" for r in run["reviewQueue"])
    assert all(s["fundingGap"] == 5_000_000 and s["firstBreach"] == "2026-12-31" for s in run["liquidityStress"])
    verdict = v3.validate(run)     # lot 3: the engine writes 3.0.0, read by the 3.0 validator
    assert (verdict["state"], verdict["codes"], verdict["warning_codes"]) == ("DATA_QUALITY_CLEARED", [], [])


def test_r4_end_to_end_exact_floor_is_ok_and_accepted_by_the_contract():
    files = {**FILES, "portfolio.csv": FILES["portfolio.csv"].replace("Cash,5000000", "Cash,6862539.81"),
             "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n"
                              "2027-01-10,0,243505.9,a\n2027-01-11,0,1479206.21,b\n2027-01-12,0,1139560.03,c\n"}
    status, body = run_engine({**SETTINGS, "liquidity_floor": 4000267.67}, files)
    assert status == 200, body
    run = body["run"]
    assert [r["status"] for r in run["liquidity"]] == ["OK", "OK", "OK"]
    assert run["liquidity"][-1]["projectedCash"] == 4000267.67
    assert not [e for e in run["exceptions"] if e["category"] == "Liquidity"]
    verdict = v3.validate(run)     # lot 3: the 3.0 validator
    assert (verdict["state"], verdict["codes"], verdict["warning_codes"]) == ("DATA_QUALITY_CLEARED", [], [])


def test_l2_a_shortfall_lost_in_the_double_is_reported_and_accepted():
    """LIQ-001-SPEC L2 (closed by P7): 9,999,999.99 + 0.0099999999 is 10^-10 below the floor and its double equals the
    floor. The validator replays the exact cash, so it agrees with CONSTRAINT instead of rejecting the file, and the
    breach keeps its finding."""
    files = {**FILES, "portfolio.csv": FILES["portfolio.csv"].replace("Cash,5000000", "Cash,9999999.99"),
             "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n2027-01-10,0.0099999999,0,tiny\n"}
    status, body = run_engine(SETTINGS, files)
    assert status == 200, body
    run = body["run"]
    assert (run["liquidity"][0]["projectedCash"], run["liquidity"][0]["status"]) == (10_000_000.0, "CONSTRAINT")
    verdict = v3.validate(run)     # lot 3: the 3.0 validator
    assert (verdict["state"], verdict["codes"], verdict["warning_codes"]) == ("DATA_QUALITY_CLEARED", [], [])
    assert any(e["category"] == "Liquidity" and e["id"] != "LIQ-OPENING" for e in run["exceptions"])


TAMPER = {
    "status OK": lambda d: d["liquidityOpening"].update(status="OK"),
    "shortfall 0": lambda d: d["liquidityOpening"].update(shortfall=0),
    "cash 12,000,000": lambda d: d["liquidityOpening"].update(cash=12_000_000),
    "funding gap 0": lambda d: [s.update(fundingGap=0) for s in d["liquidityStress"]],
    "opening finding dropped": lambda d: d.update(exceptions=[e for e in d["exceptions"] if e["id"] != "LIQ-OPENING"],
                                                  reviewQueue=[r for r in d["reviewQueue"] if r["linked"] != "LIQ-OPENING"]),
}


@pytest.mark.parametrize("name, rule", [("status OK", "C15"), ("shortfall 0", "C15"), ("cash 12,000,000", "C15"),
                                        ("funding gap 0", "C14"), ("opening finding dropped", "W02")])
def test_the_validator_catches_a_tampered_opening(name, rule):
    """The 2.2 rules, as before lot 3, on the 2.2.0 output of the engine at f7b9615 for these files (frozen, not a
    release: contract/cases/history/opening-breach-2.2.0.json)."""
    import json
    run = json.loads((ROOT / "contract" / "cases" / "history" / "opening-breach-2.2.0.json").read_text(encoding="utf-8"))
    TAMPER[name](run)
    assert rule in [c["id"] for c in contract.validate(run)["invariants"] if c["violations"]]


@pytest.mark.parametrize("name, expected", [
    ("status OK", ("REJECTED", "5", ["C15"], [])),
    ("shortfall 0", ("REJECTED", "5", ["C15"], [])),
    ("cash 12,000,000", ("REJECTED", "5", ["C07", "C14", "C15"], [])),
    ("funding gap 0", ("REJECTED", "5", ["C14"], [])),
    ("opening finding dropped", ("DATA_QUALITY_CLEARED", None, [], ["W02", "W06"])),
])
def test_the_3_0_validator_catches_a_tampered_opening(name, expected):
    """Lot 3: the same changes on the engine's 3.0.0 output, with the whole verdict of the 3.0 validator."""
    run = run_engine(SETTINGS, FILES)[1]["run"]
    TAMPER[name](run)
    r = v3.validate(run)
    assert (r["state"], r["stage"], r["codes"], r["warning_codes"]) == expected


# ---------- contract compatibility (LIQ-001-SPEC §4, compatibility matrix) ----------

EXAMPLE = ROOT / "contract" / "examples" / "valid_with_findings.json"


def example(version: str | None = None, drop_opening: bool = False, **opening):
    import json
    d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    if version:
        d["contractVersion"] = version
    if drop_opening:
        d.pop("liquidityOpening")
    d.get("liquidityOpening", {}).update(opening)
    return d


def verdict(d):
    r = contract.validate(d)
    return (r["state"], sorted(e["path"] for e in r["structure_errors"]),
            sorted(c["id"] for c in r["invariants"] if c["violations"] and c["level"] == "error"),
            sorted(c["id"] for c in r["invariants"] if c["violations"] and c["level"] == "warning"))


@pytest.mark.parametrize("version", ["2.0.0", "2.1.0", "2.1.7"])
def test_older_files_without_the_block_are_accepted_but_never_read_as_checked(version):
    d = example(version, drop_opening=True)
    if version == "2.0.0":
        d.pop("liquidityStress")
    state, structure, errors, warnings = verdict(d)
    assert (state, structure, errors) == ("DATA_QUALITY_CLEARED", [], [])
    assert "W07" in warnings                                   # said explicitly: the opening was not tested


def test_a_current_file_carries_the_block_and_no_w07():
    assert verdict(example()) == ("DATA_QUALITY_CLEARED", [], [], [])


@pytest.mark.parametrize("version", ["2.2.0", "2.3.0", "2.10.1"])
def test_a_22_or_later_file_without_the_block_is_rejected(version):
    state, structure, _, _ = verdict(example(version, drop_opening=True))
    assert (state, structure) == ("REJECTED", ["liquidityOpening"])


@pytest.mark.parametrize("mutate, path", [
    (lambda d: d.update(liquidityOpening=[d["liquidityOpening"]]), "liquidityOpening"),
    (lambda d: d.update(liquidityOpening="OK"), "liquidityOpening"),
    (lambda d: d["liquidityOpening"].update(cash="6000000"), "liquidityOpening.cash"),
    (lambda d: d["liquidityOpening"].update(shortfall=None), "liquidityOpening.shortfall"),
    (lambda d: d["liquidityOpening"].pop("status"), "liquidityOpening.status"),
    (lambda d: d["liquidityOpening"].pop("asOf"), "liquidityOpening.asOf"),
])
def test_a_malformed_block_is_a_structure_error(mutate, path):
    d = example()
    mutate(d)
    state, structure, _, _ = verdict(d)
    assert state == "REJECTED" and path in structure


@pytest.mark.parametrize("opening, rule", [
    ({"asOf": "13/11/2026"}, "C15"),                         # not a date
    ({"asOf": "2026-11-14"}, "C15"),                         # not the data cutoff
    ({"status": "MAYBE"}, "C15"),
    ({"status": "CONSTRAINT"}, "C15"),                       # 6,000,000 is above 5,000,000
    ({"shortfall": -1.0}, "C15"),
    ({"shortfall": 1_000_000.0}, "C15"),                     # OK with a shortfall
    ({"cash": 4_000_000.0, "status": "CONSTRAINT", "shortfall": 1_000_000.0}, "C15"),   # not the forecast start
    ({"floor": 4_000_000.0}, "C15"),                         # not the policy floor
])
def test_a_contradictory_block_is_rejected(opening, rule):
    state, structure, errors, _ = verdict(example(**opening))
    assert state == "REJECTED" and structure == [] and rule in errors
