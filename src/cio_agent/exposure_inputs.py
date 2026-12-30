"""Economic exposure of a loaded review, from the numbers as written in its files (EVI-001D).

The single bridge between the loader and ``exposure``. ``block`` writes the exposure block of a contract 3.0.0 run output
(lot 3); ``report`` is the earlier reading, kept for its tests. No screen shows the amounts before lot 4.

- Values: ``portfolio.market_value`` is the written decimal or was refused (LIQ-002a), so its float is exact.
- Limits: ``Inputs.written`` keeps the text of ``min_pct`` and ``max_pct``; ``Settings.concentration_text`` the text of
  the concentration limit. Exponent notation is read exactly; out of range, too long or unreadable text makes the figure
  UNAVAILABLE (INVALID), and a number without its text makes it UNAVAILABLE (NOT_EXACT). The review itself is not refused:
  what the engine accepts does not change.
- Currency: one per review, checked by the loader (EVI-000 F7). Nothing is converted.
"""

from __future__ import annotations

import re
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


# ---------- contract 3.0: the exposure block of the run output (CONTRACT-3.0-SPEC, section 4) ----------
FORM = re.compile(r"([+-]?)([0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?)([0-9]+))?")   # section 4.2, whole text
MAX_OPERAND = 256
MAX_CLASSES = 10_000
LABEL_LIMIT = 200
CONFIG_POINTER = {"setting": "config:monitoring.max_asset_class_concentration_pct"}
FORM_POINTER = {"setting": "settings:max_asset_class_concentration_pct"}


def canonical(value: Decimal) -> str:
    """Canonical text of a value of 0 or more: no sign, no exponent, no leading or trailing zero."""
    return exposure._text(value) if value else "0"


def money_text(number: float) -> str:
    """The exact canonical writing of an amount the loader kept (its shortest round-trip text, LIQ-002a)."""
    return canonical(Decimal(repr(float(number))))


def _refusal(text: str) -> str | None:
    """Why a written limit, of the form above and at most 256 characters, cannot be used; None when it can (section 4.2)."""
    sign, _, _, exponent = FORM.fullmatch(text).groups()
    value = Decimal(text)
    if sign == "-" and value != 0:
        return "NEGATIVE"
    if exponent and (len(exponent.lstrip("0")) > 4 or int(exponent) > MAX_OPERAND):
        return "TOO_LONG"
    if len(canonical(abs(value))) > MAX_OPERAND:
        return "TOO_LONG"
    return "PERCENT_RANGE" if value > 100 else None


def limit_operand(text: str | None, number: float, pointer: dict) -> dict:
    """A limit as the block writes it: its canonical text, or NOT_EXACT, or INVALID with the refused text."""
    written = None if text is None else text.strip()
    if written is None or not FORM.fullmatch(written):
        return {"reason": NOT_EXACT, "pointer": pointer}
    if len(written) > MAX_OPERAND:
        return {"reason": INVALID, "error": "TOO_LONG", "lexemeOmitted": "TOO_LONG", "pointer": pointer}
    if float(written) != number:          # section 6.3: the text is not the source of the number of the file
        return {"reason": NOT_EXACT, "pointer": pointer}
    error = _refusal(written)
    if error is not None:
        return {"reason": INVALID, "error": error, "lexeme": written, "pointer": pointer}
    return {"text": canonical(Decimal(written)), "pointer": pointer}


def not_calculated(labels: list[str], values: list[float]) -> str | None:
    """The NOT_CALCULATED code, first in the order of section 4.1, or None."""
    if any(len(label) > LABEL_LIMIT for label in labels):
        return "LABEL_TOO_LONG"
    if len(labels) > MAX_CLASSES:
        return "TOO_MANY_CLASSES"
    if any(len(money_text(v)) > MAX_OPERAND for v in values):
        return "VALUE_TOO_LONG"
    return None


def block(inputs: Inputs, order: list[str], clearance_codes: list[str], cap_pointer: dict) -> dict:
    """The ``economicExposure`` block, classes in ``policy[]`` order. WITHHELD and NOT_CALCULATED carry no operand, no limit
    amount and no total (section 4.2, requirement 5)."""
    head = {"method": exposure.METHOD, "measure": exposure.MEASURE, "additive": False,
            "currency": inputs.settings.currency.strip().upper()}
    if clearance_codes:
        return {"status": "WITHHELD", **head, "codes": list(clearance_codes)}
    portfolio = {row.asset_class: (record, row) for record, row in enumerate(inputs.portfolio.itertuples(index=False), start=2)}
    policy = {row.asset_class: (record, row) for record, row in enumerate(inputs.policy.itertuples(index=False), start=2)}
    code = not_calculated(order, [portfolio[name][1].market_value for name in order])
    if code is not None:
        return {"status": "NOT_CALCULATED", **head, "code": code}
    s = inputs.settings
    cap = limit_operand(s.concentration_text, s.max_asset_class_concentration_pct, cap_pointer)
    rows = []
    for name in order:
        held_at, held = portfolio[name]
        limits_at, limits = policy[name]
        low, high = (limit_operand(inputs.written.get(f"policy.csv:{limits_at}:{column}"), float(getattr(limits, column)),
                                   {"inputFile": "policy.csv", "record": limits_at, "column": column})
                     for column in ("min_pct", "max_pct"))
        if "text" in low and "text" in high and Decimal(low["text"]) > Decimal(high["text"]):
            # inverted beyond the digits a double keeps: the engine saw them in order, the exact texts are not
            low = {"reason": INVALID, "error": "LIMIT_ORDER", "lexeme": inputs.written[f"policy.csv:{limits_at}:min_pct"].strip(),
                   "pointer": low["pointer"]}
            high = {"reason": INVALID, "error": "LIMIT_ORDER", "lexeme": inputs.written[f"policy.csv:{limits_at}:max_pct"].strip(),
                    "pointer": high["pointer"]}
        value = {"text": money_text(held.market_value),
                 "pointer": {"inputFile": "portfolio.csv", "record": held_at, "column": "market_value"}}
        rows.append((name, value, low, high))

    def core(o: dict) -> Operand:
        return Operand(o.get("text"), "-", None if "text" in o else o["reason"])

    result = exposure.evaluate([AssetClass(name, *(core(o) for o in (v, lo, hi))) for name, v, lo, hi in rows], core(cap),
                               head["currency"])

    def figure(f: exposure.Figure, limit: dict) -> dict:
        if f.state == exposure.UNAVAILABLE:
            return {"state": f.state, "reason": limit["reason"]}
        return {"state": f.state, "amount": f.amount, "limitAmount": f.limit}

    # dateBasis: the weakest basis of the class's CSV operands; policy.csv is never FILE, so it is DECLARED (section 6.2)
    return {"status": "CALCULATED", **head, "portfolioTotal": {"state": "AVAILABLE", "amount": result.total.amount},
            "concentrationPct": cap,
            "assets": [{"asset": name, "marketValue": v, "minimumPct": lo, "maximumPct": hi,
                        "upper": figure(a.upper, hi), "lower": figure(a.lower, lo), "concentration": figure(a.concentration, cap),
                        "overlap": a.overlap, "dateBasis": "DECLARED"}
                       for (name, v, lo, hi), a in zip(rows, result.assets)]}
