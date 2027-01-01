"""Deterministic monitoring rules: no LLM calls, trading, or market-data access."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, Inexact, InvalidOperation, Overflow
from fractions import Fraction

from .loader import Inputs


@dataclass(frozen=True)
class Allocation:
    asset_class: str
    target_pct: float
    min_pct: float
    max_pct: float
    weight_pct: float
    drift_pp: float
    status: str
    concentration_limit_pct: float
    concentration_status: str


# Liquidity amounts are added and compared in exact decimal arithmetic (LIQ-001-SPEC §3). Each input is the decimal
# written in the file: for up to 15 significant digits the loader's double is the nearest one, and its shortest repr is
# that decimal. Nothing is rounded: an operation that would need rounding raises decimal.Inexact instead.
EXACT = Context(prec=2000, traps=[Inexact, InvalidOperation, Overflow])


def exact(amount: float) -> Decimal:
    """The decimal an input amount was written as (shortest round-trip form of its double)."""
    return Decimal(repr(float(amount)))


def below_floor(cash: Decimal, floor: Decimal) -> bool:
    """A reserve breach: cash strictly below the floor, exactly. Equality is not a breach; no tolerance."""
    return cash < floor


@dataclass(frozen=True)
class Opening:
    """The cash position at the data cutoff, before any forecast flow: the first point the floor applies to."""
    as_of: str
    cash: float
    floor: float
    status: str
    shortfall: float  # floor - cash when below it, else 0


@dataclass(frozen=True)
class Liquidity:
    period: str
    inflows: float
    outflows: float
    net_flow: float
    projected_cash: float
    status: str


MARGIN = Fraction(1, 10**9)   # the engine's comparison margin, 1e-9 percentage point (contract 3.0, section 2.8)


def exact_weights(inputs: Inputs) -> dict[str, Fraction]:
    """The exact weight of each class, 100 x its market value / the exact total, as a fraction (O-4). Each market value is
    the decimal it was written as (the loader refuses any other), so nothing here is rounded."""
    values = {row.asset_class: Fraction(exact(row.market_value)) for row in inputs.portfolio.itertuples(index=False)}
    total = sum(values.values(), Fraction(0))
    return {name: 100 * value / total for name, value in values.items()}


def band_status(weight: Fraction, low: float, high: float, buffer: float) -> str:
    """The allocation status on the exact weight (O-4): the limits and the buffer are the decimals of their shortest texts,
    the margin is 1e-9 point exactly. Thresholds, buffer and margin are those of contract 2.2; only the weight is exact."""
    lo, hi, buf = (Fraction(exact(v)) for v in (low, high, buffer))
    if weight < lo - MARGIN or weight > hi + MARGIN:
        return "BREACH"
    if weight <= lo + buf + MARGIN or weight >= hi - buf - MARGIN:
        return "WATCH"
    return "OK"


def cap_status(weight: Fraction, cap: float) -> str:
    """The concentration status on the exact weight (O-4): BREACH above the cap by more than 1e-9 point; no watch line."""
    return "BREACH" if weight > Fraction(exact(cap)) + MARGIN else "OK"


def allocations(inputs: Inputs) -> list[Allocation]:
    policy = inputs.policy.set_index("asset_class")
    weights = exact_weights(inputs)
    buffer, cap = inputs.settings.allocation_watch_buffer_pp, inputs.settings.max_asset_class_concentration_pct
    result = []
    for row in inputs.portfolio.itertuples(index=False):
        bounds = policy.loc[row.asset_class]
        exact_weight = weights[row.asset_class]
        weight = float(exact_weight)   # one correctly rounded conversion, for display and the 2.2 fields only
        low, high = float(bounds.min_pct), float(bounds.max_pct)
        status = band_status(exact_weight, low, high, buffer)
        result.append(Allocation(row.asset_class, float(bounds.target_pct), low, high, weight, weight - float(bounds.target_pct),
                                 status, cap, cap_status(exact_weight, cap)))
    return sorted(result, key=lambda item: ({"BREACH": 0, "WATCH": 1, "OK": 2}[item.status], 0 if item.concentration_status == "BREACH" else 1, -abs(item.drift_pp)))


def opening_cash(inputs: Inputs) -> float:
    cash_row = inputs.portfolio.loc[inputs.portfolio.asset_class == inputs.settings.cash_asset_class]
    return float(cash_row.iloc[0].market_value)


def opening_position(inputs: Inputs) -> Opening:
    """The floor applies from the data cutoff: an opening balance already below it is a constraint, whatever the
    forecast flows bring later."""
    cash, floor = exact(opening_cash(inputs)), exact(inputs.settings.liquidity_floor)
    below = below_floor(cash, floor)
    return Opening(inputs.settings.data_cutoff.date().isoformat(), float(cash), float(floor), "CONSTRAINT" if below else "OK",
                   float(EXACT.subtract(floor, cash)) if below else 0.0)


def liquidity_outlook(inputs: Inputs) -> list[Liquidity]:
    cash, floor = exact(opening_cash(inputs)), exact(inputs.settings.liquidity_floor)
    result = []
    for row in inputs.liquidity.sort_values("period").itertuples(index=False):
        net = EXACT.subtract(exact(row.expected_inflows), exact(row.expected_outflows))
        cash = EXACT.add(cash, net)
        result.append(Liquidity(row.period, float(row.expected_inflows), float(row.expected_outflows), float(net), float(cash),
                                "CONSTRAINT" if below_floor(cash, floor) else "OK"))
    return result


def open_exceptions(inputs: Inputs) -> list[dict[str, str]]:
    rank = {"High": 0, "Medium": 1, "Low": 2}
    rows = inputs.compliance[inputs.compliance.status == "Open"].to_dict("records")
    return sorted(rows, key=lambda row: (rank[row["materiality"]], row["due_date"], row["exception_id"]))


def manager_watchlist(inputs: Inputs) -> list[dict[str, str]]:
    return inputs.managers.loc[inputs.managers.watchlist.str.lower() == "yes"].to_dict("records")


def collect_exceptions(inputs: Inputs) -> list[dict[str, object]]:
    """The exception list recorded in the audit evidence (moved unchanged from ``cli.main``)."""
    exceptions: list[dict[str, object]] = []
    for item in allocations(inputs):
        if item.status == "BREACH" or item.concentration_status == "BREACH":
            exceptions.append({"type": "allocation_or_concentration", "asset_class": item.asset_class, "status": item.status, "concentration": item.concentration_status})
    opening = opening_position(inputs)
    if opening.status == "CONSTRAINT":
        exceptions.append({"type": "liquidity_opening", "as_of": opening.as_of, "cash": opening.cash})
    for item in liquidity_outlook(inputs):
        if item.status == "CONSTRAINT":
            exceptions.append({"type": "liquidity", "period": item.period, "projected_cash": item.projected_cash})
    for item in open_exceptions(inputs):
        exceptions.append({"type": "compliance", "id": item["exception_id"], "materiality": item["materiality"]})
    for item in manager_watchlist(inputs):
        exceptions.append({"type": "manager_watch", "manager": item["manager"]})
    return exceptions
