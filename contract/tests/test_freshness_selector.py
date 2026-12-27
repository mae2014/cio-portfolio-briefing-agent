"""D2, contract 2.2 security patch: validationPolicy.freshnessAppliesTo fails closed.

Valid only when absent (meaning "all") or the text "all". Every other value, every array included, is a structure error
with the same path and code in the Python validator and the browser rules, and the JSON schema agrees. Before the patch,
any text other than "all" exempted every input from the age check in both validators (review run B: 2020 data,
DATA_QUALITY_CLEARED). A-E1 (1245955) accepted a non-empty array of known kinds; that still exempted the unlisted kinds
(["meta"] cleared five CSV files from 2020), so it was withdrawn by A-E1R (L3-5, owner decision of 27 Dec 2026).
Each case below runs in all three.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RULES_JS = ROOT / "frontend" / "src" / "contract_rules.js"
_spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contract)
NODE = shutil.which("node")
BASE = json.loads((ROOT / "contract" / "examples" / "valid_with_findings.json").read_text(encoding="utf-8"))
PATH = "validationPolicy.freshnessAppliesTo"
CODE = "FRESHNESS_SELECTOR_INVALID"
ABSENT = object()

INVALID = {
    "none": "none", "empty text": "", "ALL upper case": "ALL", "padded all": " all", "empty array": [],
    "unknown kind": ["unknown"], "known and unknown": ["portfolio", "unknown"], "kind with extension": ["policy.csv"],
    "number": 1, "null": None, "true": True, "object": {"all": True}, "array of numbers": [1], "nested array": [["policy"]],
    "array with null": ["policy", None],
    # A-E1R: arrays of known kinds were valid under A-E1; they are now refused, whatever they list
    "one kind": ["portfolio"], "only meta": ["meta"],
    "every kind": ["portfolio", "policy", "liquidity", "managers", "compliance", "meta"],
}
VALID = {"absent": ABSENT, "all": "all"}
CSV_KINDS = ("portfolio.csv", "policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")


def with_selector(value, stale=None):
    d = copy.deepcopy(BASE)
    if value is ABSENT:
        d["validationPolicy"].pop("freshnessAppliesTo", None)
    else:
        d["validationPolicy"]["freshnessAppliesTo"] = value
    for name in ((stale,) if isinstance(stale, str) else stale or ()):   # dated 2020: older than any freshness limit
        next(i for i in d["inputs"] if i["file"] == name)["asOf"] = "2020-01-01 00:00 UTC"
    return d


CASES = {**{f"invalid: {k}": with_selector(v) for k, v in INVALID.items()},
         **{f"valid: {k}": with_selector(v) for k, v in VALID.items()},
         "run B: none with 2020 data": with_selector("none", stale="policy.csv"),
         "listed kind stale": with_selector(["policy"], stale="policy.csv"),
         "unlisted kind stale is exempt": with_selector(["portfolio"], stale="policy.csv"),
         "L3-5: only meta, five CSV files from 2020": with_selector(["meta"], stale=CSV_KINDS),
         "all with stale data": with_selector("all", stale="policy.csv"),
         "absent with five CSV files from 2020": with_selector(ABSENT, stale=CSV_KINDS)}

NODE_RUNNER = r"""
const rules = require(process.argv[1]);
const cases = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const out = {};
for (const [name, d] of Object.entries(cases)) {
  const schema = rules.checkSchema(d).map(e => ({path: e.p, message: e.m, code: e.c || null}));
  const verdict = rules.evaluate(d);
  const fresh = schema.length ? {} : Object.fromEntries(rules.checkInputs(d).map(c => [c.file, c.fresh]));
  out[name] = {state: verdict.state, schema, fresh};
}
process.stdout.write(JSON.stringify(out));
"""


def python_view(d):
    r = contract.validate(d)
    return {"state": r["state"],
            "schema": [{"path": e["path"], "message": e["message"], "code": e.get("code")} for e in r["structure_errors"]],
            "fresh": {c["file"]: c["freshness"] for c in r["inputs"]}}


@pytest.fixture(scope="module")
def js(tmp_path_factory):
    if NODE is None:
        pytest.skip("node not installed")
    path = tmp_path_factory.mktemp("selector") / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    run = subprocess.run([NODE, "-e", NODE_RUNNER, str(RULES_JS), str(path)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@pytest.fixture(scope="module")
def schema_validator():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "contract" / "run_output.schema.json").read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema)


@pytest.mark.parametrize("name", list(INVALID))
def test_an_invalid_selector_is_a_structure_error_everywhere(js, schema_validator, name):
    case = f"invalid: {name}"
    py = python_view(CASES[case])
    expected = [{"path": PATH, "message": contract.FRESHNESS_SELECTOR_MESSAGE, "code": CODE}]
    assert py["state"] == "REJECTED" and py["schema"] == expected
    assert js[case]["state"] == "REJECTED" and js[case]["schema"] == expected     # same path, words and code
    assert any(list(e.absolute_path) == ["validationPolicy", "freshnessAppliesTo"]
               for e in schema_validator.iter_errors(CASES[case]))


@pytest.mark.parametrize("name", list(VALID))
def test_a_valid_selector_is_accepted_everywhere(js, schema_validator, name):
    case = f"valid: {name}"
    py = python_view(CASES[case])
    assert py["state"] == "DATA_QUALITY_CLEARED" and py["schema"] == []
    assert js[case]["state"] == py["state"] and js[case]["schema"] == [] and js[case]["fresh"] == py["fresh"]
    assert not [e for e in schema_validator.iter_errors(CASES[case]) if "freshnessAppliesTo" in list(e.absolute_path)]


def test_run_b_no_longer_clears_2020_data(js):
    """The review's run B: "none" used to exempt every input and clear 2020 data. It is now rejected in both."""
    py = python_view(CASES["run B: none with 2020 data"])
    assert py["state"] == "REJECTED" and js["run B: none with 2020 data"]["state"] == "REJECTED"


def test_an_array_of_kinds_is_refused_and_exempts_nothing(js, schema_validator):
    """A-E1R (L3-5). Under A-E1 a listed kind was age-checked and the others EXEMPT, so ["portfolio"] cleared a policy.csv
    from 2020 and ["meta"] cleared five CSV files from 2020 (DATA_QUALITY_CLEARED at f981086). Every array is now
    REJECTED in Python, the browser rules and the schema."""
    for case in ("listed kind stale", "unlisted kind stale is exempt", "L3-5: only meta, five CSV files from 2020"):
        py = python_view(CASES[case])
        assert py["state"] == "REJECTED" and [e["code"] for e in py["schema"]] == [CODE], case
        assert js[case]["state"] == "REJECTED" and js[case]["schema"] == py["schema"], case
        assert any(list(e.absolute_path) == ["validationPolicy", "freshnessAppliesTo"]
                   for e in schema_validator.iter_errors(CASES[case])), case


def test_without_a_selector_every_input_is_age_checked(js):
    for case in ("all with stale data", "absent with five CSV files from 2020"):
        py = python_view(CASES[case])
        assert py["state"] == "BLOCKED_DATA_QUALITY" and "EXEMPT" not in py["fresh"].values(), case
        assert js[case]["state"] == py["state"] and js[case]["fresh"] == py["fresh"], case
    assert sorted(python_view(CASES["absent with five CSV files from 2020"])["fresh"].items()) == sorted(
        {**{n: "FAIL" for n in CSV_KINDS}, "meta.json": "PASS"}.items())


def test_the_engine_writes_a_valid_selector():
    assert contract.freshness_selector_valid(BASE["validationPolicy"])
    assert BASE["validationPolicy"]["freshnessAppliesTo"] == "all"
