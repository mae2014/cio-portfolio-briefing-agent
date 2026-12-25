"""Economic exposure of a loaded review, from the numbers as written in its files (EVI-001D).

The single bridge between the loader and ``exposure``. Not called by the export, the server or the screens: exposing the
amounts is EVI-001F, after contract 2.3 is reviewed.

- Values: ``portfolio.market_value`` is the written decimal or was refused (LIQ-002a), so its float is exact.
- Limits: ``Inputs.written`` keeps the text of ``min_pct`` and ``max_pct``; ``Settings.concentration_text`` the text of
  the concentration limit. Exponent notation is read exactly; out of range, too long or unreadable text makes the figure
  UNAVAILABLE (INVALID), and a number without its text makes it UNAVAILABLE (NOT_EXACT). The review itself is not refused:
  what the engine accepts does not change.
- Currency: one per review, checked by the loader (EVI-000 F7). Nothing is converted.
"""

from __future__ import annotations

from decimal import Decimal

from . import exposure
from .exposure import INVALID, NOT_EXACT, AssetClass, ExposureError, ExposureReport, Operand
from .loader import Inputs

CONCENTRATION_SOURCE = "config.yaml:monitoring.max_asset_class_concentration_pct"


def _written_percent(text: str | None, number: float, source: str) -> Operand:
    if text is None:
        return Operand(None, source, NOT_EXACT)
    try:
        canonical = exposure.percent(text)
    except ExposureError:
        return Operand(None, source, INVALID)
    if abs(float(canonical) - float(number)) > 1e-9:   # the frame was changed after reading: the text is not its source
        return Operand(None, source, NOT_EXACT)
    return Operand(canonical, source)


def _value(number: float, source: str) -> Operand:
    return Operand(exposure.written(format(Decimal(repr(float(number))), "f")), source)


def report(inputs: Inputs) -> ExposureReport:
    """Upper, lower and concentration exposure of every asset class. Raises ExposureError only on a total of zero."""
    policy = {row.asset_class: (index, row) for index, row in enumerate(inputs.policy.itertuples(index=False), start=2)}
    rows = []
    for number, row in enumerate(inputs.portfolio.itertuples(index=False), start=2):
        at, limits = policy[row.asset_class]
        low, high = (_written_percent(inputs.written.get(f"policy.csv:{at}:{column}"), getattr(limits, column),
                                      f"policy.csv:{at}:{column}") for column in ("min_pct", "max_pct"))
        if low.text is not None and high.text is not None and Decimal(low.text) > Decimal(high.text):
            # inverted beyond the digits a float keeps: the engine saw them in order, the exact texts are not
            low, high = Operand(None, low.source, INVALID), Operand(None, high.source, INVALID)
        rows.append(AssetClass(row.asset_class, _value(row.market_value, f"portfolio.csv:{number}:market_value"), low, high))
    cap = _written_percent(inputs.settings.concentration_text, inputs.settings.max_asset_class_concentration_pct,
                           CONCENTRATION_SOURCE)
    return exposure.evaluate(rows, cap, inputs.settings.currency.strip().upper())
