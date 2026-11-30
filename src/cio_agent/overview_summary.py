"""The headline of the Overview, written as sourced text from the catalogue (same logic as ``headline`` in app.js).

Deterministic: no model. It shows that the Control accepts an existing text without changing a displayed character.
Display it only through ``control.control_text``.
"""

from __future__ import annotations

from .i18n import tr, trn


def overview_headline(run: dict, lang: str = "en") -> str:
    """Two lines: the alert title and its sentences."""
    allocation = sum(p["status"] == "BREACH" for p in run["policy"])
    concentration = sum(p["concentrationStatus"] == "BREACH" for p in run["policy"])
    constraints = [i for i, item in enumerate(run["liquidity"]) if item["status"] == "CONSTRAINT"]
    high = sum(e["category"] == "Compliance" and e["materiality"] == "HIGH" for e in run["exceptions"])
    parts: list[str] = []
    if allocation:
        parts.append(trn(lang, "head.allocation", allocation, w="{{count.words.f:/policy?status=BREACH}}"))
    if concentration:
        parts.append(trn(lang, "head.concentration", concentration, w="{{count.words.f:/policy?concentrationStatus=BREACH}}"))
    if constraints:
        parts.append(tr(lang, "head.cash", floor="{{money:/validationPolicy/liquidityFloor}}", date=f"{{{{date.day:/liquidity/{constraints[0]}/period}}}}"))
    if high:
        parts.append(trn(lang, "head.compliance", high, w="{{count.words:/exceptions?category=Compliance&materiality=HIGH}}"))
    if not parts:
        return tr(lang, "head.within") + "\n" + tr(lang, "head.calm")
    return tr(lang, "head.required") + "\n" + " ".join(parts)
