"""Serialize a completed engine run into the CIO Control run-output contract (run_output.json).

This module only *reads* what the engine already computed: the validated inputs, the deterministic
rule results, the decision items of the briefing and the audit record written for the run.
It adds no financial logic. Where the engine produces no value (for example a severity for an
allocation breach), the field is ``null`` rather than invented.

Contract: ``contract/run_output.schema.json`` (version below). Validator: ``contract/validate_contract.py``.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .briefing import decision_items
from .formats import full as _money
from .i18n import catalogue
from .loader import Inputs
from .rules import (
    allocations,
    collect_exceptions,
    liquidity_outlook,
    manager_watchlist,
    open_exceptions,
    opening_position,
)
from .stress import liquidity_stress, starting_cash
from .validation import DATA_FILES, validate_manifest

CONTRACT_VERSION = "2.2.0"
ENGINE_NAME = "cio-portfolio-briefing-agent"

# What the engine's loader enforces before any rule runs. A run that reaches export passed all of them,
# because the loader fails closed (InputError -> no briefing, no export).
ENGINE_CHECKS = [catalogue("en")[f"engine.check{n}"] for n in range(1, 11)]


def utc_label(value: datetime) -> str:
    """Format an aware datetime as 'YYYY-MM-DD HH:MM UTC' (the contract's timestamp format)."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _slug(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", text.upper()).strip("-")


def _decision_for(decisions: list[dict[str, Any]], ref: tuple[str, str]) -> dict[str, Any] | None:
    return next((d for d in decisions if d["ref"] == ref), None)


def _audit_history(audit_dir: Path, current_id: str) -> list[dict[str, Any]]:
    """Every audit record in the folder, newest first. Records are read as written by ``audit.write_audit``."""
    runs = []
    for path in sorted(audit_dir.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            created = datetime.fromisoformat(record["created_at_utc"])
        except (OSError, ValueError, KeyError, TypeError):
            continue  # unreadable or foreign files are not presented as runs
        errors = record.get("errors") or []
        runs.append({
            "id": record["run_id"],
            "status": record["status"],
            "engine": f"v{record.get('rule_version', '?')}",
            "findings": int(record.get("exception_count", 0)),
            "approval": record.get("approval_status", "—"),
            "briefingHash": record.get("briefing_sha256") or "—",
            "manifest": (record.get("source_sha256") or {}).get("data_manifest.json", "—"),
            "artifact": f"audit/{path.name}",
            "started": utc_label(created),
            "errors": len(errors),
            **({"errorDetail": "; ".join(errors)} if errors else {}),
            "_sort": created.isoformat(),
        })
    runs.sort(key=lambda r: r["_sort"], reverse=True)
    for r in runs:
        r.pop("_sort")
    if not any(r["id"] == current_id for r in runs):
        raise ValueError(f"Audit record for run {current_id} not found in {audit_dir}")
    return runs



def _band_deviation(a) -> str:
    """Distance outside the permitted band first (what a committee acts on), then drift vs target."""
    if a.weight_pct > a.max_pct:
        edge = f"{a.weight_pct - a.max_pct:.2f} pp above max {a.max_pct:.2f}%"
    else:
        edge = f"{a.min_pct - a.weight_pct:.2f} pp below min {a.min_pct:.2f}%"
    return f"{edge} · {a.drift_pp:+.2f} pp vs target {a.target_pct:.2f}%"

def build_run_output(inputs: Inputs, *, data_dir: Path, audit_path: Path, briefing_path: Path) -> dict[str, Any]:
    s = inputs.settings
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    run_id = audit["run_id"]
    created = datetime.fromisoformat(audit["created_at_utc"])
    detected = utc_label(created)
    manifest = validate_manifest(data_dir, s)  # the engine's own check, re-run to read declared provenance
    hashes = audit["source_sha256"]
    alloc = allocations(inputs)
    liquidity = liquidity_outlook(inputs)
    opening = opening_position(inputs)
    decisions = decision_items(inputs)
    total_mv = float(inputs.portfolio.market_value.sum())
    mv = dict(zip(inputs.portfolio.asset_class, inputs.portfolio.market_value.astype(float)))

    # ---- findings: one record per entry of the audit's exception list, same order ----
    engine_exceptions = collect_exceptions(inputs)
    if engine_exceptions != audit["exceptions"]:
        raise ValueError("Recomputed exceptions differ from the audit record; refusing to export")
    by_asset = {a.asset_class: a for a in alloc}
    by_period = {item.period: item for item in liquidity}
    compliance_rows = {row["exception_id"]: row for row in open_exceptions(inputs)}
    manager_rows = {row["manager"]: row for row in manager_watchlist(inputs)}

    def record(**fields: Any) -> dict[str, Any]:
        fields.setdefault("status", "OPEN")
        fields["detected"] = detected
        fields["trail"] = [{"state": "DETECTED", "ts": detected,
                            "note": f"Evaluated by {fields['facts']['evaluated_by']} in run {run_id}."}]
        fields["facts"]["run"] = run_id
        return fields

    exceptions: list[dict[str, Any]] = []
    links: dict[tuple[str, str], str] = {}
    for item in engine_exceptions:
        kind = item["type"]
        if kind == "allocation_or_concentration":
            a = by_asset[str(item["asset_class"])]
            if a.status == "BREACH":
                ref = ("allocation", a.asset_class)
                d = _decision_for(decisions, ref)
                eid = f"ALLOC-{_slug(a.asset_class)}"
                exceptions.append(record(
                    id=eid, title=f"{a.asset_class} allocation outside permitted range", category="Allocation",
                    severity=None, materiality=None, owner=s.allocation_decision_owner,
                    rule="allocation_band", ruleRef="BREACH: current weight outside [min_pct, max_pct] (docs/data-contract.md)",
                    observed=f"{a.weight_pct:.2f}%", permitted=f"{a.min_pct:.2f}% – {a.max_pct:.2f}%",
                    deviation=_band_deviation(a),
                    source="portfolio.csv / policy.csv",
                    risk=d["rationale"] if d else f"{a.weight_pct:.2f}% against {a.min_pct:.2f}–{a.max_pct:.2f}% range",
                    action=d["next_step"] if d else None,
                    timeline={"detected": detected, "reviewDue": d["deadline"] if d else None},
                    facts={"evaluated_by": "cio_agent.rules.allocations", "input_rows": f"asset_class = {a.asset_class}",
                           "weight_pct": round(a.weight_pct, 6), "min_pct": a.min_pct, "max_pct": a.max_pct,
                           "target_pct": a.target_pct, "drift_pp": round(a.drift_pp, 6)},
                ))
                links[ref] = eid
            if a.concentration_status == "BREACH":
                ref = ("concentration", a.asset_class)
                d = _decision_for(decisions, ref)
                eid = f"CONC-{_slug(a.asset_class)}"
                exceptions.append(record(
                    id=eid, title=f"{a.asset_class} above asset-class concentration cap", category="Concentration",
                    severity=None, materiality=None, owner=s.allocation_decision_owner,
                    rule="concentration_cap", ruleRef="CONCENTRATION BREACH: weight above max_asset_class_concentration_pct",
                    observed=f"{a.weight_pct:.2f}%", permitted=f"≤ {a.concentration_limit_pct:.2f}%",
                    deviation=f"{a.weight_pct - a.concentration_limit_pct:+.2f} pp vs cap",
                    source="portfolio.csv",
                    risk=d["rationale"] if d else f"{a.weight_pct:.2f}% exceeds {a.concentration_limit_pct:.2f}% cap",
                    action=d["next_step"] if d else None,
                    timeline={"detected": detected, "reviewDue": d["deadline"] if d else None},
                    facts={"evaluated_by": "cio_agent.rules.allocations", "input_rows": f"asset_class = {a.asset_class}",
                           "weight_pct": round(a.weight_pct, 6), "cap_pct": a.concentration_limit_pct},
                ))
                links[ref] = eid
        elif kind == "liquidity_opening":
            ref = ("liquidity", "opening")
            d = _decision_for(decisions, ref)
            eid = "LIQ-OPENING"
            exceptions.append(record(
                id=eid, title=f"Cash below floor at the data cutoff ({opening.as_of})", category="Liquidity",
                severity=None, materiality=None, owner=d["owner"] if d else "Treasury / CIO",
                rule="liquidity_floor", ruleRef="CONSTRAINT: cash at the data cutoff below monitoring.liquidity_floor",
                observed=_money(opening.cash, s.currency), permitted=f"≥ {_money(s.liquidity_floor, s.currency)}",
                deviation=f"{_money(opening.cash - s.liquidity_floor, s.currency)} vs floor",
                source="portfolio.csv",
                risk=d["rationale"] if d else
                f"Cash {_money(opening.cash, s.currency)} below floor {_money(s.liquidity_floor, s.currency)} at the data cutoff",
                action=d["next_step"] if d else None,
                timeline={"detected": detected, "reviewDue": d["deadline"] if d else None},
                facts={"evaluated_by": "cio_agent.rules.opening_position", "input_rows": f"asset_class = {s.cash_asset_class}",
                       "opening_cash": opening.cash, "floor": s.liquidity_floor, "shortfall": opening.shortfall},
            ))
            links[ref] = eid
        elif kind == "liquidity":
            p = by_period[str(item["period"])]
            ref = ("liquidity", p.period)
            d = _decision_for(decisions, ref)
            eid = f"LIQ-{p.period}"
            exceptions.append(record(
                id=eid, title=f"Projected cash below floor on {p.period}", category="Liquidity",
                severity=None, materiality=None, owner=d["owner"] if d else "Treasury / CIO",
                rule="liquidity_floor", ruleRef="CONSTRAINT: cumulative projected cash below monitoring.liquidity_floor",
                observed=_money(p.projected_cash, s.currency), permitted=f"≥ {_money(s.liquidity_floor, s.currency)}",
                deviation=f"{_money(p.projected_cash - s.liquidity_floor, s.currency)} vs floor",
                source="liquidity.csv / portfolio.csv",
                risk=d["rationale"] if d else
                f"Projected cash {_money(p.projected_cash, s.currency)} below floor {_money(s.liquidity_floor, s.currency)}",
                action=d["next_step"] if d else None,
                timeline={"detected": detected, "reviewDue": d["deadline"] if d else None},
                facts={"evaluated_by": "cio_agent.rules.liquidity_outlook", "input_rows": f"period = {p.period}",
                       "projected_cash": p.projected_cash, "floor": s.liquidity_floor, "net_flow": p.net_flow},
            ))
            links[ref] = eid
        elif kind == "compliance":
            row = compliance_rows[str(item["id"])]
            ref = ("compliance", row["exception_id"])
            d = _decision_for(decisions, ref)
            eid = row["exception_id"]
            exceptions.append(record(
                id=eid, title=row["description"], category="Compliance",
                severity=row["materiality"].upper(), materiality=row["materiality"].upper(), owner=row["owner"],
                rule="compliance_register", ruleRef=f"Source register entry {row['source_ref']} ({row['category']})",
                observed=row["observed_value"], permitted=row["policy_limit"], deviation="—",
                source="compliance.csv", risk=row["description"],
                action=d["next_step"] if d else None,
                timeline={"detected": detected, "reviewDue": row["due_date"]},
                facts={"evaluated_by": "cio_agent.rules.open_exceptions", "input_rows": f"exception_id = {eid}",
                       "category": row["category"], "source_ref": row["source_ref"], "materiality_provided": row["materiality"]},
            ))
            links[ref] = eid
        elif kind == "manager_watch":
            row = manager_rows[str(item["manager"])]
            ref = ("manager_watch", row["manager"])
            d = _decision_for(decisions, ref)
            eid = f"MGR-{_slug(row['manager'])}"
            exceptions.append(record(
                id=eid, title=f"{row['manager']} on manager watch list", category="Manager Oversight",
                severity=None, materiality=None, owner=row["owner"],
                rule="manager_watchlist", ruleRef="managers.csv watchlist = yes",
                observed=f"Watch list · {row['status']}", permitted="Not on watch list", deviation="—",
                source="managers.csv", risk=row["update"],
                action=d["next_step"] if d else (row["action"] or None),
                timeline={"detected": detected, "reviewDue": row["due_date"]},
                facts={"evaluated_by": "cio_agent.rules.manager_watchlist", "input_rows": f"manager = {row['manager']}",
                       "asset_class": row["asset_class"]},
            ))
            links[ref] = eid
        else:  # an exception type this exporter does not know must not be dropped silently
            raise ValueError(f"Unknown engine exception type: {kind}")

    review_queue = []
    for i, d in enumerate(decisions, start=1):
        linked = links.get(d["ref"])
        if linked is None:
            raise ValueError(f"Decision item {d['decision']} has no matching exception")
        review_queue.append({"id": f"RE-{i:02d}", "item": d["decision"], "nextStep": d["next_step"], "owner": d["owner"],
                             "authority": d["authority"], "due": d["deadline"], "rationale": d["rationale"],
                             "linked": linked, "state": "PROPOSED"})

    inputs_out = []
    for filename in DATA_FILES:
        rec = manifest.files[filename]
        if rec.as_of_basis == "NOT_DECLARED":  # C-1: refused by validate_manifest; never exported as dated at receipt
            raise ValueError(f"{filename}: date not declared: this review cannot be cleared")
        age_h = (s.data_cutoff - rec.as_of).total_seconds() / 3600
        inputs_out.append({
            "file": filename, "kind": filename.split(".")[0], "source": rec.source, "owner": rec.owner,
            "asOf": utc_label(rec.as_of), "freshness": f"{age_h:g}h", "classification": rec.classification,
            "schema": "VALID", "status": "VERIFIED", "sha256": hashes[filename], "sha256Verified": rec.sha256 == hashes[filename],
        })

    runs = _audit_history(audit_path.parent, run_id)
    current = next(r for r in runs if r["id"] == run_id)
    current.update({"period": f"{s.reporting_period_start.isoformat()} to {s.reporting_period_end.isoformat()}",
                    "dataset": manifest.dataset_id, "reviewItems": len(review_queue), "artifact": briefing_path.name})

    return {
        "contractVersion": CONTRACT_VERSION,
        "reporting": {
            "institution": s.institution,
            "period": f"{s.reporting_period_start.isoformat()} to {s.reporting_period_end.isoformat()}",
            "asOf": s.reporting_period_end.isoformat(),
            "cutoff": utc_label(s.data_cutoff),
            "cutoffLocal": s.data_cutoff.isoformat(),
            "committeeDate": s.committee_date.isoformat(),
            "currency": s.currency,
            "language": s.language,
            **({"place": s.place} if s.place else {}),
            "engineVersion": f"{ENGINE_NAME} v{__version__}",
            "runId": run_id,
            "datasetId": manifest.dataset_id,
            "datasetType": inputs.meta.get("dataset_type"),
            "policyVersion": inputs.meta.get("policy_version"),
            "sourceVerifiedClaim": inputs.meta.get("verified") is True,
            "totalMarketValue": total_mv,
        },
        "validationPolicy": {
            "freshnessMaxH": s.max_valuation_age_days * 24,
            # Every input is age-checked. An undated input stops the run before export (C-1); the validators refuse
            # any selector other than an absent one or "all" (D2, as corrected by A-E1R).
            "freshnessAppliesTo": "all",
            "freshnessSource": "config monitoring.max_valuation_age_days",
            "allocationWatchBufferPp": s.allocation_watch_buffer_pp,
            "liquidityFloor": s.liquidity_floor,
            "concentrationCapPct": s.max_asset_class_concentration_pct,
            "engineChecks": ENGINE_CHECKS,
        },
        "policy": [{"asset": a.asset_class, "target": a.target_pct, "current": round(a.weight_pct, 6), "min": a.min_pct,
                    "max": a.max_pct, "drift": round(a.drift_pp, 6), "status": a.status,
                    "concentrationStatus": a.concentration_status, "marketValue": mv[a.asset_class]} for a in alloc],
        "concentration": [{"limit": "Asset-class concentration cap", "rule": "concentration_cap", "observed": round(a.weight_pct, 6),
                           "limitPct": a.concentration_limit_pct, "status": "breach" if a.concentration_status == "BREACH" else "within",
                           "holder": a.asset_class} for a in alloc],
        "liquidity": [{"period": p.period, "inflows": p.inflows, "outflows": p.outflows, "netFlow": p.net_flow,
                       "projectedCash": p.projected_cash, "floor": s.liquidity_floor, "status": p.status,
                       "note": str(note)} for p, note in zip(liquidity, inputs.liquidity.sort_values("period").notes)],
        "liquidityOpening": {"asOf": opening.as_of, "cash": opening.cash, "floor": opening.floor, "status": opening.status,
                             "shortfall": opening.shortfall, "assetClass": s.cash_asset_class},
        "liquidityStress": [{
            "name": r.scenario.name, "description": r.scenario.description,
            "outflowMultiplier": r.scenario.outflow_multiplier, "inflowHaircutPct": r.scenario.inflow_haircut_pct,
            "startingCash": starting_cash(inputs),
            "path": [{"period": st.period, "inflows": st.inflows, "outflows": st.outflows, "netFlow": st.net_flow,
                      "projectedCash": st.projected_cash, "status": st.status} for st in r.path],
            "lowestCash": r.lowest_cash, "lowestPeriod": r.lowest_period, "firstBreach": r.first_breach,
            "fundingGap": r.funding_gap,
        } for r in liquidity_stress(inputs)],
        "exceptions": exceptions,
        "reviewQueue": review_queue,
        "inputs": inputs_out,
        "manifest": {"fullHash": hashes["data_manifest.json"], "inputsHashed": len(DATA_FILES),
                     "verified": sum(1 for i in inputs_out if i["sha256Verified"]), "generated": detected,
                     "datasetId": manifest.dataset_id},
        "runs": runs,
        "artifacts": {"briefing": briefing_path.name, "briefingSha256": audit["briefing_sha256"],
                      "audit": f"audit/{audit_path.name}"},
    }


def write_run_output(path: Path, *, inputs: Inputs, audit_path: Path, briefing_path: Path, data_dir: Path) -> Path:
    payload = build_run_output(inputs, data_dir=data_dir, audit_path=audit_path, briefing_path=briefing_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".run_output.", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as stream:  # write then rename: no half-written export
        json.dump(payload, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    os.replace(tmp, path)
    return path
