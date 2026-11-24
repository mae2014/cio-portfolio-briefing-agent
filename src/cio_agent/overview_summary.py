"""The headline of the Overview, written as sourced text (same logic as ``renderOverview`` in frontend/src/app.js).

Deterministic: no model. It shows that the Control accepts an existing text without changing a displayed character.
Display it only through ``control.control_text``.
"""

from __future__ import annotations


def overview_headline(run: dict) -> str:
    """Two lines: the alert title and its sentence."""
    allocation = [i for i, p in enumerate(run["policy"]) if p["status"] == "BREACH"]
    concentration = [i for i, p in enumerate(run["policy"]) if p["concentrationStatus"] == "BREACH"]
    constraints = [i for i, item in enumerate(run["liquidity"]) if item["status"] == "CONSTRAINT"]
    high = sum(e["category"] == "Compliance" and e["materiality"] == "HIGH" for e in run["exceptions"])
    if not (allocation or concentration or constraints or high):
        return "Within policy\nNo allocation breach, liquidity constraint or high-materiality compliance item in this run."

    def names(indices: list[int], first: bool) -> str:
        return ", ".join(f"{{{{{'text.cap' if first and n == 0 else 'text'}:/policy/{i}/asset}}}}" for n, i in enumerate(indices))

    parts: list[str] = []
    if allocation:
        parts.append(f"{names(allocation, True)} outside {'its' if len(allocation) == 1 else 'their'} permitted range")
    if concentration:
        parts.append(f"{names(concentration, not parts)} above the concentration cap")
    if constraints:
        parts.append(f"{'projected' if parts else 'Projected'} cash below the {{{{money.m:/validationPolicy/liquidityFloor}}}} floor "
                     f"from {{{{date.day:/liquidity/{constraints[0]}/period}}}}")
    if high:
        parts.append(f"{{{{count:/exceptions?category=Compliance&materiality=HIGH}}}} high-materiality compliance item{'' if high == 1 else 's'}")
    return "Requires Investment Committee review\n" + "; ".join(parts) + "."
