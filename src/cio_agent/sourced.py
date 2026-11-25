"""Sourced text: prose in which every figure is a reference to a field of the run output.

    Private Equity is at {{pct:/policy/0/current}}; cash falls to {{money:/liquidity/0/projectedCash}}.

A reference is ``{{format:pointer}}``: a declared format and an RFC 6901 JSON pointer. ``count`` also accepts equality
filters on a list of objects: ``{{count:/exceptions?category=Compliance&materiality=HIGH}}``.

Formatting follows the rest of the tool. The engine (Python) and the interface (JavaScript) round exact ties
differently; a value they would display differently is refused rather than displayed in one of the two ways.

This module is internal to the Control. Text for a reader comes only from ``control.control_text``.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .amounts import abbreviate, money

REFERENCE = re.compile(r"\{\{([^{}]*)\}\}")
FORMATS = ("pct", "pct.pp", "money", "money.m", "date", "date.day", "count", "text", "text.cap")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MAX_ABS = 1e15
MAX_TEXT = 200


class SourceError(ValueError):
    """A reference that cannot be displayed; ``code`` says why."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Reference:
    start: int
    end: int
    body: str


def references(text: str) -> list[Reference]:
    return [Reference(m.start(), m.end(), m.group(1)) for m in REFERENCE.finditer(text)]


def resolve(run: dict, pointer: str) -> object:
    """Strict RFC 6901: no negative, signed or zero-padded index, no ``-``, no partial match."""
    if not pointer.startswith("/"):
        raise SourceError("MALFORMED_REFERENCE", "A pointer starts with /")
    node: object = run
    for raw in pointer[1:].split("/"):
        if re.search(r"~(?![01])", raw):
            raise SourceError("MALFORMED_REFERENCE", "Invalid ~ escape in the pointer")
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and key in node:
            node = node[key]
        elif isinstance(node, list) and re.fullmatch(r"0|[1-9][0-9]{0,6}", key) and int(key) < len(node):
            node = node[int(key)]
        else:
            raise SourceError("UNKNOWN_REFERENCE", f"{pointer} does not exist in this run")
    return node


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SourceError("WRONG_TYPE", "The field is not a number")
    if not math.isfinite(value) or abs(value) > MAX_ABS:
        raise SourceError("WRONG_TYPE", "The number is not finite or is out of range")
    return value


def _same(engine: str, interface: str) -> str:
    if engine != interface:
        raise SourceError("AMBIGUOUS_ROUNDING", "The engine and the interface would round this value differently")
    return engine


def _fixed2(value: float) -> str:
    """Two decimals, only when Python's rounding and JavaScript's toFixed agree."""
    js = str(Decimal(abs(value)).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return _same(f"{value:.2f}", ("-" if value < 0 else "") + js)


def _whole(value: float) -> str:
    """Thousands separators, only when Python's rounding and JavaScript's Math.round agree."""
    js = math.floor(value) + (1 if Decimal(value) - math.floor(value) >= Decimal("0.5") else 0)
    sign = "-" if js == 0 and (value < 0 or math.copysign(1, value) < 0) else ""
    return _same(f"{value:,.0f}", f"{sign}{js:,}")


def _iso(value: object) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise SourceError("WRONG_TYPE", "The field is not a date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise SourceError("WRONG_TYPE", "The field is not a date") from exc


def _currency(run: dict) -> str:
    reporting = run.get("reporting")
    value = reporting.get("currency") if isinstance(reporting, dict) else None
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z]{2,8}", value):
        raise SourceError("WRONG_TYPE", "The run has no usable currency")
    return value


def _filtered(value: object, query: str) -> list:
    if not isinstance(value, list):
        raise SourceError("WRONG_TYPE", "Only a list can be filtered")
    wanted: dict[str, str] = {}
    for part in query.split("&"):
        key, eq, expected = part.partition("=")
        if not key or not eq or key in wanted:
            raise SourceError("MALFORMED_REFERENCE", "A filter is written key=value")
        wanted[key] = expected
    for item in value:
        if not isinstance(item, dict) or any(k not in item for k in wanted):
            raise SourceError("UNKNOWN_REFERENCE", "The filter uses a field that does not exist in this list")
    return [i for i in value if all(isinstance(i[k], str) and i[k] == v for k, v in wanted.items())]


def allowed(pointer: str, patterns: list[str]) -> bool:
    parts = pointer.split("/")
    return any(len(p.split("/")) == len(parts) and all(a in ("*", b) for a, b in zip(p.split("/"), parts)) for p in patterns)


def render(run: dict, body: str, fields: dict[str, list[str]]) -> str:
    """Value of one reference, formatted as the tool formats it."""
    fmt, colon, target = body.partition(":")
    if not colon:
        raise SourceError("MALFORMED_REFERENCE", "A reference is written {{format:pointer}}")
    if fmt not in FORMATS:
        raise SourceError("UNKNOWN_FORMAT", f"Unknown format: {fmt[:20]}")
    pointer, question, query = target.partition("?")
    if question and fmt != "count":
        raise SourceError("MALFORMED_REFERENCE", "Only count accepts a filter")
    value = resolve(run, pointer)
    if not allowed(pointer, fields[fmt]):
        raise SourceError("FIELD_NOT_ALLOWED", f"{pointer} cannot be cited as {fmt}")
    if fmt == "pct":
        return f"{_fixed2(_number(value))}%"
    if fmt == "pct.pp":  # as on screen: typographic minus, no sign on zero
        v = _number(value)
        return ("+" if v > 0 else "−" if v < 0 else "") + _fixed2(abs(v)) + " pp"
    if fmt == "money":
        v = _number(value)
        return money(v, _currency(run), _whole(v))
    if fmt == "money.m":
        return abbreviate(_number(value))
    if fmt == "date":
        return _iso(value).isoformat()
    if fmt == "date.day":
        d = _iso(value)
        return f"{d.day} {MONTHS[d.month - 1]}"
    if fmt == "count":
        if question:
            return str(len(_filtered(value, query)))
        if isinstance(value, list):
            return str(len(value))
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise SourceError("WRONG_TYPE", "The field is neither a list nor a whole number")
        return str(value)
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise SourceError("WRONG_TYPE", "The field is not a short text")
    if any(unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") for c in value):
        raise SourceError("INVISIBLE_CHARACTER", "The field contains invisible characters")
    return value[0].upper() + value[1:] if fmt == "text.cap" else value
