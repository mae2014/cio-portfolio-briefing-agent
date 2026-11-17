"""Deterministic liquidity stress: re-run the cumulative cash projection under scaled flows.

Each configured scenario multiplies every expected outflow and cuts every expected inflow by a fixed
percentage, starting from the same cash balance as ``rules.liquidity_outlook``. Nothing is
probabilistic, nothing is inferred, and market liquidity of non-cash assets is not modelled.
With a multiplier of 1 and a haircut of 0 the path is identical to the base projection.
"""

from __future__ import annotations

from dataclasses import dataclass

from .loader import Inputs, StressScenario


@dataclass(frozen=True)
class StressStep:
    period: str
    inflows: float
    outflows: float
    net_flow: float
    projected_cash: float
    status: str


@dataclass(frozen=True)
class StressResult:
    scenario: StressScenario
    path: list[StressStep]
    lowest_cash: float
    lowest_period: str
    first_breach: str | None
    funding_gap: float  # amount needed to keep the lowest point at the floor; 0 when it never breaches


def starting_cash(inputs: Inputs) -> float:
    cash_row = inputs.portfolio.loc[inputs.portfolio.asset_class == inputs.settings.cash_asset_class]
    return float(cash_row.iloc[0].market_value)


def run_scenario(inputs: Inputs, scenario: StressScenario) -> StressResult:
    floor = inputs.settings.liquidity_floor
    keep = 1 - scenario.inflow_haircut_pct / 100
    cash = starting_cash(inputs)
    path = []
    for row in inputs.liquidity.sort_values("period").itertuples(index=False):
        inflows = float(row.expected_inflows) * keep
        outflows = float(row.expected_outflows) * scenario.outflow_multiplier
        net = inflows - outflows
        cash += net
        path.append(StressStep(row.period, inflows, outflows, net, cash, "CONSTRAINT" if cash < floor else "OK"))
    lowest = min(path, key=lambda step: (step.projected_cash, step.period))
    breach = next((step.period for step in path if step.status == "CONSTRAINT"), None)
    return StressResult(scenario, path, lowest.projected_cash, lowest.period, breach, max(0.0, floor - lowest.projected_cash))


def liquidity_stress(inputs: Inputs) -> list[StressResult]:
    """One result per configured scenario, in configuration order. Empty when none are configured."""
    return [run_scenario(inputs, scenario) for scenario in inputs.settings.stress_scenarios]
