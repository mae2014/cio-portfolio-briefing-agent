"""Render a reviewable Markdown briefing from validated, deterministic results."""

from __future__ import annotations

from .loader import Inputs
from .rules import allocations, liquidity_outlook, manager_watchlist, open_exceptions
from .stress import liquidity_stress


def _cell(value: object) -> str:
    text = str(value) if value is not None and str(value).strip() else "Not provided"
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _table(headers: list[str], rows: list[list[object]]) -> str:
    top = "| " + " | ".join(_cell(head) for head in headers) + " |"
    separator = "| " + " | ".join("---" for _ in headers) + " |"
    values = ["| " + " | ".join(_cell(value) for value in row) + " |" for row in rows]
    if not values:
        values = ["| " + " | ".join(["None reported"] + ["—"] * (len(headers) - 1)) + " |"]
    return "\n".join([top, separator, *values])


def _money(amount: float, currency: str) -> str:
    return f"{amount:,.0f} {currency}"


def _stress_summary(stress: list, currency: str) -> list[str]:
    if not stress:
        return []
    worst = min(stress, key=lambda r: (r.lowest_cash, r.scenario.name))
    return [f"- **Liquidity stress ({len(stress)} deterministic scenarios):** worst is {_cell(worst.scenario.name)}, "
            f"lowest projected cash {_money(worst.lowest_cash, currency)} on {worst.lowest_period}"
            + (", **below zero**" if worst.lowest_cash < 0 else "")]


def _stress_section(stress: list, currency: str, floor: float) -> list[str]:
    if not stress:
        return []
    return [
        "",
        "### Liquidity stress (deterministic scenarios)",
        "Each scenario scales every supplied forecast flow: outflows are multiplied, inflows reduced by a haircut. "
        "Starting cash and floor are unchanged. These are **not** probabilistic estimates and do not model the "
        "market liquidity of non-cash assets.",
        _table(
            ["Scenario", "Outflows", "Inflows", "Lowest projected cash", "On", "First floor breach", "Funding gap to floor"],
            [[r.scenario.name, f"×{r.scenario.outflow_multiplier:g}", f"−{r.scenario.inflow_haircut_pct:g}%",
              _money(r.lowest_cash, currency) + (" (negative)" if r.lowest_cash < 0 else ""), r.lowest_period,
              r.first_breach or "None", _money(r.funding_gap, currency)] for r in stress],
        ),
        f"Funding gap = amount needed to keep the lowest projected cash at the {_money(floor, currency)} floor. "
        "No funding action is instructed.",
    ]


DECISION_FIELDS = ("decision", "next_step", "owner", "authority", "deadline", "rationale")


def decision_items(inputs: Inputs) -> list[dict[str, object]]:
    """Items requiring a human decision, in briefing order (extracted unchanged from ``generate_briefing``).

    Each item also carries ``ref``: the exception it concerns, as (type, key), for the run-output export.
    """
    s = inputs.settings
    allocation = allocations(inputs)
    liquidity = liquidity_outlook(inputs)
    compliance = open_exceptions(inputs)
    watchlist = manager_watchlist(inputs)
    breaches = [a for a in allocation if a.status == "BREACH"]
    concentration_breaches = [a for a in allocation if a.concentration_status == "BREACH"]
    constraints = [item for item in liquidity if item.status == "CONSTRAINT"]
    items: list[dict[str, object]] = []

    def add(ref: tuple[str, str], *values: object) -> None:
        items.append({**dict(zip(DECISION_FIELDS, values)), "ref": ref})

    for a in breaches:
        add(("allocation", a.asset_class),
            f"Review policy breach: {a.asset_class}",
            "Assess options; NO trade authorization",
            s.allocation_decision_owner,
            "Check IPS / IC authority",
            s.committee_date.isoformat(),
            f"{a.weight_pct:.2f}% against {a.min_pct:.2f}–{a.max_pct:.2f}% range")
    for a in concentration_breaches:
        add(("concentration", a.asset_class),
            f"Concentration cap review: {a.asset_class}",
            "Review exposure and applicable limits; NO trade authorization",
            s.allocation_decision_owner,
            "Check IPS / IC authority",
            s.committee_date.isoformat(),
            f"{a.weight_pct:.2f}% exceeds {a.concentration_limit_pct:.2f}% concentration cap")
    if constraints:
        first = constraints[0]
        add(("liquidity", first.period),
            "Liquidity shortfall review",
            "Validate forecast and develop funding options; no movement instructed",
            "Treasury / CIO",
            "Human approval per local policy",
            first.period,
            f"Projected cash {_money(first.projected_cash, s.currency)} below floor {_money(s.liquidity_floor, s.currency)}")
    for item in watchlist:
        add(("manager_watch", item["manager"]),
            f"Manager watch: {item['manager']}",
            item["action"] or "Request further evidence",
            item["owner"],
            "Human review",
            item["due_date"],
            item["update"])
    for item in compliance:
        if item["materiality"] == "High":
            add(("compliance", item["exception_id"]),
                f"Compliance escalation: {item['exception_id']}",
                "Review and assign remediation; no automatic waiver",
                item["owner"],
                "Confirm authority with Compliance",
                item["due_date"],
                item["description"])
    return items


def generate_briefing(inputs: Inputs) -> str:
    s = inputs.settings
    allocation = allocations(inputs)
    liquidity = liquidity_outlook(inputs)
    compliance = open_exceptions(inputs)
    watchlist = manager_watchlist(inputs)
    breaches = [a for a in allocation if a.status == "BREACH"]
    concentration_breaches = [a for a in allocation if a.concentration_status == "BREACH"]
    constraints = [item for item in liquidity if item.status == "CONSTRAINT"]
    total = float(inputs.portfolio.market_value.sum())
    stress = liquidity_stress(inputs)
    decision_rows: list[list[object]] = [[item[f] for f in DECISION_FIELDS] for item in decision_items(inputs)]

    meta_verified = inputs.meta["verified"] is True
    data_warning = (
        "The source metadata claims verification; this software has **not** independently verified it."
        if meta_verified else "**UNVERIFIED INPUTS:** Source metadata does not certify these inputs. All findings require human validation."
    )
    if inputs.meta.get("dataset_type") == "synthetic_demo":
        data_warning = "**SYNTHETIC DEMONSTRATION ONLY.** Invented data; not investment advice or an operational control. " + data_warning
    reports = [
        "# Weekly Portfolio Monitoring Briefing",
        "",
        "**STATUS: DRAFT — requires authorized human review before distribution.**",
        "",
        f"**Institution:** {_cell(s.institution)}",
        f"**Reporting period:** {s.reporting_period_start.isoformat()} – {s.reporting_period_end.isoformat()}",
        f"**Data cutoff:** {s.data_cutoff.isoformat()}",
        f"**Investment committee:** {s.committee_date.isoformat()}",
        f"**Policy version (source metadata):** {_cell(inputs.meta.get('policy_version'))}",
        "",
        "> " + data_warning,
        "",
        "## 1. Executive summary",
        f"- **Portfolio market value (input values):** {_money(total, s.currency)}",
        "- **Net portfolio performance vs. benchmark:** Not calculated. A flow-aware, approved methodology and validated beginning-of-period values are required.",
        f"- **Asset allocation:** {len(breaches)} breach(es), {sum(a.status == 'WATCH' for a in allocation)} watch condition(s)",
        f"- **Asset-class concentration:** {len(concentration_breaches)} cap breach(es)",
        f"- **Liquidity:** {'Constraint' if constraints else 'No floor breach in supplied forecast'}; {_money(s.liquidity_floor, s.currency)} floor",
        f"- **Open compliance exceptions:** {len(compliance)} (including {sum(x['materiality'] == 'High' for x in compliance)} High)",
        f"- **Source-labelled closed compliance items:** {sum(inputs.compliance.status == 'Closed')} (closure not independently verified)",
        f"- **Manager watch-list items:** {len(watchlist)}",
        f"- **Items requiring human decisions / review:** {len(decision_rows)}",
        *_stress_summary(stress, s.currency),
        "",
        "## 2. Asset allocation",
        _table(
            ["Asset class", "Target", "Permitted range", "Current", "Drift", "Allocation", "Concentration cap", "Concentration", "Action"],
            [[a.asset_class, f"{a.target_pct:.2f}%", f"{a.min_pct:.2f}–{a.max_pct:.2f}%", f"{a.weight_pct:.2f}%", f"{a.drift_pp:+.2f} pp", a.status, f"{a.concentration_limit_pct:.2f}%", a.concentration_status, "Escalate for review" if a.status == "BREACH" or a.concentration_status == "BREACH" else ("Monitor" if a.status == "WATCH" else "None")] for a in allocation],
        ),
        "",
        "## 3. Performance and risk",
        "Reported asset-class returns are copied from inputs; excess return is the arithmetic difference in percentage points. "
        "**These values are not a verified portfolio time-weighted return or independently validated risk assessment.**",
        "**Not provided or not independently reconciled:** "
        + ("market or multi-asset portfolio stress tests (only the deterministic cash-flow stress in section 4 is computed)"
           if stress else "stress tests")
        + ", factor exposures, leverage, counterparty and currency exposures, full fee reconciliations and conflict-of-interest checks. No conclusion about these risks is made.",
        _table(
            ["Asset class", "Reported return", "Reported benchmark", "Excess return", "Risk metric", "Status"],
            [[r.asset_class, f"{r.period_return_pct:.2f}%", f"{r.benchmark_return_pct:.2f}%", f"{r.period_return_pct-r.benchmark_return_pct:+.2f} pp", "Not supplied", "Unverified"] for r in inputs.portfolio.itertuples(index=False)],
        ),
        "",
        "## 4. Liquidity outlook",
        "Projected cash begins at the supplied Cash asset-class market value. Inflows/outflows are forecasts, not confirmed settlements.",
        _table(
            ["Period", "Inflows", "Outflows", "Net flow", "Projected cash", "Status"],
            [[r.period, _money(r.inflows, s.currency), _money(r.outflows, s.currency), _money(r.net_flow, s.currency), _money(r.projected_cash, s.currency), r.status] for r in liquidity],
        ),
        *_stress_section(stress, s.currency, s.liquidity_floor),
        "",
        "## 5. Manager and operational updates",
        _table(
            ["Manager", "Status", "Material update", "Watch list", "Action / owner", "Due"],
            [[r.manager, r.status, r.update, r.watchlist, f"{r.action} / {r.owner}", r.due_date] for r in inputs.managers.itertuples(index=False)],
        ),
        "",
        "## 6. Compliance and risk exceptions",
        "Priority is based on the **provided** materiality labels (High → Medium → Low), then due date. Root causes are not inferred.",
        _table(
            ["ID / category", "Exception", "Policy / limit", "Observed", "Materiality", "Root cause", "Owner / due", "Source ref"],
            [[f"{r['exception_id']} / {r['category']}", r["description"], r["policy_limit"], r["observed_value"], r["materiality"], "Unknown", f"{r['owner']} / {r['due_date']}", r["source_ref"]] for r in compliance],
        ),
        "",
        "## 7. Decisions and human review required",
        _table(["Decision", "Recommended next step", "Owner", "Authority", "Deadline", "Rationale"], decision_rows),
        "",
        "**Execution boundary:** This tool never executes trades, transfers cash, terminates managers, approves exceptions, or grants any delegated authority.",
        "**Approval state:** DRAFT_UNAPPROVED. Neither electronic signatures nor approval records are managed by this program.",
        "",
        "## 8. Open items from prior week",
        "Not provided in the supplied data. **Do not interpret this as zero outstanding items.**",
        "",
        "## Data lineage and limitations",
        "- Read-only local inputs: `portfolio.csv`, `policy.csv`, `liquidity.csv`, `managers.csv`, `compliance.csv`, `meta.json`.",
        f"- Source data type: {_cell(inputs.meta.get('dataset_type'))}. Source verification flag: {_cell(inputs.meta.get('verified'))}.",
        f"- Performance method: {_cell(inputs.meta.get('performance_method'))}.",
        "- A required `data_manifest.json` records declared source, owner, timestamp, classification and expected SHA-256 of each input.",
        "- Allocation percentages use current provided values; no look-through holdings, FX conversion, derivatives, commitments, or leverage treatment.",
        "- This report does not assess legal compliance with institution-specific obligations and has not been independently reconciled to custodians.",
        "",
    ]
    return "\n".join(reports)
