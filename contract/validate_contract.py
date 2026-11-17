#!/usr/bin/env python3
"""Validate a CIO Control run output (run_output.json) against the shared contract, version 2.

The contract follows what the engine (src/cio_agent) actually computes. This validator is the
*second* line of checks: the engine's loader is the first, and it fails closed before any export.
The same rule IDs are implemented in frontend/index.html so both sides reach the same verdict.

  1. Structure  - required fields, types and nullable fields (see run_output.schema.json)
  2. Invariants - financial and referential rules; errors reject the file (C01-C14), warnings do not (W01-W06)
  3. Inputs     - age recomputed from timestamps (cutoff - as_of) against the run's own validationPolicy

Two separate outcomes, never merged:
  contract_accepted     structurally valid and internally consistent -> usable for inspection
  data_quality_cleared  every input also passes the freshness / schema / hash checks -> the draft may be
                        presented for review (it remains DRAFT_UNAPPROVED; approval is a human act)

States and exit codes:
  0  DATA_QUALITY_CLEARED   contract accepted and inputs cleared
  3  BLOCKED_DATA_QUALITY   contract accepted, inputs failing: inspect only, never present as verified
  1  REJECTED               contract violated
  2  UNREADABLE             file missing or not JSON
  --inspect turns exit 3 into 0, for steps that only need a loadable file.

Limits, stated plainly:
  - Input age is recomputed here. The schema flag and the SHA-256 match are the engine's findings, read from the file.
  - A passing result does NOT prove the engine produced the file (provenance is not attested).

Standard library only. Usage:
  python contract/validate_contract.py output/run_output.json [--report output/validation_report.json] [--inspect]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

CONTRACT_VERSION = "2.1.0"

SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
EXC_STATUS = ["OPEN", "INVESTIGATING", "ACKNOWLEDGED", "RESOLVED", "CLOSED"]
RUN_STATUS = ["DRAFT_CREATED", "VALIDATED_ONLY", "BLOCKED_DATA_QUALITY"]
ALLOC_STATUS = ["OK", "WATCH", "BREACH"]
LIQ_STATUS = ["OK", "CONSTRAINT"]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class Num:  # marker for "int or float, not bool"
    pass


STR, OBJ, ARR, BOOL = str, dict, list, bool
NUM = Num
OPT = "optional"  # field may be absent
NUL = "nullable"  # field must be present, value may be null

SHAPE: dict[str, tuple[type, dict[str, Any]]] = {
    "reporting": (OBJ, {"period": STR, "asOf": STR, "cutoff": STR, "engineVersion": STR, "runId": STR, "currency": STR,
                      "committeeDate": STR, "institution": (STR, OPT), "datasetId": (STR, OPT), "policyVersion": (STR, NUL),
                      "sourceVerifiedClaim": (BOOL, OPT), "totalMarketValue": (NUM, OPT)}),
    "validationPolicy": (OBJ, {"freshnessMaxH": NUM, "freshnessAppliesTo": (STR, OPT), "allocationWatchBufferPp": NUM,
                             "liquidityFloor": NUM, "concentrationCapPct": NUM, "engineChecks": (ARR, OPT)}),
    "policy": (ARR, {"asset": STR, "target": NUM, "current": NUM, "min": NUM, "max": NUM, "drift": NUM, "status": STR,
                   "concentrationStatus": STR, "marketValue": (NUM, OPT)}),
    "concentration": (ARR, {"limit": STR, "rule": STR, "observed": NUM, "limitPct": NUM, "status": STR, "holder": STR}),
    "liquidity": (ARR, {"period": STR, "inflows": NUM, "outflows": NUM, "netFlow": NUM, "projectedCash": NUM, "floor": NUM,
                      "status": STR, "note": (STR, OPT)}),
    "exceptions": (ARR, {"id": STR, "title": STR, "category": STR, "severity": (STR, NUL), "materiality": (STR, NUL), "status": STR,
                       "owner": STR, "rule": STR, "ruleRef": STR, "observed": STR, "permitted": STR, "deviation": STR,
                       "detected": STR, "source": STR, "risk": STR, "action": (STR, NUL), "timeline": OBJ, "trail": ARR,
                       "facts": OBJ}),
    "reviewQueue": (ARR, {"id": STR, "item": STR, "owner": STR, "authority": STR, "due": STR, "linked": STR, "state": STR,
                        "nextStep": (STR, OPT), "rationale": (STR, OPT)}),
    "inputs": (ARR, {"file": STR, "source": STR, "owner": STR, "asOf": STR, "freshness": STR, "schema": STR,
                   "classification": STR, "status": STR, "sha256": STR, "sha256Verified": BOOL, "kind": (STR, OPT),
                   "completeness": (STR, OPT)}),
    "manifest": (OBJ, {"fullHash": STR, "inputsHashed": NUM, "verified": NUM, "generated": STR}),
    "runs": (ARR, {"id": STR, "status": STR, "engine": STR, "findings": NUM, "approval": STR, "briefingHash": STR,
                 "started": STR, "errors": NUM, "period": (STR, OPT), "dataset": (STR, OPT), "reviewItems": (NUM, OPT),
                 "manifest": (STR, OPT), "artifact": (STR, OPT), "errorDetail": (STR, OPT)}),
}

SHAPE["liquidityStress"] = (ARR, {"name": STR, "outflowMultiplier": NUM, "inflowHaircutPct": NUM, "startingCash": NUM, "path": ARR,
                                "lowestCash": NUM, "lowestPeriod": STR, "firstBreach": (STR, NUL), "fundingGap": NUM,
                                "description": (STR, OPT)})
OPTIONAL_BLOCKS = {"liquidityStress"}  # added in 2.1; absent in 2.0 files and when no scenario is configured

TS_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?\s*(?:UTC|Z)$")


def parse_ts(value: Any) -> datetime | None:
    m = TS_RE.match(str(value))
    if not m:
        return None
    try:
        y, mo, d, h, mi, sec = (int(x or 0) for x in m.groups())
        return datetime(y, mo, d, h, mi, sec, tzinfo=timezone.utc)
    except ValueError:
        return None


def hours_of(declared: str) -> float | None:
    m = re.match(r"^([\d.]+)\s*([hd])$", str(declared))
    return float(m.group(1)) * (24 if m.group(2) == "d" else 1) if m else None


def is_type(v: Any, t: Any) -> bool:
    if t is Num:
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t is int:
        return isinstance(v, int) and not isinstance(v, bool)
    return isinstance(v, t)


def check_structure(d: Any) -> list[dict[str, str]]:
    errs: list[dict[str, str]] = []
    if not isinstance(d, dict):
        return [{"path": "$", "message": "Top level must be a JSON object"}]
    if d.get("contractVersion", "").split(".")[0] != CONTRACT_VERSION.split(".")[0]:
        errs.append({"path": "contractVersion", "message": f"Expected major version {CONTRACT_VERSION.split('.')[0]}, "
                                                           f"got {d.get('contractVersion')!r}"})
    for key, (kind, fields) in SHAPE.items():
        v = d.get(key)
        if key in OPTIONAL_BLOCKS and v is None:
            continue
        if not is_type(v, kind):
            errs.append({"path": key, "message": f"Expected {'array' if kind is ARR else 'object'}"})
            continue
        rows = v if kind is ARR else [v]
        for i, row in enumerate(rows):
            at = f"{key}[{i}]" if kind is ARR else key
            if not isinstance(row, dict):
                errs.append({"path": at, "message": "Expected object"})
                continue
            for f, spec in fields.items():
                t, mode = spec if isinstance(spec, tuple) else (spec, None)
                if f not in row:
                    if mode != OPT:
                        errs.append({"path": f"{at}.{f}", "message": "Missing"})
                    continue
                if row[f] is None and mode == NUL:
                    continue
                if not is_type(row[f], t):
                    errs.append({"path": f"{at}.{f}", "message": f"Wrong type ({type(row[f]).__name__})"})
    for i, e in enumerate(d.get("exceptions") or []):
        if isinstance(e, dict) and isinstance(e.get("facts"), dict) and not isinstance(e["facts"].get("run"), str):
            errs.append({"path": f"exceptions[{i}].facts.run", "message": "Expected string"})
    for key in ("runs", "policy", "liquidity", "inputs"):
        if isinstance(d.get(key), list) and not d[key]:
            errs.append({"path": key, "message": "At least one entry is required"})
    return errs


def check_inputs(d: dict) -> list[dict[str, Any]]:
    vp = d["validationPolicy"]
    ref = parse_ts(d["reporting"]["cutoff"])
    applies_to = vp.get("freshnessAppliesTo", "all")
    out = []
    for i in d["inputs"]:
        t = parse_ts(i["asOf"])
        age, issue = None, None
        if ref is None:
            issue = "reporting cutoff timestamp is unreadable"
        elif t is None:
            issue = "as-of timestamp is unreadable"
        elif t > ref:
            issue = "as-of timestamp is later than the data cutoff"
        else:
            age = (ref - t).total_seconds() / 3600
        declared = hours_of(i["freshness"])
        applies = applies_to == "all" or i.get("kind") in (applies_to if isinstance(applies_to, list) else [])
        fresh = "FAIL" if issue else ("EXEMPT" if not applies else ("PASS" if age <= vp["freshnessMaxH"] else "FAIL"))
        if "completeness" in i:
            try:
                pct = float(str(i["completeness"]).rstrip("%"))
            except ValueError:
                pct = -1.0
            complete = "PASS" if pct >= 100 else "FAIL"
        else:
            pct, complete = None, "NOT_MEASURED"  # the engine fails closed on missing values instead of measuring %
        schema = "PASS" if i["schema"] == "VALID" else "FAIL"
        hashed = "PASS" if (i["sha256Verified"] and HEX64.match(i["sha256"])) else "FAIL"
        if schema == "FAIL" or issue or hashed == "FAIL":
            computed = "INVALID"
        elif fresh == "FAIL":
            computed = "STALE"
        elif complete == "FAIL":
            computed = "PARTIAL"
        else:
            computed = "VERIFIED" if i["status"] == "VERIFIED" else "VALID"
        mismatch_age = age is not None and (declared is None or abs(declared - age) > 1)
        out.append({"file": i["file"], "age_h": age, "age_issue": issue, "declared_h": declared,
                    "age_mismatch": mismatch_age, "freshness": fresh, "completeness": complete, "completeness_pct": pct,
                    "schema": schema, "sha256": hashed, "computed_status": computed, "declared_status": i["status"],
                    "status_mismatch": computed != i["status"]})
    return out


def _dupes(values: list[Any]) -> list[Any]:
    seen, out = set(), []
    for v in values:
        if v in seen and v not in out:
            out.append(v)
        seen.add(v)
    return out


def alloc_tolerance(d: dict[str, Any]) -> float:
    """Weights may be reported to 0.1 pp, so each sleeve carries at most 0.05 pp of rounding error.
    The sum of n sleeves can therefore be off by at most 0.05 * n pp; anything beyond that is a real error."""
    return 0.05 * len(d["policy"]) + 1e-9


def _engine_alloc_status(p: dict, buffer: float) -> str:
    """Same comparison as cio_agent.rules.allocations, including its 1e-9 tolerance."""
    w, lo, hi = p["current"], p["min"], p["max"]
    if w < lo - 1e-9 or w > hi + 1e-9:
        return "BREACH"
    if w <= lo + buffer + 1e-9 or w >= hi - buffer - 1e-9:
        return "WATCH"
    return "OK"


def _liquidity_problems(d: dict) -> list[str]:
    out = []
    rows = d["liquidity"]
    if [r["period"] for r in rows] != sorted(r["period"] for r in rows):
        out.append("periods are not in ascending order")
    for prev, r in zip([None, *rows[:-1]], rows):
        if abs((r["inflows"] - r["outflows"]) - r["netFlow"]) > 0.01:
            out.append(f"{r['period']}: netFlow {r['netFlow']} != inflows - outflows")
        if prev is not None and abs(prev["projectedCash"] + r["netFlow"] - r["projectedCash"]) > 0.01:
            out.append(f"{r['period']}: projectedCash is not cumulative from {prev['period']}")
        if r["status"] not in LIQ_STATUS:
            out.append(f"{r['period']}: unknown status {r['status']}")
        elif (r["projectedCash"] < r["floor"]) != (r["status"] == "CONSTRAINT"):
            out.append(f"{r['period']}: status {r['status']} contradicts {r['projectedCash']} vs floor {r['floor']}")
        if not r["floor"] > 0:
            out.append(f"{r['period']}: floor must be > 0")
    return out


def _stress_problems(d: dict) -> list[str]:
    """Each scenario must be the base forecast scaled by its own factors, carried forward from the base start."""
    out = []
    base = d["liquidity"]
    floor = d["validationPolicy"]["liquidityFloor"]
    start = base[0]["projectedCash"] - base[0]["netFlow"]
    names = [s["name"] for s in d.get("liquidityStress") or []]
    out += [f"duplicate scenario {x}" for x in _dupes(names)]
    for s in d.get("liquidityStress") or []:
        n, keep, mult = s["name"], 1 - s["inflowHaircutPct"] / 100, s["outflowMultiplier"]
        if not (0 <= mult <= 10 and 0 <= s["inflowHaircutPct"] <= 100):
            out.append(f"{n}: factors out of range")
        if abs(s["startingCash"] - start) > 0.01:
            out.append(f"{n}: startingCash {s['startingCash']} != base start {start}")
        path = s["path"]
        if [p.get("period") for p in path] != [b["period"] for b in base]:
            out.append(f"{n}: periods differ from the base liquidity forecast")
            continue
        cash = s["startingCash"]
        for p, b in zip(path, base):
            if abs(p["inflows"] - b["inflows"] * keep) > 0.01 or abs(p["outflows"] - b["outflows"] * mult) > 0.01:
                out.append(f"{n} {p['period']}: flows are not the base flows scaled by the scenario")
            if abs(p["netFlow"] - (p["inflows"] - p["outflows"])) > 0.01:
                out.append(f"{n} {p['period']}: netFlow != inflows - outflows")
            cash += p["netFlow"]
            if abs(p["projectedCash"] - cash) > 0.01:
                out.append(f"{n} {p['period']}: projectedCash is not cumulative")
            if (p["projectedCash"] < floor) != (p["status"] == "CONSTRAINT"):
                out.append(f"{n} {p['period']}: status {p['status']} contradicts floor {floor}")
        low = min(path, key=lambda p: (p["projectedCash"], p["period"]))
        breach = next((p["period"] for p in path if p["status"] == "CONSTRAINT"), None)
        if abs(s["lowestCash"] - low["projectedCash"]) > 0.01 or s["lowestPeriod"] != low["period"]:
            out.append(f"{n}: lowest point is {low['projectedCash']} on {low['period']}")
        if s["firstBreach"] != breach:
            out.append(f"{n}: firstBreach should be {breach}")
        if abs(s["fundingGap"] - max(0.0, floor - low["projectedCash"])) > 0.01:
            out.append(f"{n}: fundingGap should be {max(0.0, floor - low['projectedCash'])}")
    return out


Check = tuple[str, str, str, Callable[[dict, list], list[str]]]
INVARIANTS: list[Check] = [
    ("C01", "error", "Identifiers are unique (exceptions, review items, runs, inputs, asset classes)",
     lambda d, v: [f"duplicate exception {x}" for x in _dupes([e["id"] for e in d["exceptions"]])]
     + [f"duplicate review item {x}" for x in _dupes([r["id"] for r in d["reviewQueue"]])]
     + [f"duplicate run {x}" for x in _dupes([r["id"] for r in d["runs"]])]
     + [f"duplicate input {x}" for x in _dupes([i["file"] for i in d["inputs"]])]
     + [f"duplicate asset class {x}" for x in _dupes([p["asset"] for p in d["policy"]])]),
    ("C02", "error", "Every review item links to an exception in this run",
     lambda d, v: [f"{r['id']} links to unknown {r['linked']}" for r in d["reviewQueue"]
                   if not any(e["id"] == r["linked"] for e in d["exceptions"])]),
    ("C03", "error", "Every exception was produced by the reported run",
     lambda d, v: [f"{e['id']} cites run {e['facts']['run']}" for e in d["exceptions"]
                   if e["facts"]["run"] != d["reporting"]["runId"]]),
    ("C04", "error", "The reported run exists, created a draft, and is not approved",
     lambda d, v: (lambda r: [f"{d['reporting']['runId']} missing from runs"] if r is None
                   else ([f"{r['id']} has status {r['status']}"] if r["status"] != "DRAFT_CREATED" else [])
                   + ([f"{r['id']} approval is {r['approval']}"] if r["approval"] != "DRAFT_UNAPPROVED" else []))(
         next((r for r in d["runs"] if r["id"] == d["reporting"]["runId"]), None))),
    ("C05", "error", "Policy bands are ordered: 0 <= min <= target <= max <= 100, current within 0-100",
     lambda d, v: [f"{p['asset']}: min {p['min']}, target {p['target']}, max {p['max']}, current {p['current']}"
                   for p in d["policy"]
                   if not (0 <= p["min"] <= p["target"] <= p["max"] <= 100 and 0 <= p["current"] <= 100)]),
    ("C06", "error", "Current allocations sum to 100% (rounding tolerance 0.05 pp per sleeve)",
     lambda d, v: (lambda t, tol: [f"sum is {t:.4f}%, tolerance +/- {tol:.2f} pp"] if abs(t - 100) > tol else [])(
         sum(p["current"] for p in d["policy"]), alloc_tolerance(d))),
    ("C07", "error", "Liquidity is cumulative and consistent: netFlow = in - out, cash carried forward, status vs floor",
     lambda d, v: _liquidity_problems(d)),
    ("C08", "error", "Timestamps are readable UTC values (cutoff, input as-of, manifest, run start)",
     lambda d, v: ([f"reporting.cutoff \"{d['reporting']['cutoff']}\""] if parse_ts(d["reporting"]["cutoff"]) is None else [])
     + [f"{i['file']} as-of \"{i['asOf']}\"" for i in d["inputs"] if parse_ts(i["asOf"]) is None]
     + ([f"manifest.generated \"{d['manifest']['generated']}\""] if parse_ts(d["manifest"]["generated"]) is None else [])
     + [f"run {r['id']} started \"{r['started']}\"" for r in d["runs"] if parse_ts(r["started"]) is None]),
    ("C09", "error", "Enumerated fields use known values (severity, statuses, allocation and run states)",
     lambda d, v: [f"{e['id']} severity {e['severity']}" for e in d["exceptions"]
                   if e["severity"] is not None and e["severity"] not in SEVERITIES]
     + [f"{e['id']} status {e['status']}" for e in d["exceptions"] if e["status"] not in EXC_STATUS]
     + [f"{r['id']} status {r['status']}" for r in d["runs"] if r["status"] not in RUN_STATUS]
     + [f"{p['asset']} status {p['status']}" for p in d["policy"] if p["status"] not in ALLOC_STATUS]),
    ("C10", "error", "Concentration status agrees with observed vs limit",
     lambda d, v: [f"{c['holder']}: {c['observed']}% vs {c['limitPct']}% marked {c['status']}" for c in d["concentration"]
                   if c["status"] not in ("within", "breach") or (c["observed"] > c["limitPct"] + 1e-9) != (c["status"] == "breach")]),
    ("C11", "error", "Target allocations sum to 100% (rounding tolerance 0.05 pp per sleeve)",
     lambda d, v: (lambda t, tol: [f"targets sum to {t:.4f}%, tolerance +/- {tol:.2f} pp"] if abs(t - 100) > tol else [])(
         sum(p["target"] for p in d["policy"]), alloc_tolerance(d))),
    ("C12", "error", "Allocation status and drift agree with the band and the watch buffer (engine rule)",
     lambda d, v: [f"{p['asset']}: marked {p['status']}, band gives {_engine_alloc_status(p, d['validationPolicy']['allocationWatchBufferPp'])}"
                   for p in d["policy"] if p["status"] != _engine_alloc_status(p, d["validationPolicy"]["allocationWatchBufferPp"])]
     + [f"{p['asset']}: drift {p['drift']} != current - target" for p in d["policy"]
        if abs(p["current"] - p["target"] - p["drift"]) > 1e-6]),
    ("C13", "error", "Manifest is consistent: 64-hex hashes, hashed count equals inputs, verified <= hashed",
     lambda d, v: ([] if HEX64.match(d["manifest"]["fullHash"]) else ["manifest.fullHash is not a SHA-256"])
     + [f"{i['file']} sha256 is not a SHA-256" for i in d["inputs"] if not HEX64.match(i["sha256"])]
     + ([f"inputsHashed {d['manifest']['inputsHashed']} != {len(d['inputs'])} inputs"]
        if d["manifest"]["inputsHashed"] != len(d["inputs"]) else [])
     + ([f"verified {d['manifest']['verified']} > hashed {d['manifest']['inputsHashed']}"]
        if d["manifest"]["verified"] > d["manifest"]["inputsHashed"] else [])),
    ("C14", "error", "Liquidity stress scenarios are the base forecast scaled by their factors, cumulative and consistent",
     lambda d, v: _stress_problems(d)),
    ("W01", "warning", "Every allocation breach has an Allocation exception",
     lambda d, v: [f"{p['asset']} breaches its band with no exception" for p in d["policy"]
                   if p["status"] == "BREACH" and not any(e["category"] == "Allocation" and p["asset"] in e["title"]
                                                          for e in d["exceptions"])]),
    ("W02", "warning", "Every liquidity constraint has a Liquidity exception",
     lambda d, v: [f"{r['period']} constraint with no exception" for r in d["liquidity"]
                   if r["status"] == "CONSTRAINT" and not any(e["category"] == "Liquidity" and r["period"] in e["title"]
                                                               for e in d["exceptions"])]),
    ("W03", "warning", "Declared input age matches the age computed from timestamps (+/- 1h)",
     lambda d, v: [f"{c['file']}: declared {c['declared_h']}, computed {c['age_h']:.1f}h" for c in v if c["age_mismatch"]]),
    ("W04", "warning", "Declared input status matches the status computed here",
     lambda d, v: [f"{c['file']}: declared {c['declared_status']}, computed {c['computed_status']}" for c in v
                   if c["status_mismatch"]]),
    ("W05", "warning", "Every concentration breach has a Concentration exception",
     lambda d, v: [f"{c['holder']} above cap with no exception" for c in d["concentration"]
                   if c["status"] == "breach" and not any(e["category"] == "Concentration" and c["holder"] in e["title"]
                                                          for e in d["exceptions"])]),
    ("W06", "warning", "Run findings count equals the exceptions in the register",
     lambda d, v: (lambda r: [f"run declares {r['findings']}, register holds {len(d['exceptions'])}"]
                   if r and r["findings"] != len(d["exceptions"]) else [])(
         next((r for r in d["runs"] if r["id"] == d["reporting"]["runId"]), None))),
]


def validate(data: Any) -> dict[str, Any]:
    structure = check_structure(data)
    if structure:
        return {"contract_version": CONTRACT_VERSION, "state": "REJECTED", "contract_accepted": False,
                "data_quality_cleared": False, "structure_errors": structure, "invariants": [], "inputs": []}
    inputs = check_inputs(data)
    invariants = []
    for cid, level, desc, test in INVARIANTS:
        try:
            violations = test(data, inputs)
        except Exception as exc:  # a check that cannot run is itself a failure
            violations = [f"check could not run: {exc}"]
        invariants.append({"id": cid, "level": level, "description": desc, "violations": violations})
    hard = [c for c in invariants if c["level"] == "error" and c["violations"]]
    failing = [c["file"] for c in inputs if c["computed_status"] in ("STALE", "PARTIAL", "INVALID")]
    state = "REJECTED" if hard else ("BLOCKED_DATA_QUALITY" if failing else "DATA_QUALITY_CLEARED")
    return {"contract_version": CONTRACT_VERSION, "state": state, "contract_accepted": not hard,
            "data_quality_cleared": (not hard) and not failing, "failing_inputs": failing, "structure_errors": [],
            "invariants": invariants, "inputs": inputs,
            "note": "Structural and consistency validation only; provenance is not verified by this check."}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_output", type=Path)
    ap.add_argument("--report", type=Path, help="write the validation report as JSON")
    ap.add_argument("--inspect", action="store_true",
                    help="exit 0 for BLOCKED_DATA_QUALITY (file is loadable for inspection; still not verified)")
    args = ap.parse_args(argv)
    try:
        raw = args.run_output.read_bytes()
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"UNREADABLE             {args.run_output}: {exc}", file=sys.stderr)
        return 2
    report = validate(data)
    report["file"] = str(args.run_output)
    report["file_sha256"] = hashlib.sha256(raw).hexdigest()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['state']:<22} {args.run_output}")
    for e in report["structure_errors"]:
        print(f"  structure  {e['path']}: {e['message']}")
    for c in report["invariants"]:
        for v in c["violations"]:
            print(f"  {c['id']} {c['level']:<7} {v}")
    if not report["contract_accepted"]:
        return 1
    if not report["data_quality_cleared"]:
        print("  -> contract accepted for INSPECTION ONLY: inputs fail data-quality checks; do not present as verified")
        return 0 if args.inspect else 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
