"""How amounts, percentages and dates are written: the single formatter (docs/EDITORIAL.md, section 3).

Used by the engine's briefing, the Control and the Analyst. ``frontend/src/i18n.js`` holds the same rule for the screen;
tests/test_formats.py compares the two on many values. Rounding is half-up on the binary value, as JavaScript's toFixed.

A value that would be written exactly like a limit it does not equal takes more decimals until the two differ.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Context, Decimal
from functools import lru_cache

LANGUAGES = ("en", "fr")
NBSP, THIN, MINUS = " ", " ", "−"
UNITS = {"en": ((1e6, "m"), (1e9, "bn"), (1e12, "tn")), "fr": ((1e6, "M"), (1e9, "Md"))}
MONTHS = {"en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
          "fr": ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")}
WORDS = {"en": ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"),
         "fr": ("Aucun", "Un", "Deux", "Trois", "Quatre", "Cinq", "Six", "Sept", "Huit", "Neuf", "Dix", "Onze", "Douze")}


# Enough digits for any double written in full (at most 309 before the point) and its decimals. The default context
# (28 digits) raised InvalidOperation on amounts the loader accepts, such as 1 followed by 255 zeros (lot 3, group 6).
WIDE = Context(prec=1000)


def _fixed(value: float, decimals: int) -> str:
    return str(Decimal(abs(value)).quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP, context=WIDE))


def _digits(text: str, lang: str) -> str:
    whole, _, rest = text.partition(".")
    whole = re.sub(r"(?<=\d)(?=(\d{3})+$)", "," if lang == "en" else THIN, whole)
    return whole + (("." if lang == "en" else ",") + rest if rest else "")


def _sign(value: float, text: str, plus: bool = False) -> str:
    zero = not re.search(r"[1-9]", text)
    return ("" if zero else MINUS if value < 0 else "+" if plus else "") + text


def number(value: float, decimals: int = 0, lang: str = "en", plus: bool = False) -> str:
    return _sign(value, _digits(_fixed(value, decimals), lang), plus)


def _short(value: float, lang: str, extra: int = 0) -> str:
    """Three significant figures with the unit; whole below one million."""
    size = abs(value)
    if math.floor(size + 0.5) < 1_000_000:
        return _sign(value, _digits(_fixed(size, min(extra, 2)), lang))
    units = UNITS[lang]
    for unit, name in units:
        scaled = size / unit
        for decimals in (2, 1, 0):
            text = _fixed(scaled, decimals)
            if float(text) < 10 ** (3 - decimals):
                return _sign(value, _digits(_fixed(scaled, decimals + extra), lang)) + NBSP + name
    return _sign(value, _digits(_fixed(scaled, extra), lang)) + NBSP + name


def short(value: float, lang: str = "en", limit: float | None = None) -> str:
    """The amount without its currency: 1.50 bn, 230 m, 45,000."""
    if limit is not None and value != limit:
        for extra in range(10):
            text = _short(value, lang, extra)
            if text != _short(limit, lang, extra):
                return text
    return _short(value, lang)


def money(value: float, currency: str, lang: str = "en", limit: float | None = None, plus: bool = False) -> str:
    text = short(value, lang, limit)
    return ("+" if plus and value > 0 and re.search(r"[1-9]", text) else "") + text + NBSP + currency


def full(value: float, currency: str, lang: str = "en") -> str:
    """Every digit; Details and exports only."""
    return number(value, 0 if float(value).is_integer() else 2, lang) + NBSP + currency


class Column:
    """One unit for a whole column of amounts: ``header`` carries it, ``cell`` does not."""

    def __init__(self, values: Iterable[float], currency: str, lang: str = "en", limit: float | None = None):
        values = list(values)
        top = max((abs(v) for v in values), default=0)
        unit, name = next(((u, n) for u, n in reversed(UNITS[lang]) if math.floor(top + 0.5) >= u), (1.0, ""))
        self.unit, self.lang = unit, lang
        self.header = " ".join(x for x in ((currency, name) if lang == "en" else (name, currency)) if x)
        self.decimals = 2 if name else 0
        while self.decimals and self.decimals < 4 and any(v and not re.search(r"[1-9]", self.cell(v)) for v in values):
            self.decimals += 1   # a small amount in a large unit keeps a significant digit
        if limit is not None:
            while self.decimals < 9 and any(v != limit and self.cell(v) == self.cell(limit) for v in values):
                self.decimals += 1

    def cell(self, value: float, plus: bool = False) -> str:
        return number(value / self.unit, self.decimals, self.lang, plus)


@lru_cache(maxsize=32)
def _texts(limits: tuple[float, ...], decimals: int) -> Counter:
    """How many limits print as each text at this number of decimals (computed once per list, not once per value)."""
    return Counter(_fixed(x, decimals) for x in limits)


@lru_cache(maxsize=32)
def _values(limits: tuple[float, ...]) -> Counter:
    return Counter(limits)


def _pct(value: float, decimals: int, lang: str, limits: Iterable[float]) -> str:
    """As many decimals as it takes (up to 6) for the value to print unlike every limit that differs from it. Counted,
    not compared pair by pair: the same result, without the quadratic cost on 10,000 classes (lot 3, group 6)."""
    limits = tuple(limits)
    same = _values(limits)[value]
    while decimals < 6 and _texts(limits, decimals)[_fixed(value, decimals)] > same:
        decimals += 1
    return number(value, decimals, lang)


def pct(value: float, lang: str = "en", limits: Iterable[float] = (), table: bool = False) -> str:
    return _pct(value, 2 if table else 1, lang, limits) + NBSP + "%"


def points(value: float, lang: str = "en") -> str:
    decimals = 2
    while decimals < 6 and value and not re.search(r"[1-9]", _fixed(value, decimals)):
        decimals += 1
    return number(value, decimals, lang, plus=True) + NBSP + ("pp" if lang == "en" else "pts")


def plain(value: float, lang: str = "en") -> str:
    """A setting as it was given: no padding zeros."""
    text = _fixed(value, 6)
    return _sign(value, _digits(text.rstrip("0").rstrip(".") if "." in text else text, lang))


def span(low: float, high: float, lang: str = "en") -> str:
    return f"{plain(low, lang)}–{plain(high, lang)}{NBSP}%"


def _day(value: date | str) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def day(value: date | str, lang: str = "en") -> str:
    d = _day(value)
    return f"{d.day}{NBSP}{MONTHS[lang][d.month - 1]}"


def day_year(value: date | str, lang: str = "en") -> str:
    return f"{day(value, lang)}{NBSP}{_day(value).year}"


def day_table(value: date | str, lang: str = "en") -> str:
    d = _day(value)
    return day_year(d, lang) if lang == "en" else f"{d.day:02d}/{d.month:02d}/{d.year}"


def period(start: date | str, end: date | str, lang: str = "en") -> str:
    a, b = _day(start), _day(end)
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}–{day_year(b, lang)}"
    return f"{day(a, lang) if a.year == b.year else day_year(a, lang)} – {day_year(b, lang)}"


def time_of(value: datetime, place: str | None = None) -> str:
    return f"{value.hour:02d}:{value.minute:02d}" + (f" ({place})" if place else "")


def count(value: int, lang: str = "en") -> str:
    return number(value, 0, lang)


def words(value: int, lang: str = "en", feminine: bool = False) -> str:
    """A count at the start of a sentence: Three, Trois, Une."""
    if not 0 <= value < len(WORDS[lang]):
        return count(value, lang)
    text = WORDS[lang][value]
    return text + "e" if feminine and lang == "fr" and value in (1,) else "Aucune" if feminine and lang == "fr" and value == 0 else text
