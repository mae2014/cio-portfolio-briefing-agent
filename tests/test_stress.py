"""Liquidity stress: deterministic, consistent with the base projection, and opt-in."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from cio_agent.briefing import generate_briefing
from cio_agent.loader import InputError, StressScenario, load_inputs, load_settings
from cio_agent.rules import liquidity_outlook
from cio_agent.stress import liquidity_stress, run_scenario, starting_cash

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "example.yaml"
SAMPLE = ROOT / "data" / "sample"
GOLDEN = ROOT / "tests" / "golden" / "briefing_sample_no_stress.md"


@pytest.fixture
def inputs():
    return load_inputs(CONFIG, SAMPLE)


def config_without_stress(tmp_path: Path) -> Path:
    raw = yaml.safe_load(CONFIG.read_text())
    raw.pop("stress")
    path = tmp_path / "no_stress.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    return path


def test_neutral_scenario_reproduces_the_base_projection(inputs):
    neutral = run_scenario(inputs, StressScenario("neutral", 1.0, 0.0))
    base = liquidity_outlook(inputs)
    assert [(s.period, s.projected_cash, s.status) for s in neutral.path] == \
        [(b.period, b.projected_cash, b.status) for b in base]


def test_sample_scenarios_match_hand_calculation(inputs):
    # start 6.0M cash; flows 0.2M in / 4.0M out, then 1.0M in / 0.5M out; floor 5.0M
    results = {r.scenario.name: r for r in liquidity_stress(inputs)}
    calls = results["Capital calls +50%"]
    assert [s.projected_cash for s in calls.path] == pytest.approx([200_000, 450_000])
    withheld = results["Distributions withheld"]
    assert [s.projected_cash for s in withheld.path] == pytest.approx([2_000_000, 1_500_000])
    combined = results["Combined"]
    assert combined.lowest_cash == pytest.approx(-750_000) and combined.lowest_period == "2026-12-01"
    assert combined.funding_gap == pytest.approx(5_750_000)
    assert all(r.first_breach == "2026-11-17" for r in results.values())


def test_path_is_cumulative_and_consistent(inputs):
    for result in liquidity_stress(inputs):
        cash = starting_cash(inputs)
        for step in result.path:
            assert step.net_flow == pytest.approx(step.inflows - step.outflows)
            cash += step.net_flow
            assert step.projected_cash == pytest.approx(cash)
            assert (step.status == "CONSTRAINT") == (step.projected_cash < inputs.settings.liquidity_floor)
        assert result.funding_gap == pytest.approx(max(0, inputs.settings.liquidity_floor - result.lowest_cash))


def test_harsher_scenarios_never_improve_cash(inputs):
    s = inputs.settings
    mild = run_scenario(inputs, StressScenario("mild", 1.2, 20))
    harsh = run_scenario(inputs, StressScenario("harsh", 1.8, 60))
    assert all(h.projected_cash <= m.projected_cash for h, m in zip(harsh.path, mild.path))
    assert s.liquidity_floor > 0


def test_no_stress_block_leaves_the_briefing_byte_identical(tmp_path):
    inputs = load_inputs(config_without_stress(tmp_path), SAMPLE)
    assert inputs.settings.stress_scenarios == ()
    assert generate_briefing(inputs) == GOLDEN.read_text(encoding="utf-8")


def test_stress_section_appears_only_when_configured(tmp_path, inputs):
    assert "### Liquidity stress" in generate_briefing(inputs)
    assert "below zero" in generate_briefing(inputs)
    plain = replace(inputs, settings=replace(inputs.settings, stress_scenarios=()))
    assert "Liquidity stress" not in generate_briefing(plain)


@pytest.mark.parametrize("scenario, message", [
    ({"name": "x", "outflow_multiplier": -1, "inflow_haircut_pct": 0}, "between 0 and 10"),
    ({"name": "x", "outflow_multiplier": 1, "inflow_haircut_pct": 120}, "between 0 and 100"),
    ({"name": "", "outflow_multiplier": 1, "inflow_haircut_pct": 0}, "must not be empty"),
    ({"name": "x", "inflow_haircut_pct": 0}, "Missing required config field"),
    ({"name": "x", "outflow_multiplier": "lots", "inflow_haircut_pct": 0}, "finite number"),
])
def test_invalid_scenarios_fail_closed(tmp_path, scenario, message):
    raw = yaml.safe_load(CONFIG.read_text())
    raw["stress"] = {"scenarios": [scenario]}
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(raw))
    with pytest.raises(InputError, match=message):
        load_settings(path)


def test_duplicate_scenario_names_fail_closed(tmp_path):
    raw = yaml.safe_load(CONFIG.read_text())
    one = {"name": "same", "outflow_multiplier": 1, "inflow_haircut_pct": 0}
    raw["stress"] = {"scenarios": [one, one]}
    path = tmp_path / "dup.yaml"
    path.write_text(yaml.safe_dump(raw))
    with pytest.raises(InputError, match="unique"):
        load_settings(path)


def test_briefing_never_denies_the_stress_it_computed(inputs):
    report = generate_briefing(inputs)
    section3 = report.split("## 3. Performance and risk")[1].split("## 4.")[0]
    assert "only the deterministic cash-flow stress in section 4 is computed" in section3
    assert "not independently reconciled:** stress tests" not in section3


def test_without_stress_the_briefing_still_lists_stress_tests_as_missing(tmp_path):
    report = generate_briefing(load_inputs(config_without_stress(tmp_path), SAMPLE))
    assert "not independently reconciled:** stress tests," in report
