"""How amounts are written: one rule for the engine's briefing, the export, the Control and (frontend/src/app.js) the screen.

Below one billion an amount is written in full. From one billion it is abbreviated (``1.50B XAF``); when the abbreviation
loses information the exact amount follows in brackets, so that two different amounts never read the same. The short form
(``abbreviate``) is for labels and headlines: millions, billions, trillions, never thousands of millions.
Rounding is half-up on the binary value, as JavaScript's ``toFixed``.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

UNITS = ((10**6, "M"), (10**9, "B"), (10**12, "T"))


def _short(value: float) -> tuple[Decimal, int, str]:
    for unit, letter in UNITS:
        scaled = Decimal(abs(value) / unit).quantize(Decimal("0.01"), ROUND_HALF_UP)
        if scaled < 1000 or unit == UNITS[-1][0]:
            return scaled, unit, letter
    raise AssertionError("unreachable")


def abbreviate(value: float) -> str:
    scaled, _, letter = _short(value)
    return f"{'-' if value < 0 else ''}{scaled}{letter}"


def figure(value: float, whole: str | None = None) -> str:
    """The amount without its currency. ``whole``: the full figure, when the caller has already written it."""
    whole = f"{value:,.0f}" if whole is None else whole
    if math.floor(abs(value) + 0.5) < 10**9:
        return whole
    scaled, unit, _ = _short(value)
    exact = abs(value) == int(scaled * 100) * (unit // 100)
    return abbreviate(value) + ("" if exact else f" ({whole})")


def money(value: float, currency: str, whole: str | None = None) -> str:
    short, bracket, rest = figure(value, whole).partition(" (")
    return f"{short} {currency}{bracket}{rest}"


def signed_money(value: float, currency: str) -> str:
    return ("+" if value >= 0 else "") + money(value, currency)
