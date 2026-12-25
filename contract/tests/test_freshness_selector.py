"""D2, contract 2.2 security patch (22 Dec 2026): validationPolicy.freshnessAppliesTo fails closed.

Valid only when absent (meaning "all"), the text "all", or a non-empty array of known input kinds. Every other value is a
structure error with the same path and code in the Python validator and the browser rules, and the JSON schema agrees.
Before the patch, any text other than "all" exempted every input from the age check in both validators (review run B:
2020 data, DATA_QUALITY_CLEARED). Each case below runs in all three.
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
}
VALID = {"absent": ABSENT, "all": "all", "one kind": ["portfolio"], "every kind": list(contract.INPUT_KINDS)}


def with_selector(value, stale: str | None = None):
    d = copy.deepcopy(BASE)
    if value is ABSENT:
        d["validationPolicy"].pop("freshnessAppliesTo", None)
    else:
        d["validationPolicy"]["freshnessAppliesTo"] = value
    if stale:  # one input dated 2020: older than any freshness limit
        next(i for i in d["inputs"] if i["file"] == stale)["asOf"] = "2020-01-01 00:00 UTC"
    return d


CASES = {**{f"invalid: {k}": with_selector(v) for k, v in INVALID.items()},
         **{f"valid: {k}": with_selector(v) for k, v in VALID.items()},
         "run B: none with 2020 data": with_selector("none", stale="policy.csv"),
         "listed kind stale": with_selector(["policy"], stale="policy.csv"),
         "unlisted kind stale is exempt": with_selector(["portfolio"], stale="policy.csv"),
         "all with stale data": with_selector("all", stale="policy.csv")}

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


def test_a_listed_kind_is_age_checked_and_the_others_are_exempt(js):
    listed, unlisted = python_view(CASES["listed kind stale"]), python_view(CASES["unlisted kind stale is exempt"])
    assert listed["state"] == "BLOCKED_DATA_QUALITY" and listed["fresh"]["policy.csv"] == "FAIL"
    assert listed["fresh"]["portfolio.csv"] == "EXEMPT"
    assert unlisted["fresh"]["policy.csv"] == "EXEMPT" and unlisted["fresh"]["portfolio.csv"] == "PASS"
    assert python_view(CASES["all with stale data"])["state"] == "BLOCKED_DATA_QUALITY"
    for case in ("listed kind stale", "unlisted kind stale is exempt", "all with stale data"):
        py = python_view(CASES[case])
        assert js[case]["state"] == py["state"] and js[case]["fresh"] == py["fresh"]


def test_the_engine_writes_a_valid_selector():
    assert contract.freshness_selector_valid(BASE["validationPolicy"])
    assert BASE["validationPolicy"]["freshnessAppliesTo"] == "all"
