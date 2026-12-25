"""Economic Exposure Core: how much money lies outside a policy limit, exactly (EVI-001C).

For a portfolio of total value T, an asset class of value A and limits in percent (0 to 100):

    upper exposure          max(0, A - T x maximum / 100)
    lower exposure          max(0, T x minimum / 100 - A)
    concentration exposure  max(0, A - T x concentration limit / 100)

Standalone: standard library only, no file, clock, network or model access, and nothing in the product calls it yet.
Specification: docs/EVI-001-SPECIFICATION.md.

- Decimal text in, decimal text out. A float is refused, because it may no longer be the number that was written.
- The total is the exact sum of the classes. A total supplied by a caller, possibly rounded, is not accepted.
- No rounding: an operation that would need it raises instead.
- Missing is not zero: a missing operand makes every figure that needs it UNAVAILABLE, with the reason and the source.
- No classification: BREACH, WATCH and OK stay with ``rules.allocations`` and its tolerance. A positive exposure may
  coexist with a class that the rules report as within its range.
- No sum of exposures: upper and concentration exposure overlap, and one class's excess can be another's shortfall.

An exposure is not a loss, a realized value, a trade size or cash that can be raised. It is the first of five measures
kept apart (``MEASURES``); the others are not calculated here.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Context, Decimal, DivisionByZero, Inexact, InvalidOperation, Overflow
from typing import Any

METHOD = "evi-exposure/1"
MEASURE = "CAPITAL_EXPOSURE"
# Never added, netted or converted into one another (EVI-001-SPECIFICATION, section 2).
MEASURES = ("CAPITAL_EXPOSURE", "POTENTIAL_LIQUIDITY", "ESTIMATED_OPPORTUNITY", "APPROVED_INTERVENTION", "VERIFIED_OUTCOME")
AVAILABLE, UNAVAILABLE = "AVAILABLE", "UNAVAILABLE"
# Why an operand is absent: nothing written; a number whose written text is no longer known; a written text refused
# (form, range or precision).
MISSING, NOT_EXACT, INVALID = "MISSING", "NOT_EXACT", "INVALID"
REASONS = (MISSING, NOT_EXACT, INVALID)

MAX_TEXT = 256        # characters of one operand
MAX_ASSETS = 10_000
MAX_LABEL = 200       # characters of an asset name or a source pointer
CANONICAL = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")
PLAIN = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")   # the spelling cio_agent.loader accepts for an amount
SCIENTIFIC = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))[eE]([+-]?[0-9]{1,4})")   # 1e1, 1.25E-2

# Enough digits for any sum of MAX_ASSETS operands multiplied by another operand; if it ever were not, Inexact raises.
EXACT = Context(prec=2000, Emin=-999_999, Emax=999_999, traps=[Inexact, InvalidOperation, Overflow, DivisionByZero])
ZERO, HUNDRED = Decimal(0), Decimal(100)


class ExposureError(ValueError):
    """The operands cannot be used. ``code`` is stable; the message is for people."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def _text(value: Decimal) -> str:
    """Canonical text of an exact non-negative value: no exponent, no trailing zero, zero is ``0``."""
    return format(EXACT.normalize(value), "f") if value else "0"


def written(text: str) -> str:
    """Canonical form of a number as people write it in a file (``+5``, ``05``, ``5.``, ``.50``), value unchanged."""
    if not isinstance(text, str):
        raise ExposureError("NOT_TEXT", f"expected the written text, got {type(text).__name__}")
    text = text.strip()
    if len(text) > MAX_TEXT:
        raise ExposureError("TOO_LONG", f"more than {MAX_TEXT} characters")
    if not PLAIN.fullmatch(text):
        raise ExposureError("NOT_DECIMAL", f"{text[:40]!r} is not plain decimal notation")
    value = Decimal(text)
    if value < 0:
        raise ExposureError("NEGATIVE", f"{text[:40]} is negative")
    return _text(value)


def percent(text: str) -> str:
    """Canonical form of a written percentage, plain or in exponent notation (``1e1`` is ``10``), parsed exactly.

    Finite only, 0 to 100, and at most 256 characters once written out: ``1e-300`` is refused, never rounded."""
    if not isinstance(text, str):
        raise ExposureError("NOT_TEXT", f"expected the written text, got {type(text).__name__}")
    stripped = text.strip()
    match = SCIENTIFIC.fullmatch(stripped)
    if match is None:
        value = written(stripped)
    else:
        mantissa, exponent = written(match.group(1)), int(match.group(2))
        if abs(exponent) > MAX_TEXT:
            raise ExposureError("TOO_LONG", f"{stripped[:40]!r}: exponent beyond {MAX_TEXT}")
        value = _text(EXACT.scaleb(Decimal(mantissa), exponent))
    if len(value) > MAX_TEXT:
        raise ExposureError("TOO_LONG", f"{stripped[:40]!r} has more than {MAX_TEXT} characters once written out")
    if Decimal(value) > HUNDRED:
        raise ExposureError("PERCENT_RANGE", f"{stripped[:40]!r} is above 100")
    return value


def _label(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_LABEL:
        raise ExposureError("LABEL", f"{name} must be 1 to {MAX_LABEL} characters of text")
    return value


@dataclass(frozen=True)
class Operand:
    """One number of the user's files: its canonical text and where it was read, or the reason why it is absent."""

    text: str | None
    source: str
    reason: str | None = None

    def __post_init__(self) -> None:
        _label(self.source, "source")
        if self.text is None:
            if self.reason not in REASONS:
                raise ExposureError("REASON", f"an absent operand needs a reason among {', '.join(REASONS)}")
            return
        if self.reason is not None:
            raise ExposureError("REASON", "an operand with a value has no reason for absence")
        if not isinstance(self.text, str):
            raise ExposureError("NOT_TEXT", f"{self.source}: expected decimal text, got {type(self.text).__name__}")
        if len(self.text) > MAX_TEXT:
            raise ExposureError("TOO_LONG", f"{self.source}: more than {MAX_TEXT} characters")
        if not CANONICAL.fullmatch(self.text):
            raise ExposureError("NOT_CANONICAL", f"{self.source}: {self.text[:40]!r} is not canonical decimal text")

    @property
    def value(self) -> Decimal | None:
        return None if self.text is None else Decimal(self.text)

    def as_dict(self) -> dict[str, Any]:
        return {"text": self.text, "source": self.source, **({"reason": self.reason} if self.reason else {})}


@dataclass(frozen=True)
class AssetClass:
    asset: str
    market_value: Operand
    minimum_pct: Operand
    maximum_pct: Operand


@dataclass(frozen=True)
class Figure:
    """An exact amount, or UNAVAILABLE with what is absent. ``limit`` is the limit as an amount.

    ``total_unknown``: the portfolio total cannot be calculated; ``ExposureReport.total`` names the missing values, once.
    """

    state: str
    amount: str | None = None
    limit: str | None = None
    absent: tuple[Operand, ...] = ()
    total_unknown: bool = False

    def as_dict(self) -> dict[str, Any]:
        if self.state == UNAVAILABLE:
            return {"state": UNAVAILABLE, "absent": [{"source": o.source, "reason": o.reason} for o in self.absent],
                    "totalUnknown": self.total_unknown}
        return {"state": AVAILABLE, "amount": self.amount, **({} if self.limit is None else {"limit": self.limit})}


@dataclass(frozen=True)
class AssetExposure:
    asset: AssetClass
    upper: Figure
    lower: Figure
    concentration: Figure

    @property
    def overlap(self) -> bool | None:
        """True when the same money is above both the maximum and the concentration limit. None when unknown."""
        if UNAVAILABLE in (self.upper.state, self.concentration.state):
            return None
        return self.upper.amount != "0" and self.concentration.amount != "0"


@dataclass(frozen=True)
class ExposureReport:
    currency: str
    concentration_pct: Operand
    total: Figure
    assets: tuple[AssetExposure, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "method": METHOD, "measure": MEASURE, "currency": self.currency, "additive": False,
            "concentrationPct": self.concentration_pct.as_dict(), "total": self.total.as_dict(),
            "assets": [{
                "asset": a.asset.asset, "marketValue": a.asset.market_value.as_dict(),
                "minimumPct": a.asset.minimum_pct.as_dict(), "maximumPct": a.asset.maximum_pct.as_dict(),
                "upper": a.upper.as_dict(), "lower": a.lower.as_dict(), "concentration": a.concentration.as_dict(),
                "overlap": a.overlap,
            } for a in self.assets],
        }

    def to_json(self) -> str:
        """Same report, same bytes. Every amount is a JSON string, so no reader can turn it into a float unasked."""
        return json.dumps(self.as_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _percent(operand: Operand, name: str) -> Decimal | None:
    value = operand.value
    if value is not None and value > HUNDRED:
        raise ExposureError("PERCENT_RANGE", f"{operand.source}: {name} is above 100")
    return value


def _figure(total: Decimal | None, held: Operand, percent: Operand, *, above: bool) -> Figure:
    """Money above (or below) ``percent`` of the total."""
    missing = tuple(o for o in (held, percent) if o.text is None)
    if missing or total is None:
        return Figure(UNAVAILABLE, absent=missing, total_unknown=total is None)
    limit = EXACT.divide(EXACT.multiply(total, percent.value), HUNDRED)
    gap = EXACT.subtract(held.value, limit) if above else EXACT.subtract(limit, held.value)
    return Figure(AVAILABLE, _text(gap if gap > 0 else ZERO), _text(limit))


def evaluate(assets: Iterable[AssetClass], concentration_pct: Operand, currency: str) -> ExposureReport:
    """Exposure of every asset class of ONE complete portfolio in ONE currency. The total is their exact sum."""
    rows = tuple(assets)
    if not rows:
        raise ExposureError("EMPTY", "no asset class")
    if len(rows) > MAX_ASSETS:
        raise ExposureError("TOO_MANY", f"more than {MAX_ASSETS} asset classes")
    _label(currency, "currency")
    _percent(concentration_pct, "the concentration limit")
    seen: set[str] = set()
    for row in rows:
        if _label(row.asset, "asset") in seen:
            raise ExposureError("DUPLICATE", f"asset class {row.asset[:40]!r} appears twice")
        seen.add(row.asset)
        low, high = _percent(row.minimum_pct, "the minimum"), _percent(row.maximum_pct, "the maximum")
        if low is not None and high is not None and low > high:
            raise ExposureError("LIMIT_ORDER", f"{row.minimum_pct.source}: the minimum is above the maximum")

    absent = tuple(row.market_value for row in rows if row.market_value.text is None)
    total: Decimal | None = None
    if not absent:
        total = ZERO
        for row in rows:
            total = EXACT.add(total, row.market_value.value)
        if total == 0:
            raise ExposureError("ZERO_TOTAL", "the portfolio total is zero: a percentage of it has no meaning")
    return ExposureReport(
        currency, concentration_pct,
        Figure(UNAVAILABLE, absent=absent, total_unknown=True) if total is None else Figure(AVAILABLE, _text(total)),
        tuple(AssetExposure(
            row,
            upper=_figure(total, row.market_value, row.maximum_pct, above=True),
            lower=_figure(total, row.market_value, row.minimum_pct, above=False),
            concentration=_figure(total, row.market_value, concentration_pct, above=True),
        ) for row in rows))
