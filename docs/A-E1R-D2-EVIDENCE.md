# A-E1R evidence: the D2 regression reproduced before the fix and rejected after it

27 December 2026. Owner directive of 27 December 2026 (lot A-E1R): "Reproduire le défaut avant correction et démontrer
son rejet après correction." The fix itself was committed as `6de8866` under the earlier lot name A-E3; history is not
rewritten. This file keeps the reproduction and its output. Synthetic data only (`contract/examples/valid_with_findings.json`).

## How it was run

The script reads the Python validator, the browser rules and the JSON schema of each commit with `git show` into a
scratch folder and runs the same five cases through each. It writes nothing in the repository. Run with
`python -I reproduce_d2.py <repo> <scratch folder>` (Python 3.12, Node, `jsonschema`), on 27 December 2026, with the
repository at `080146a` (the fix of `6de8866` included; `contract/` unchanged since).

- **before**: `f981086`, the head after lot A-E1, which accepted a non-empty array of known kinds;
- **after**: the current head, which accepts only an absent selector or `"all"`;
- **reference**: `5db99c6`, before any patch, which refused every array as a wrong type.

```python
"""A-E1R evidence: D2 regression before (f981086) and after (HEAD) the fix, Python and browser validators, and schema.

Usage: python -I reproduce_d2.py <repo> <outdir>. Reads each validator with `git show <commit>:<path>`; writes nothing in the repo.
"""
import copy, importlib.util, json, subprocess, sys
from pathlib import Path

repo, out = Path(sys.argv[1]), Path(sys.argv[2])
COMMITS = {"before (f981086, A-E1)": "f981086", "after (HEAD, A-E1R)": "HEAD", "reference (5db99c6, before A-E1)": "5db99c6"}
base = json.loads((repo / "contract/examples/valid_with_findings.json").read_text(encoding="utf-8"))
CSV = ("portfolio.csv", "policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")
KINDS = ["portfolio", "policy", "liquidity", "managers", "compliance", "meta"]


def case(selector, stale=(), only_portfolio=False):
    d = copy.deepcopy(base)
    d["validationPolicy"]["freshnessAppliesTo"] = selector
    for i in d["inputs"]:
        if i["file"] in stale:
            i["asOf"] = "2020-01-01 00:00 UTC"
    if only_portfolio:
        d["inputs"] = [i for i in d["inputs"] if i["file"] == "portfolio.csv"]
        d["manifest"]["inputsHashed"] = d["manifest"]["verified"] = 1
    return d


CASES = {
    'D2: ["meta"], five CSV files dated 2020-01-01': case(["meta"], CSV),
    'D2: ["portfolio"], policy.csv dated 2020-01-01': case(["portfolio"], ("policy.csv",)),
    "D2: list of all six kinds": case(KINDS),
    'control: "all", five CSV files dated 2020-01-01': case("all", CSV),
    'known 2.2 limit: "all", only portfolio.csv listed': case("all", only_portfolio=True),
}
NODE = r"""const r=require(process.argv[1]);const c=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));
const o={};for(const[k,d]of Object.entries(c)){const v=r.evaluate(d);o[k]={state:v.state,structure:v.structure_errors};}
process.stdout.write(JSON.stringify(o));"""
out.mkdir(parents=True, exist_ok=True)
(out / "cases.json").write_text(json.dumps(CASES), encoding="utf-8")
lines = []
for label, commit in COMMITS.items():
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", commit], capture_output=True, text=True, check=True).stdout.strip()
    py, js, schema = out / f"v_{sha}.py", out / f"r_{sha}.js", out / f"s_{sha}.json"
    for path, src in ((py, "contract/validate_contract.py"), (js, "frontend/src/contract_rules.js"), (schema, "contract/run_output.schema.json")):
        path.write_bytes(subprocess.run(["git", "-C", str(repo), "show", f"{sha}:{src}"], capture_output=True, check=True).stdout)
    spec = importlib.util.spec_from_file_location(f"v_{sha}", py)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    node = json.loads(subprocess.run(["node", "-e", NODE, str(js), str(out / "cases.json")], capture_output=True, text=True, check=True).stdout)
    try:
        import jsonschema
        validator = jsonschema.Draft202012Validator(json.loads(schema.read_text(encoding="utf-8")))
    except ImportError:
        validator = None
    lines.append(f"== {label}: {sha}")
    for name, d in CASES.items():
        r = mod.validate(d)
        codes = sorted({e.get("code", e["path"]) for e in r["structure_errors"]})
        exempt = sorted(c["file"] for c in r["inputs"] if c["freshness"] == "EXEMPT")
        sel_ok = "n/a" if validator is None else ("refused" if any(list(e.absolute_path) == ["validationPolicy", "freshnessAppliesTo"] for e in validator.iter_errors(d)) else "allowed")
        lines.append(f"  {name}\n    python: {r['state']}{' ' + str(codes) if codes else ''}{' EXEMPT=' + str(exempt) if exempt else ''}"
                     f"\n    browser: {node[name]['state']}\n    schema (selector): {sel_ok}")
text = "\n".join(lines)
print(text)
(out / "reproduction.txt").write_text(text + "\n", encoding="utf-8")
```

## Output, verbatim

```text
== before (f981086, A-E1): f981086
  D2: ["meta"], five CSV files dated 2020-01-01
    python: DATA_QUALITY_CLEARED EXEMPT=['compliance.csv', 'liquidity.csv', 'managers.csv', 'policy.csv', 'portfolio.csv']
    browser: DATA_QUALITY_CLEARED
    schema (selector): allowed
  D2: ["portfolio"], policy.csv dated 2020-01-01
    python: DATA_QUALITY_CLEARED EXEMPT=['compliance.csv', 'liquidity.csv', 'managers.csv', 'meta.json', 'policy.csv']
    browser: DATA_QUALITY_CLEARED
    schema (selector): allowed
  D2: list of all six kinds
    python: DATA_QUALITY_CLEARED
    browser: DATA_QUALITY_CLEARED
    schema (selector): allowed
  control: "all", five CSV files dated 2020-01-01
    python: BLOCKED_DATA_QUALITY
    browser: BLOCKED_DATA_QUALITY
    schema (selector): allowed
  known 2.2 limit: "all", only portfolio.csv listed
    python: DATA_QUALITY_CLEARED
    browser: DATA_QUALITY_CLEARED
    schema (selector): allowed
== after (HEAD, A-E1R): 080146a
  D2: ["meta"], five CSV files dated 2020-01-01
    python: REJECTED ['FRESHNESS_SELECTOR_INVALID']
    browser: REJECTED
    schema (selector): refused
  D2: ["portfolio"], policy.csv dated 2020-01-01
    python: REJECTED ['FRESHNESS_SELECTOR_INVALID']
    browser: REJECTED
    schema (selector): refused
  D2: list of all six kinds
    python: REJECTED ['FRESHNESS_SELECTOR_INVALID']
    browser: REJECTED
    schema (selector): refused
  control: "all", five CSV files dated 2020-01-01
    python: BLOCKED_DATA_QUALITY
    browser: BLOCKED_DATA_QUALITY
    schema (selector): allowed
  known 2.2 limit: "all", only portfolio.csv listed
    python: DATA_QUALITY_CLEARED
    browser: DATA_QUALITY_CLEARED
    schema (selector): allowed
== reference (5db99c6, before A-E1): 5db99c6
  D2: ["meta"], five CSV files dated 2020-01-01
    python: REJECTED ['validationPolicy.freshnessAppliesTo']
    browser: REJECTED
    schema (selector): allowed
  D2: ["portfolio"], policy.csv dated 2020-01-01
    python: REJECTED ['validationPolicy.freshnessAppliesTo']
    browser: REJECTED
    schema (selector): allowed
  D2: list of all six kinds
    python: REJECTED ['validationPolicy.freshnessAppliesTo']
    browser: REJECTED
    schema (selector): allowed
  control: "all", five CSV files dated 2020-01-01
    python: BLOCKED_DATA_QUALITY
    browser: BLOCKED_DATA_QUALITY
    schema (selector): allowed
  known 2.2 limit: "all", only portfolio.csv listed
    python: DATA_QUALITY_CLEARED
    browser: DATA_QUALITY_CLEARED
    schema (selector): allowed
```

## Reading
- **Defect reproduced before the fix:** at `f981086`, `["meta"]` with the five CSV files dated 2020-01-01 is
  `DATA_QUALITY_CLEARED` in Python and in the browser rules, every CSV file `EXEMPT`; `["portfolio"]` clears a
  `policy.csv` from 2020; the schema allows both.
- **Rejected after the fix:** the three arrays are `REJECTED` with `FRESHNESS_SELECTOR_INVALID` in Python and in the
  browser rules, and the schema refuses them.
- **Control:** `"all"` with the same stale files is `BLOCKED_DATA_QUALITY` at every commit: the age check itself is
  unchanged.
- **Historical limit, unchanged:** a file listing only `portfolio.csv` is `DATA_QUALITY_CLEARED` at every commit. Contract
  2.2 does not require the six inputs to be listed, so that state is not proof of a complete review
  (`data-contract.md`, "Historical limit: incomplete manifests"). Contract 3.0 is to reject it (B1, proposed).
- The same cases run in the test suite: `contract/tests/test_freshness_selector.py`.
