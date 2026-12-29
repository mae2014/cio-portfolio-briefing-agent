"""Shared tools of the contract 3.0 tests: build 3.0.0 files, read the shared cases, ask both validators.

A 3.0.0 file cannot come from the engine before lot 3, so ``upgrade`` completes a genuine 2.2.0 run output with the 3.0
fields. Its exposure figures come from ``cio_agent.exposure`` (the reference calculation of EVI-001), never from the
validators under test. Everything is synthetic.
"""

from __future__ import annotations

import base64
import copy
import json
import re
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path
from typing import Any

from cio_agent import contract_v3 as v3
from cio_agent import exposure

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "contract" / "cases" / "v3"
RULES_JS = ROOT / "frontend" / "src" / "contract_v3.js"
NODE = shutil.which("node")
CAP = {"setting": "settings:max_asset_class_concentration_pct"}


def cell(name: str, record: int, column: str) -> dict[str, Any]:
    return {"inputFile": name, "record": record, "column": column}


def text_of(number: float) -> str:
    """Canonical text of the decimal a number was written as (independent of the validators: decimal module)."""
    value = Decimal(repr(float(number)))
    return exposure._text(value) if value else "0"


def block_of(d: dict, refusals: dict[tuple[int, str], dict] | None = None) -> dict[str, Any]:
    """The CALCULATED block of ``d``. ``refusals`` replaces the text of one limit: {(class, "maximumPct"): {"reason": ...}}."""
    refusals = refusals or {}

    def operand(i: int, key: str, number: float, where: dict) -> dict:
        given = refusals.get((i, key))
        return {**given, "pointer": where} if given else {"text": text_of(number), "pointer": where}

    def core(o: dict) -> exposure.Operand:
        return exposure.Operand(o.get("text"), "-", o.get("reason"))

    cap = operand(-1, "concentrationPct", d["validationPolicy"]["concentrationCapPct"], CAP)
    rows = [{"asset": p["asset"], "marketValue": operand(i, "marketValue", p["marketValue"], cell("portfolio.csv", i + 2, "market_value")),
             "minimumPct": operand(i, "minimumPct", p["min"], cell("policy.csv", i + 2, "min_pct")),
             "maximumPct": operand(i, "maximumPct", p["max"], cell("policy.csv", i + 2, "max_pct"))} for i, p in enumerate(d["policy"])]
    result = exposure.evaluate([exposure.AssetClass(r["asset"], *(core(r[k]) for k in ("marketValue", "minimumPct", "maximumPct")))
                                for r in rows], core(cap), d["reporting"]["currency"])

    def figure(f: exposure.Figure, limit: dict) -> dict:
        if f.state == "UNAVAILABLE":
            return {"state": f.state, "reason": limit["reason"]}
        return {"state": f.state, "amount": f.amount, "limitAmount": f.limit}

    return {"status": "CALCULATED", "method": "evi-exposure/1", "measure": "CAPITAL_EXPOSURE", "additive": False,
            "currency": d["reporting"]["currency"], "portfolioTotal": {"state": "AVAILABLE", "amount": result.total.amount},
            "concentrationPct": cap,
            "assets": [{**r, "upper": figure(a.upper, r["maximumPct"]), "lower": figure(a.lower, r["minimumPct"]),
                        "concentration": figure(a.concentration, cap), "overlap": a.overlap, "dateBasis": "DECLARED"}
                       for r, a in zip(rows, result.assets)]}


def upgrade(old: dict, block: dict | None = None) -> dict:
    """A 2.2.0 file completed with the 3.0.0 fields; the faults it carries are kept."""
    d = copy.deepcopy(old)
    d["contractVersion"] = "3.0.0"
    if isinstance(d.get("reporting"), dict):
        d["reporting"].update(currencyBasis="DECLARED", currencyList={"published": "2026-09-17", "amendment": "180"})
    if isinstance(d.get("validationPolicy"), dict):
        d["validationPolicy"].pop("freshnessAppliesTo", None)
    for i in d["inputs"]:
        i["asOfBasis"] = "FILE" if i["file"] == "portfolio.csv" else "DECLARED"
    d.update(inputsCleared=True, inputsClearanceCodes=[])
    d["economicExposure"] = block if block is not None else block_of(d)
    return d


# ---------- shared cases ----------
def _value(v: Any) -> Any:
    """{"$repeat": ["x", 201]} stands for a long text."""
    if isinstance(v, dict):
        return v["$repeat"][0] * v["$repeat"][1] + (v["$repeat"][2] if len(v["$repeat"]) > 2 else "") if "$repeat" in v \
            else {k: _value(x) for k, x in v.items()}
    return [_value(x) for x in v] if isinstance(v, list) else v


def _reverse(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _reverse(v[k]) for k in reversed(list(v))}
    return [_reverse(x) for x in v] if isinstance(v, list) else v


def _steps(path: str) -> list[str | int]:
    return [int(p) if p.isdigit() else p for p in path.split("/")]


def apply(d: Any, ops: list[list[Any]]) -> str:
    """The text of a file after ``ops``: set, del, add (to a number), dup (an array entry), move, raw (in the JSON text),
    reverse (the order of every object's keys)."""
    raws = []
    for op, *args in ops:
        if op == "raw":
            raws.append(args)
            continue
        if op == "reverse":
            d = _reverse(d)
            continue
        *way, last = _steps(args[0])
        at = d
        for step in way:
            at = at[step]
        if op == "set":
            at[last] = _value(args[1])
        elif op == "del":
            del at[last]
        elif op == "add":
            at[last] += args[1]
        elif op == "dup":
            at.append(copy.deepcopy(at[last]))
        elif op == "move":
            at.insert(args[1], at.pop(last))
        else:
            raise ValueError(op)
    text = json.dumps(d)
    for old, new in raws:
        if text.count(old) != 1:
            raise ValueError(f"{old!r} found {text.count(old)} times")
        text = text.replace(old, "9" * 5000 if new == "$5000 digits" else new)
    return text


def shared_cases() -> dict[str, dict[str, Any]]:
    """Name -> {"text", "expect"}: the library of contract/cases/v3/cases.json, with its files built."""
    library = json.loads((CASES / "cases.json").read_text(encoding="utf-8"))
    out = {}
    for case in library["cases"]:
        base = json.loads((CASES / library["bases"][case["base"]]).read_text(encoding="utf-8"))
        name = f"{case['group']}: {case['name']}"
        if name in out:
            raise ValueError(f"case {name!r} appears twice")
        out[name] = {"text": apply(base, library["fragments"].get(case.get("after"), []) + case["ops"]), "expect": case["expect"]}
    return out


# ---------- both validators ----------
RUNNER = r"""
const rules = require(process.argv[1]), fs = require('fs'), files = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
process.stdout.write(JSON.stringify(files.map(f => { const r = rules.evaluateBytes(Buffer.from(f, 'base64'));
  return {state: r.state, stage: r.stage, codes: r.codes, warnings: r.warning_codes, failing: r.failing_inputs,
    paths: r.errors.map(e => e.path).sort(), unchecked: r.warnings.filter(w => w.code === 'W10').map(w => w.message.split(': the reason')[0]),
    computed: r.inputs.map(i => i.computed_status || i.computed), notes: r.notes || []}; })));
"""


def view(r: dict) -> dict[str, Any]:
    return {"state": r["state"], "stage": r["stage"], "codes": r["codes"], "warnings": r["warning_codes"], "failing": r["failing_inputs"],
            "paths": sorted(e["path"] for e in r["errors"]), "unchecked": [w["message"].split(": the reason")[0] for w in r["warnings"] if w["code"] == "W10"],
            "computed": [i["computed_status"] for i in r["inputs"]], "notes": r.get("notes", [])}


def python_views(texts: list[bytes]) -> list[dict]:
    return [view(v3.validate_bytes(t)) for t in texts]


def javascript_views(texts: list[bytes], folder: Path) -> list[dict]:
    """The browser module under Node, on the very same bytes."""
    index = folder / "files.json"
    index.write_text(json.dumps([base64.b64encode(t).decode("ascii") for t in texts]), encoding="utf-8")
    run = subprocess.run([NODE, "-e", RUNNER, str(RULES_JS), str(index)], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


def comparable(row: dict) -> dict:
    """What parity compares: state, stage, whole code list, warnings, failing inputs, recomputed statuses, notes and paths."""
    return {**row, "paths": [re.sub(r"^\$.*", "$", p) for p in row["paths"]]}
