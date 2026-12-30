"""Synthetic books for the lot 3 exit tests (contract 3.0): CSV texts and form settings for ``server.run_engine``.

Everything is fictitious. Amounts are written as text, exactly as a person would type them in a file.
"""

from __future__ import annotations

from declared_dates import declared

CUTOFF_DAY = "2026-11-13"
SETTINGS = {
    "institution": "Lot 3 Test Office (synthetic)", "reporting_period_start": "2026-11-09",
    "reporting_period_end": "2026-11-13", "data_cutoff": "2026-11-13T17:00:00+03:00", "committee_date": "2026-11-17",
    "currency": "USD", "liquidity_floor": "1", "allocation_watch_buffer_pp": "1",
    "max_asset_class_concentration_pct": "45",
}


def book(classes: list[tuple[str, str, str, str, str]], *, cap: str = "45", buffer: str = "1", floor: str = "1",
         undated: tuple[str, ...] = (), policy_lines: list[str] | None = None) -> tuple[dict, dict]:
    """``classes``: (name, market value text, target, minimum text, maximum text). One of them must be "Cash".

    Returns (settings, files) for ``run_engine``. ``undated``: files given no declared date. ``policy_lines`` replaces
    the data lines of policy.csv as written (blank lines included)."""
    portfolio = "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n" + "".join(
        f"{name},{value},0,0,{CUTOFF_DAY}\n" for name, value, *_ in classes)
    policy = "asset_class,target_pct,min_pct,max_pct\n" + (
        "".join(line + "\n" for line in policy_lines) if policy_lines is not None
        else "".join(f"{name},{target},{low},{high}\n" for name, _, target, low, high in classes))
    files = {
        "portfolio.csv": portfolio,
        "policy.csv": policy,
        "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n2026-11-20,0,0,none\n",
        "managers.csv": "manager,asset_class,status,watchlist,update,action,owner,due_date\n"
                        f"Manager One,{classes[0][0]},Active,no,Update received,No action,Investment Team,2026-12-01\n",
        "compliance.csv": "exception_id,category,description,policy_limit,observed_value,materiality,status,owner,due_date,"
                          "source_ref\nCMP-001,Operations,Closed item,None,None,Low,Closed,Compliance,2026-11-18,ref-001\n",
    }
    dates = {k: v for k, v in declared(CUTOFF_DAY).items() if k not in undated}
    settings = {**SETTINGS, "max_asset_class_concentration_pct": cap, "allocation_watch_buffer_pp": buffer,
                "liquidity_floor": floor, "source_dates": dates}
    return settings, files


def three(name: str, value: str, total: str, target: str, low: str, high: str, *, cash: str, other: str,
          other_target: str) -> list[tuple[str, str, str, str, str]]:
    """A class under test, Cash and two other classes whose values complete the stated total (texts, exact)."""
    from decimal import Decimal
    rest = Decimal(total) - Decimal(value) - Decimal(cash) - Decimal(other)
    assert rest > 0, "the book does not close"
    t_rest = Decimal(100) - Decimal(target) - Decimal(5) - Decimal(other_target)
    return [(name, value, target, low, high), ("Cash", cash, "5", "0", "100"),
            ("Other One", other, other_target, "0", "100"), ("Other Two", format(rest, "f"), format(t_rest, "f"), "0", "100")]
