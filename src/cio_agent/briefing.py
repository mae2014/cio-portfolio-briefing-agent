"""Render a reviewable Markdown briefing from validated, deterministic results."""

from __future__ import annotations

from . import formats as f
from .i18n import key_of, scenario, tr, trn
from .loader import Inputs
from .rules import allocations, liquidity_outlook, manager_watchlist, open_exceptions, opening_position
from .stress import liquidity_stress


def _cell(value: object) -> str:
    text = str(value) if value is not None and str(value).strip() else "—"
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _table(headers: list[str], rows: list[list[object]], none: str) -> str:
    top = "| " + " | ".join(_cell(head) for head in headers) + " |"
    separator = "| " + " | ".join("---" for _ in headers) + " |"
    values = ["| " + " | ".join(_cell(value) for value in row) + " |" for row in rows]
    if not values:
        values = ["| " + " | ".join([none] + ["—"] * (len(headers) - 1)) + " |"]
    return "\n".join([top, separator, *values])


DECISION_FIELDS = ("decision", "next_step", "owner", "authority", "deadline", "rationale")


def decision_items(inputs: Inputs) -> list[dict[str, object]]:
    """Items requiring a human decision, in briefing order. Their texts belong to the run record, which is not displayed.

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
    opening = opening_position(inputs)
    items: list[dict[str, object]] = []

    def add(ref: tuple[str, str], *values: object) -> None:
        items.append({**dict(zip(DECISION_FIELDS, values)), "ref": ref})

    for a in breaches:
        add(("allocation", a.asset_class),
            f"Review policy breach: {a.asset_class}",
            "Assess options. The system does not authorise any trade.",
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
    if opening.status == "CONSTRAINT":      # the floor is already breached at the data cutoff
        add(("liquidity", "opening"),
            "Liquidity shortfall review",
            "Validate forecast and develop funding options; no movement instructed",
            "Treasury / CIO",
            "Human approval per local policy",
            s.committee_date.isoformat(),
            f"Cash {f.full(opening.cash, s.currency)} below floor {f.full(s.liquidity_floor, s.currency)} at the data cutoff")
    elif constraints:
        first = constraints[0]
        add(("liquidity", first.period),
            "Liquidity shortfall review",
            "Validate forecast and develop funding options; no movement instructed",
            "Treasury / CIO",
            "Human approval per local policy",
            first.period,
            f"Projected cash {f.full(first.projected_cash, s.currency)} below floor {f.full(s.liquidity_floor, s.currency)}")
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


def _steps(kind: str) -> str | None:
    return {"allocation": "Assess the options.", "concentration": "Review the exposure and the limits that apply.",
            "liquidity": "Validate the forecast and prepare funding options.", "compliance": "Assign an owner and a remediation plan."}.get(kind)


def generate_briefing(inputs: Inputs) -> str:
    """The committee briefing, in the language of the review. Texts from the files are quoted in labelled fields."""
    s = inputs.settings
    lang, cur = s.language, s.currency
    floor = s.liquidity_floor
    allocation = allocations(inputs)
    liquidity = liquidity_outlook(inputs)
    compliance = open_exceptions(inputs)
    watchlist = manager_watchlist(inputs)
    breaches = [a for a in allocation if a.status == "BREACH"]
    above_cap = [a for a in allocation if a.concentration_status == "BREACH"]
    constraints = [item for item in liquidity if item.status == "CONSTRAINT"]
    opening = opening_position(inputs)
    total = float(inputs.portfolio.market_value.sum())
    stress = liquidity_stress(inputs)
    decisions = decision_items(inputs)
    limits = [x for a in allocation for x in (a.min_pct, a.max_pct)] + [s.max_asset_class_concentration_pct]

    def _(english: str, **params: object) -> str:
        return tr(lang, key_of(english), **params)

    def amount(value: float) -> str:
        return f.money(value, cur, lang, floor)

    def pct(value: float) -> str:
        return f.pct(value, lang, limits, table=True)

    def quote(value: object) -> str:
        text = "" if value is None else str(value).strip()
        return (f"“{text}”" if lang == "en" else f"«\u00a0{text}\u00a0»") if text else "—"

    def owner(value: str, kind: str = "") -> str:
        return _("Treasury, CIO") if kind == "liquidity" else _("Investment Committee") if value == "Investment Committee" else value

    def subject(d: dict) -> str:
        kind, key = d["ref"]
        if kind == "allocation":
            return _("Policy breach: {asset}", asset=key)
        if kind == "concentration":
            return _("Concentration cap: {asset}", asset=key)
        if kind == "liquidity":
            return _("Cash shortfall to review")
        if kind == "manager_watch":
            return _("Manager on watch list")
        return _("Compliance item, {materiality} materiality", materiality=_("high"))

    def authority(kind: str) -> str:
        return _({"allocation": "Investment policy, committee", "concentration": "Investment policy, committee", "liquidity": "Local policy",
                  "manager_watch": "Manager oversight", "compliance": "Compliance"}[kind])

    def from_file(d: dict) -> str:
        kind, key = d["ref"]
        if kind == "manager_watch":
            row = next(r for r in watchlist if r["manager"] == key)
            return f"{_('Manager')} {quote(row['manager'])}; {_('Note from file')} {quote(row['update'])}; {_('Next step from file')} {quote(row['action'])}"
        if kind == "compliance":
            return f"{_('Description from file')} {quote(d['rationale'])}"
        return "—"

    state = {"BREACH": _("Breach"), "WATCH": _("Watch"), "OK": _("Within range")}
    materiality = {"High": _("High"), "Medium": _("Medium"), "Low": _("Low")}
    flows = f.Column([opening.cash, *(v for r in liquidity for v in (r.inflows, r.outflows, r.net_flow, r.projected_cash))], cur, lang, floor)
    summary = [tr(lang, "brief.value", x=amount(total)),
               tr(lang, "brief.allocation", a=trn(lang, "brief.breaches", len(breaches)), b=trn(lang, "brief.watch", sum(a.status == "WATCH" for a in allocation)))]
    if breaches:
        summary.append(tr(lang, "brief.to_review", names=", ".join(_cell(a.asset_class) for a in breaches)))
    summary.append(tr(lang, "brief.concentration", a=trn(lang, "brief.breaches", len(above_cap))))
    low_cash, low_day = min([(opening.cash, opening.as_of), *((r.projected_cash, r.period) for r in liquidity)])
    summary.append(tr(lang, "brief.cash_below", x=amount(low_cash), date=f.day_year(low_day, lang), floor=f.money(floor, cur, lang))
                   if constraints or opening.status == "CONSTRAINT" else tr(lang, "brief.cash_above", floor=f.money(floor, cur, lang)))
    if stress:
        worst = min(stress, key=lambda r: (r.lowest_cash, r.scenario.name))
        summary.append(tr(lang, "brief.stress", name=_cell(scenario(worst.scenario.name, lang)), x=amount(worst.lowest_cash), date=f.day_year(worst.lowest_period, lang)))
    summary += [tr(lang, "brief.compliance", a=f.count(len(compliance), lang), b=f.count(sum(x["materiality"] == "High" for x in compliance), lang)),
                tr(lang, "brief.managers", n=f.count(len(watchlist), lang)), tr(lang, "brief.decisions", n=f.count(len(decisions), lang))]
    shock = f.Column([v for r in stress for v in (r.lowest_cash, r.funding_gap)], cur, lang, floor)
    h = [tr(lang, f"brief.s{n}") for n in range(1, 9)]
    sample = [tr(lang, "limits.sample")] if inputs.meta.get("dataset_type") == "synthetic_demo" else []
    out = [
        f"# {tr(lang, 'brief.title')}", "",
        f"**{_('Status')}:** {_('Draft')}", "",
        # Contract 3.0, section 3.4: an undated input leaves the review marked, with its codes; no exposure amount is
        # given, and the 2.2 facts below (weights, limits, market values) stay (section 4.2, O-3).
        *([f"> **BLOCKED_DATA_QUALITY** · INPUT_DATE_UNKNOWN · {tr(lang, 'md.withheld')}", ""] if inputs.undated else []),
        f"**{_('Institution')}:** {_cell(s.institution)}",
        f"**{tr(lang, 'ui.reporting_period_period', period=f.period(s.reporting_period_start, s.reporting_period_end, lang))}**",
        f"**{tr(lang, 'ui.data_cutoff_date', date=f'{f.day_year(s.data_cutoff, lang)}, {f.time_of(s.data_cutoff, s.place)}')}**",
        f"**{tr(lang, 'ui.committee_of_date', date=f.day_year(s.committee_date, lang))}**",
        *([f"**{_('Policy version')}:** {quote(inputs.meta['policy_version'])}"] if inputs.meta.get("policy_version") else []),
        *(["", "> " + sample[0]] if sample else []), "",
        f"## 1. {h[0]}", *[f"- {x}" for x in summary], "",
        f"## 2. {h[1]}",
        _table([_("Asset class"), _("Target"), _("Range"), _("Current"), _("Drift"), _("Status"), tr(lang, "md.cap"), _("Concentration")],
               [[a.asset_class, pct(a.target_pct), f.span(a.min_pct, a.max_pct, lang), pct(a.weight_pct), f.points(a.drift_pp, lang), state[a.status],
                 f.plain(a.concentration_limit_pct, lang) + f.NBSP + "%", _("Breach") if a.concentration_status == "BREACH" else _("Below the cap")] for a in allocation], _("None")), "",
        f"## 3. {h[2]}",
        _table([_("Asset class"), tr(lang, "md.return"), tr(lang, "md.benchmark"), tr(lang, "md.excess")],
               [[r.asset_class, f.pct(r.period_return_pct, lang, table=True), f.pct(r.benchmark_return_pct, lang, table=True),
                 f.points(r.period_return_pct - r.benchmark_return_pct, lang)] for r in inputs.portfolio.itertuples(index=False)], _("None")), "",
        f"## 4. {h[3]}",
        tr(lang, "brief.liquidity", floor=f.money(floor, cur, lang)), "",
        _table([_("Date"), *(f"{x} ({flows.header})" for x in (_("Inflows"), _("Outflows"), tr(lang, "md.net"), _("Projected cash"))), _("Status"), _("Note from file")],
               [[_("Start, at the data cutoff"), "—", "—", "—", flows.cell(opening.cash),
                 _("Below cash floor") if opening.status == "CONSTRAINT" else _("Above cash floor"), "—"]]
               + [[f.day_table(r.period, lang), flows.cell(r.inflows), flows.cell(r.outflows), flows.cell(r.net_flow, plus=True), flows.cell(r.projected_cash),
                 _("Below cash floor") if r.status == "CONSTRAINT" else _("Above cash floor"), quote(n)]
                for r, n in zip(liquidity, inputs.liquidity.sort_values("period").notes)], _("None")), "",
        *([tr(lang, "brief.scenarios"), "",
           _table([_("Stress scenario"), _("Outflows"), _("Inflows"), f"{_('Lowest cash')} ({shock.header})", _("Date"), _("First breach"), f"{_('Gap to cash floor')} ({shock.header})"],
                  [[scenario(r.scenario.name, lang), "×" + f.plain(r.scenario.outflow_multiplier, lang), f.plain(-r.scenario.inflow_haircut_pct, lang) + f.NBSP + "%",
                    shock.cell(r.lowest_cash), f.day_table(r.lowest_period, lang), f.day_table(r.first_breach, lang) if r.first_breach else _("None"),
                    shock.cell(r.funding_gap)] for r in stress], _("None")), ""] if stress else []),
        f"## 5. {h[4]}",
        _table([_("Manager"), _("Status from file"), _("Note from file"), _("Next step from file"), _("Owner"), _("Due")],
               [[r["manager"], quote(r["status"]), quote(r["update"]), quote(r["action"]), r["owner"], f.day_table(r["due_date"], lang)] for r in watchlist], _("None")), "",
        f"## 6. {h[5]}",
        _table([_("Finding"), _("Description from file"), _("Limit, from file"), _("Observed, from file"), _("Materiality"), _("Owner"), _("Due"), tr(lang, "md.reference")],
               [[r["exception_id"], quote(r["description"]), quote(r["policy_limit"]), quote(r["observed_value"]), materiality[r["materiality"]], r["owner"],
                 f.day_table(r["due_date"], lang), quote(r["source_ref"])] for r in compliance], _("None")),
        tr(lang, "md.closed", n=f.count(int((inputs.compliance.status == "Closed").sum()), lang)), "",
        f"## 7. {h[6]}",
        _table([_("Decision request"), _("Next step"), _("Owner"), _("Authority"), _("Due"), tr(lang, "md.from_file")],
               [[subject(d), _(_steps(d["ref"][0])) if _steps(d["ref"][0]) else "—", owner(str(d["owner"]), d["ref"][0]), authority(d["ref"][0]),
                 f.day_table(str(d["deadline"]), lang), from_file(d)] for d in decisions], _("None")), "",
        f"## 8. {h[7]}",
        *[f"- {tr(lang, 'limits.' + k)}" for k in ("support", "performance", "stress_cash" if stress else "stress_none", "lookthrough", "exposures", "prior", "values", "legal")],
        *([f"- {tr(lang, 'md.verified_claim')}"] if inputs.meta["verified"] is True else []),
        *([f"- {tr(lang, 'md.method', x=_cell(inputs.meta['performance_method']))}"] if inputs.meta.get("performance_method") else []),
        f"- {tr(lang, 'md.source', list=', '.join(f'`{n}`' for n in ('portfolio.csv', 'policy.csv', 'liquidity.csv', 'managers.csv', 'compliance.csv', 'meta.json')))}",
        "",
    ]
    return "\n".join(out)
