"""Mutation check of the two 3.0 validators: break one rule at a time, in a copy, and ask the shared cases to notice.

    python scripts/mutate_contract_v3.py [--jobs 4]

For each validator, every mutation of the table below removes or weakens one condition. The library of contract/cases/v3
must then disagree with its expected results (KILLED). The first line of each table is a control: it changes nothing and
must be SURVIVED, so that a broken test command cannot pass for a detection. Needs node. Changes nothing in the repository.

The cases are those of contract/cases/v3 and the 2.x cases of contract/cases/history/cases_2x.json (directive F). The
schema mutations (SCHEMA_MUTATIONS) change contract/run_output.v3.schema.json and are killed by the schema tests of
contract/tests/test_contract_v3.py, which compare it with the shared cases and with both validators' tables.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY, JS = "src/cio_agent/contract_v3.py", "frontend/src/contract_v3.js"
CHECK = r"""
import json, sys, tempfile
from pathlib import Path
sys.path[:0] = ["src", "contract/tests"]
import v3_support as s
cases = s.shared_cases()
two_x = json.loads(Path("contract/cases/history/cases_2x.json").read_text(encoding="utf-8"))
for c in two_x["cases"]:
    base = json.loads((Path("contract/cases/history") / two_x["bases"][c["base"]]).read_text(encoding="utf-8"))
    cases["2.x " + c["name"]] = {"text": s.apply(base, c["ops"]), "expect": c["expect"]}
texts = [c["text"].encode() for c in cases.values()]
views = s.python_views(texts) if sys.argv[1] == "py" else s.javascript_views(texts, Path(tempfile.mkdtemp()))
bad = [n for n, v in zip(cases, views) if any(v[k] != x for k, x in cases[n]["expect"].items())]
print(json.dumps(bad[:1])); sys.exit(1 if bad else 0)
"""
# (Python text, its replacement, JavaScript text, its replacement)
MUTATIONS = [
    ('VERSION = "3.0.0"', 'VERSION = "3.0.0"', "const VERSION = '3.0.0'", "const VERSION = '3.0.0'"),
    ("not math.isfinite(value)", "False", "!Number.isFinite(v)", "false"),
    ("return value if math.isinf(value) else int(value)", "return value if math.isinf(value) else int(text)", None, None),
    ('_err("UNKNOWN_KEY" if path else "UNKNOWN_BLOCK"', '_err("UNKNOWN_KEY"', "fault(path ? 'UNKNOWN_KEY' : 'UNKNOWN_BLOCK'", "fault('UNKNOWN_KEY'"),
    ("return value >= 0 if kind", "return True if kind", "kind === 'm' ? v >= 0", "kind === 'm' ? true"),
    ("float(value).is_integer() if kind", "True if kind", "kind === 'i' ? Number.isInteger(v)", "kind === 'i' ? true"),
    ('    if isinstance(value, bool) or not isinstance(value, (int, float)):', '    if not isinstance(value, (int, float)):', "return typeof v === 'number' && (", "return typeof v !== 'string' && ("),
    ("(not value or LABEL_FAULT.search(value))", "LABEL_FAULT.search(value)", "(!v || LABEL_FAULT.test(v))", "LABEL_FAULT.test(v)"),
    ('f"[{CONTROL}{FORMAT}]|', 'f"[{CONTROL}]|', "`[${CONTROL}${FORMAT}]|", "`[${CONTROL}]|"),
    ('|[{SPACE}]\\\\Z"', '"', "|[${SPACE}]$`", "`"),
    ("not COMPLETENESS.fullmatch(", "not COMPLETENESS.match(", "[1-9]?[0-9](?:\\.[0-9]+)?)%?$/", "[1-9]?[0-9](?:\\.[0-9]+)?)%?/"),
    ('row["asOfBasis"] not in BASES', "False", "!BASES.includes(b)", "false"),
    ('reporting["currencyBasis"] not in CURRENCY_BASES', "False", "!CURRENCY_BASES.includes(basis)", "false"),
    ('("configSha256" in manifest) != _config_pointer(d)', "False", "has(manifest, 'configSha256') !== configPointer(d)", "false"),
    ("if len(value) > limit or not CANONICAL", "if not CANONICAL", "if(points(v) > limit || !CANONICAL", "if(!CANONICAL"),
    ('if len(value.get("lexeme", "")) > MAX_OPERAND:', "if False:", "points(value.lexeme) > MAX_OPERAND", "false"),
    ('value["error"] not in ERRORS', "False", "!LEXEME_ERRORS.includes(value.error)", "false"),
    ('value["reason"] not in ("NOT_EXACT", "INVALID")', "False", "!['NOT_EXACT','INVALID'].includes(value.reason)", "false"),
    ('if state != "AVAILABLE":', "if False:", "if(state !== 'AVAILABLE'){", "if(false){"),
    ("type(block[key]) is not type(value) or block[key] != value", "False", "has(block, key) && block[key] !== value", "false"),
    ("[k for k in value if k not in keys]", "[]", "...Object.keys(value).filter(k => !has(keys, k)),", ""),
    ('if sorted((r["file"], r["kind"]) for r in inputs) != sorted(INPUT_KINDS.items()):', "if False:", "if(files.length !== 6 || new Set(files).size !== 6 || !d.inputs.every(r => own(INPUT_KINDS, r.file) === r.kind))", "if(false)"),
    ('basis == "FILE" and row["file"] != "portfolio.csv"', "False", "basis === 'FILE' && r.file !== 'portfolio.csv'", "false"),
    ('basis == "GENERATED" and (row["file"], row["kind"]) != ("meta.json", "meta")', "False", "basis === 'GENERATED' && !(r.file === 'meta.json' && r.kind === 'meta')", "false"),
    ('if dated == (basis == "NOT_DECLARED"):', "if False:", "if(dated === (basis === 'NOT_DECLARED'))", "if(false)"),
    ('if (row["freshness"] is None) != (basis in ("NOT_DECLARED", "GENERATED")):', "if False:", "if((r.freshness === null) !== ['NOT_DECLARED','GENERATED'].includes(basis))", "if(false)"),
    ('if basis == "GENERATED" and dated and row["asOf"] != generated:', "if False:", "if(basis === 'GENERATED' && dated && r.asOf !== generated)", "if(false)"),
    ('if dated and timestamp(row["asOf"]) is None:', "if False:", "if(dated && timestamp(r.asOf) === null)", "if(false)"),
    ('if d["inputsClearanceCodes"] != codes:', "if False:", "if(!sameList(d.inputsClearanceCodes, codes))", "if(false)"),
    ('if d["inputsCleared"] != (not codes):', "if False:", "if(d.inputsCleared !== !codes.length)", "if(false)"),
    ("elif at > cutoff:", "elif False:", "else if(at > cutoff)", "else if(false)"),
    ("age <= limit else", "age < limit else", "age <= limit ?", "age < limit ?"),
    ('codes.append("INPUT_DATE_UNKNOWN")', "pass", "codes.push('INPUT_DATE_UNKNOWN');", ""),
    ('codes.append("INPUT_SCHEMA_INVALID")', "pass", "codes.push('INPUT_SCHEMA_INVALID')", "0"),
    ('codes.append("INPUT_HASH_MISMATCH")', "pass", "codes.push('INPUT_HASH_MISMATCH')", "0"),
    ('codes.append("INPUT_PARTIAL")', "pass", "codes.push('INPUT_PARTIAL')", "0"),
    ('            computed = "UNDATED"', '            computed = "VALID"', "computed = 'UNDATED'", "computed = 'VALID'"),
    ('err("C01"', '(lambda *a: 0)("C01"', "err('C01'", "void ('C01'"),
    ('err("C02"', '(lambda *a: 0)("C02"', "err('C02'", "void ('C02'"),
    ('err("C13", at', '(lambda *a: 0)("C13", at', "err('C13', at", "void ('C13', at"),
    ('if m["inputsHashed"] != len(d["inputs"]) or', "if", "if(m.inputsHashed !== d.inputs.length || ", "if("),
    ('p["status"] != _band(p, buffer)', "False", "p.status !== band(p, buffer)", "false"),
    ('(c["observed"] > c["limitPct"] + 1e-9) != (c["status"] == "breach")', "False", "(c.observed > c.limitPct + 1e-9) !== (c.status === 'breach')", "false"),
    ("if total_of(d)[0] else set()", "", "totalOf(d).m ? names.filter(n => !twice.has(n)) : []", "names.filter(n => !twice.has(n))"),
    ("if n not in twice", "", "names.filter(n => !twice.has(n))", "names"),
    ('if _double(cash) != r["projectedCash"]:', 'if abs(_double(cash) - r["projectedCash"]) > 0.02:', "if(toDouble(cash) !== r.projectedCash)", "if(Math.abs(toDouble(cash) - r.projectedCash) > 0.02)"),
    ('if s["fundingGap"] != ', "if False and ", "if(s.fundingGap !== ", "if(false && "),
    ('if sleeve is None or sleeve["marketValue"] != o["cash"]:', "if False:", "if(!sleeve || sleeve.marketValue !== o.cash)", "if(false)"),
    ('if o["shortfall"] != gap or', "if", "if(o.shortfall !== gap || ", "if("),
    ('if total[0] == 0 or', "if", "return total.m === 0n || ", "return "),
    ('d["reporting"]["totalMarketValue"] != nearest', 'abs(d["reporting"]["totalMarketValue"] - nearest) > 1', "d.reporting.totalMarketValue !== nearest", "Math.abs(d.reporting.totalMarketValue - nearest) > 1"),
    ("(501, -9)", "(510, -9)", "m: 501n, e: -9", "m: 510n, e: -9"),
    ("(501, -9)", "(500, -9)", "m: 501n, e: -9", "m: 500n, e: -9"),
    ('if sorted(c["holder"] for c in d["concentration"]) != sorted(p["asset"] for p in d["policy"]):', "if False:", "if(d.concentration.length !== d.policy.length || rows.size !== names.size || ![...rows.keys()].every(h => names.has(h)))", "if(false)"),
    ('if c["limitPct"] != cap:', "if False:", "if(c.limitPct !== cap)", "if(false)"),
    ('row["observed"] != p["current"]', "False", "row.observed !== p.current", "false"),
    ('(p["concentrationStatus"] == "BREACH") != (row["status"] == "breach")', "False", "(p.concentrationStatus === 'BREACH') !== (row.status === 'breach')", "false"),
    ("if currency not in CURRENCIES or", "if", "if(!CURRENCIES.has(currency) || ", "if("),
    ('or block["currency"] != currency:', ":", " || block.currency !== currency)", ")"),
    ("USN UYI UYU", "USN XXX UYI UYU", "USN UYI UYU", "USN XXX UYI UYU"),
    ("len(p[\"asset\"]) > MAX_LABEL", "len(p[\"asset\"]) >= MAX_LABEL", "points(p.asset) > MAX_LABEL", "p.asset.length > MAX_LABEL"),
    ('    if codes:\n        return {"status": "WITHHELD"', '    if codes and len(d["policy"][3]["asset"]) < 200:\n        return {"status": "WITHHELD"', "if(codes.length) return { status: 'WITHHELD'", "if(codes.length && d.policy[3].asset.length < 200) return { status: 'WITHHELD'"),
    ('if [a["asset"] for a in d["economicExposure"]["assets"]] != [p["asset"] for p in d["policy"]]:', 'if {a["asset"] for a in d["economicExposure"]["assets"]} != {p["asset"] for p in d["policy"]}:', "sameList(d.economicExposure.assets.map(a => a.asset), d.policy.map(p => p.asset))", "sameList(d.economicExposure.assets.map(a => a.asset).sort(), d.policy.map(p => p.asset).sort())"),
    ('if sign == "-" and nonzero:', 'if sign == "-":', "if(sign === '-' && /[1-9]/.test(digits))", "if(sign === '-')"),
    ('return "PERCENT_RANGE" if _cmp(value, (100, 0)) > 0', 'return "PERCENT_RANGE" if _cmp(value, (100, 0)) >= 0', "cmp(value, { m: 100n, e: 0 }) > 0", "cmp(value, { m: 100n, e: 0 }) >= 0"),
    ('if block["concentrationPct"]["pointer"] not in settings:', "if False:", "if(!['settings:max_asset_class_concentration_pct', 'config:monitoring.max_asset_class_concentration_pct'].includes(block.concentrationPct.pointer.setting))", "if(false)"),
    ('if (pointer.get("inputFile"), pointer.get("column")) != (name, column):', "if False:", "if(p.inputFile !== name || p.column !== column)", "if(false)"),
    ("if records[1] != records[2]:", "if False:", "if(records[1] !== records[2])", "if(false)"),
    ("!= list(range(2, n + 2)):", "!= list(range(2, n + 2)) and False:", "if(new Set(records).size !== n || ", "if("),
    ('if a["dateBasis"] != weakest:', "if False:", "if(a.dateBasis !== weakest)", "if(false)"),
    ('if a["marketValue"]["text"] != _canonical(_x(p["marketValue"])):', "if False:", "if(a.marketValue.text !== canonical(exact(d.policy[i].marketValue)))", "if(false)"),
    ('_cmp(_dec(low["text"]), _dec(high["text"])) > 0', "False", "cmp(dec(low.text), dec(high.text)) > 0", "false"),
    ("            if not justified:", "            if False:", "if(!(lexemes.every(", "if(false && !(lexemes.every("),
    ('float(operand["text"]) != number or', "", "Number(o.text) !== number || ", ""),
    (' or reading_error(operand["text"]) is not None', "", " || readingError(o.text) !== null", ""),
    ('if error != "TOO_LONG":', "if False:", "if(o.error !== 'TOO_LONG')", "if(false)"),
    ("if float(lexeme) != number:", "if False:", "if(Number(o.lexeme) !== number)", "if(false)"),
    ("reading_error(lexeme) != error", "False", "readingError(o.lexeme) !== o.error", "false"),
    ('if block["portfolioTotal"]["amount"] != _canonical(total):', "if False:", "if(block.portfolioTotal.amount !== canonical(total))", "if(false)"),
    ('figure["reason"] != operand["reason"]', "False", "figure.reason !== o.reason", "false"),
    ('            if figure["state"] != "AVAILABLE":\n', "            if False:\n", "if(figure.state !== 'AVAILABLE') errs", "if(false) errs"),
    ('(figure["amount"], figure["limitAmount"]) != (_canonical(amounts[key]), _canonical(limit))', 'figure["amount"] != _canonical(amounts[key])', " || figure.limitAmount !== canonical(limit)", ""),
    ('(figure["amount"], figure["limitAmount"]) != (_canonical(amounts[key]), _canonical(limit))', 'figure["limitAmount"] != _canonical(limit)', "figure.amount !== canonical(amounts[key]) || ", ""),
    ('if a["overlap"] is not (', 'if a["overlap"] and a["overlap"] is not (', "if(a.overlap !== overlap)", "if(a.overlap && a.overlap !== overlap)"),
    ("        if errs:\n            return _refused(REJECTED, stage, errs, VERSION)\n    if d", "        if errs and stage != '7':\n            return _refused(REJECTED, stage, errs, VERSION)\n    if d", "for(const [stage, check] of STAGES){ const errs = check(d); if(errs.length)", "for(const [stage, check] of STAGES){ const errs = check(d); if(errs.length && stage !== '7')"),
    ('if "text" not in operand and "lexeme" not in operand', 'if "text" not in operand and "lexeme" in operand', "if(!has(operand, 'text') && !has(operand, 'lexeme'))", "if(!has(operand, 'text') && has(operand, 'lexeme'))"),
    # directive F, point 1: the 2.2 count stops on an input file name that is an object or a list (Python only)
    ("listed = _required_listed(d)", "listed = old.required_listed(d)", None, None),
    # directive F, point 3: the market-value text is the canonical writing of the number, not any text of the same double
    ('if a["marketValue"]["text"] != _canonical(_x(p["marketValue"])):', 'if float(a["marketValue"]["text"]) != p["marketValue"]:', "if(a.marketValue.text !== canonical(exact(d.policy[i].marketValue)))", "if(Number(a.marketValue.text) !== d.policy[i].marketValue)"),
    # directive F, point 4: one mutation per refused value
    ('(("category", CATEGORIES), ("materiality", MATERIALITIES))', '(("materiality", MATERIALITIES),)', "[['category', CATEGORIES], ['materiality', MATERIALITIES]]", "[['materiality', MATERIALITIES]]"),
    ('(("category", CATEGORIES), ("materiality", MATERIALITIES))', '(("category", CATEGORIES),)', "[['category', CATEGORIES], ['materiality', MATERIALITIES]]", "[['category', CATEGORIES]]"),
    ('not TIMESTAMP.fullmatch(e["detected"])', "False", "!TIMESTAMP.test(e.detected)", "false"),
    ('not TIMESTAMP.fullmatch(e["detected"])', 'not TIMESTAMP.match(e["detected"])', None, None),
    ('r["state"] not in REVIEW_STATES', "False", "!REVIEW_STATES.includes(r.state)", "false"),
    ('REVIEW_STATES = ("PROPOSED",)', 'REVIEW_STATES = ("PROPOSED", "APPROVED")', "REVIEW_STATES = ['PROPOSED']", "REVIEW_STATES = ['PROPOSED','APPROVED']"),
    ('and not HEX64.fullmatch(artifacts["briefingSha256"])', "and False", "!SHA256.test(brief)", "false"),
    ('and not HEX64.fullmatch(artifacts["briefingSha256"])', 'and not HEX64.match(artifacts["briefingSha256"])', None, None),
    ('row["schema"] not in INPUT_SCHEMAS', "False", "!INPUT_SCHEMAS.includes(r.schema)", "false"),
    ('INPUT_SCHEMAS = ("VALID", "INVALID")', 'INPUT_SCHEMAS = ("VALID",)', "INPUT_SCHEMAS = ['VALID','INVALID']", "INPUT_SCHEMAS = ['VALID']"),
    ('CATEGORIES = ("Allocation",', 'CATEGORIES = ("allocation", "Allocation",', "CATEGORIES = ['Allocation',", "CATEGORIES = ['allocation','Allocation',"),
    ('MATERIALITIES = ("HIGH", "MEDIUM", "LOW")', 'MATERIALITIES = ("HIGH", "MEDIUM", "LOW", "CRITICAL")', "MATERIALITIES = ['HIGH','MEDIUM','LOW']", "MATERIALITIES = ['HIGH','MEDIUM','LOW','CRITICAL']"),
]
SCHEMA = "contract/run_output.v3.schema.json"
SCHEMA_CHECK = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", "contract/tests/test_contract_v3.py", "-k",
                "schema_is_closed or one_table_in_the_schema"]
# (schema text, its replacement); the first is a control
SCHEMA_MUTATIONS = [
    ('"const": "PROPOSED"', '"const": "PROPOSED"'),
    ('"const": "PROPOSED"', '"enum": ["PROPOSED", "APPROVED"]'),
    ('"Compliance",\n              "Manager Oversight"', '"Compliance",\n              "Other",\n              "Manager Oversight"'),
    ('"materiality": {\n            "enum": [\n              "HIGH",', '"materiality": {\n            "enum": [\n              "CRITICAL",\n              "HIGH",'),
    ('"^[0-9a-f]{64}(?![\\\\s\\\\S])"', '"^[0-9a-f]{64}$"'),
    ('(UTC|Z)(?![\\\\s\\\\S])"', '(UTC|Z)$"'),
    ('"VALID",\n              "INVALID"', '"VALID",\n              "INVALID",\n              "PARTIAL"'),
]


def jobs():
    for n, (py, py_new, js, js_new) in enumerate(MUTATIONS):
        yield "py", n, PY, py, py_new
        if js is not None:
            yield "js", n, JS, js, js_new
    for n, (old, new) in enumerate(SCHEMA_MUTATIONS):
        yield "schema", n, SCHEMA, old, new


def run(job):
    kind, n, name, old, new = job
    folder = Path(tempfile.mkdtemp())
    try:
        for part in ("src", "contract", "frontend/src"):
            shutil.copytree(ROOT / part, folder / part, ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
        shutil.copy(ROOT / "pyproject.toml", folder)
        text = (folder / name).read_text(encoding="utf-8")
        if old not in text:
            return kind, n, "NOT FOUND", old
        (folder / name).write_text(text.replace(old, new, 1) if kind != "schema" else text.replace(old, new), encoding="utf-8")
        command = [sys.executable, "-P", *SCHEMA_CHECK] if kind == "schema" else [sys.executable, "-P", "-c", CHECK, kind]
        done = subprocess.run(command, cwd=folder, capture_output=True, text=True, env=ENV)
        if kind == "schema":
            return kind, n, "SURVIVED" if done.returncode == 0 else "KILLED", (done.stdout.strip().splitlines() or ["?"])[-1][:110]
        lines = done.stdout.strip().splitlines()
        why = json.loads(lines[-1])[:1] if lines and lines[-1].startswith("[") else ["crash: " + (done.stderr.strip().splitlines() or ["?"])[-1][:110]]
        return kind, n, "SURVIVED" if done.returncode == 0 else "KILLED", (why or [old.strip()[:80]])[0]
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    bad = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for kind, n, result, why in pool.map(run, jobs()):
            expected = "SURVIVED" if n == 0 else "KILLED"
            bad += result != expected
            print(f"{kind} {n:3} {result:9} {'control' if n == 0 else why}{'' if result == expected else '   <-- NOT EXPECTED'}", flush=True)
    print(f"{sum(1 for _ in jobs()) - 3} mutations and 3 controls: {'as expected' if not bad else f'{bad} not as expected'}")
    return 1 if bad else 0


if __name__ == "__main__":
    import os
    ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}
    sys.exit(main())
