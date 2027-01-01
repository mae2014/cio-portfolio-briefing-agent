"""C-1 (owner decision, 22 Dec 2026): under contract 2.2 an undated required input stops the run.

Test fixtures that run the engine through the local application therefore declare the date of each file other than
portfolio.csv (which is dated by its own valuation_asof). Declaring the cutoff day keeps the exported asOf at the cutoff,
as before; only the basis changes, from "not declared" to "declared by the user"."""

from __future__ import annotations

UNDATED_FILES = ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")


def declared(day: str) -> dict[str, str]:
    """source_dates for the setup form or /api/run: every file other than portfolio.csv accurate as of ``day``."""
    return {name: day for name in UNDATED_FILES}
