"""Deterministic liquidity stress: re-run the cumulative cash projection under scaled flows.

Each configured scenario multiplies every expected outflow and cuts every expected inflow by a fixed
percentage, starting from the same cash balance as ``rules.liquidity_outlook``. Nothing is
probabilistic, nothing is inferred, and market liquidity of non-cash assets is not modelled.
With a multiplier of 1 and a haircut of 0 the path is identical to the base projection.

The opening balance (at the data cutoff) is part of the path for the lowest point, the first breach and the
funding gap: a balance already below the floor is a gap before any flow is stressed. The opening is reported cash and
is never stressed. Flows, products and comparisons are exact decimals (``rules.EXACT``, LIQ-001-SPEC §3).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .loader import Inputs, StressScenario
from .rules import EXACT, below_floor, exact, opening_cash, opening_position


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
    return opening_cash(inputs)


def run_scenario(inputs: Inputs, scenario: StressScenario) -> StressResult:
    floor = exact(inputs.settings.liquidity_floor)
    keep = EXACT.subtract(Decimal(1), EXACT.divide(exact(scenario.inflow_haircut_pct), Decimal(100)))
    mult = exact(scenario.outflow_multiplier)
    opening = opening_position(inputs)
    cash = exact(starting_cash(inputs))
    points = [(cash, opening.as_of)]                       # the opening point, then one per forecast date
    path = []
    for row in inputs.liquidity.sort_values("period").itertuples(index=False):
        inflows = EXACT.multiply(exact(row.expected_inflows), keep)
        outflows = EXACT.multiply(exact(row.expected_outflows), mult)
        net = EXACT.subtract(inflows, outflows)
        cash = EXACT.add(cash, net)
        points.append((cash, row.period))
        path.append(StressStep(row.period, float(inflows), float(outflows), float(net), float(cash),
                               "CONSTRAINT" if below_floor(cash, floor) else "OK"))
    low_cash, low_period = min(points, key=lambda p: (p[0], p[1]))   # ties: the earlier point, the opening first
    breach = next((period for value, period in points if below_floor(value, floor)), None)
    gap = EXACT.subtract(floor, low_cash) if below_floor(low_cash, floor) else Decimal(0)
    return StressResult(scenario, path, float(low_cash), low_period, breach, float(gap))


def liquidity_stress(inputs: Inputs) -> list[StressResult]:
    """One result per configured scenario, in configuration order. Empty when none are configured."""
    return [run_scenario(inputs, scenario) for scenario in inputs.settings.stress_scenarios]
