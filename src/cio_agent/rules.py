"""Deterministic monitoring rules: no LLM calls, trading, or market-data access."""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass(frozen=True)
class Liquidity:
    period: str
    inflows: float
    outflows: float
    net_flow: float
    projected_cash: float
    status: str


def allocations(inputs: Inputs) -> list[Allocation]:
    total = float(inputs.portfolio.market_value.sum())
    policy = inputs.policy.set_index("asset_class")
    result = []
    for row in inputs.portfolio.itertuples(index=False):
        bounds = policy.loc[row.asset_class]
        weight = 100.0 * row.market_value / total
        low, high = float(bounds.min_pct), float(bounds.max_pct)
        if weight < low - 1e-9 or weight > high + 1e-9:
            status = "BREACH"
        elif weight <= low + inputs.settings.allocation_watch_buffer_pp + 1e-9 or weight >= high - inputs.settings.allocation_watch_buffer_pp - 1e-9:
            status = "WATCH"
        else:
            status = "OK"
        concentration = inputs.settings.max_asset_class_concentration_pct
        concentration_status = "BREACH" if weight > concentration + 1e-9 else "OK"
        result.append(Allocation(row.asset_class, float(bounds.target_pct), low, high, weight, weight - float(bounds.target_pct), status, concentration, concentration_status))
    return sorted(result, key=lambda item: ({"BREACH": 0, "WATCH": 1, "OK": 2}[item.status], 0 if item.concentration_status == "BREACH" else 1, -abs(item.drift_pp)))


def liquidity_outlook(inputs: Inputs) -> list[Liquidity]:
    cash_row = inputs.portfolio.loc[inputs.portfolio.asset_class == inputs.settings.cash_asset_class]
    cash = float(cash_row.iloc[0].market_value)
    result = []
    for row in inputs.liquidity.sort_values("period").itertuples(index=False):
        net = float(row.expected_inflows - row.expected_outflows)
        cash += net
        result.append(Liquidity(row.period, float(row.expected_inflows), float(row.expected_outflows), net, cash, "CONSTRAINT" if cash < inputs.settings.liquidity_floor else "OK"))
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
    for item in liquidity_outlook(inputs):
        if item.status == "CONSTRAINT":
            exceptions.append({"type": "liquidity", "period": item.period, "projected_cash": item.projected_cash})
    for item in open_exceptions(inputs):
        exceptions.append({"type": "compliance", "id": item["exception_id"], "materiality": item["materiality"]})
    for item in manager_watchlist(inputs):
        exceptions.append({"type": "manager_watch", "manager": item["manager"]})
    return exceptions
