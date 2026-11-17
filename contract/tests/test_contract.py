"""Contract tests: reference scenarios (generated from real engine runs) must produce the expected verdicts.

Regenerate the examples with ``python contract/examples/regenerate.py`` after any engine or contract change.
"""

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from validate_contract import main, validate  # noqa: E402

EXAMPLES = HERE.parent / "examples"


def load(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def failing(report, level):
    return {c["id"] for c in report["invariants"] if c["level"] == level and c["violations"]}


def test_real_engine_run_with_findings_is_cleared():
    r = validate(load("valid_with_findings.json"))
    assert r["contract_accepted"] and r["data_quality_cleared"] and r["state"] == "DATA_QUALITY_CLEARED"
    assert failing(r, "error") == set() and failing(r, "warning") == set()


def test_zero_exceptions_is_a_legitimate_result():
    d = load("zero_exceptions.json")
    assert d["exceptions"] == [] and d["reviewQueue"] == []
    r = validate(d)
    assert r["state"] == "DATA_QUALITY_CLEARED"


def test_stale_inputs_are_accepted_for_inspection_but_blocked():
    r = validate(load("stale_inputs.json"))
    assert r["contract_accepted"] and not r["data_quality_cleared"] and r["state"] == "BLOCKED_DATA_QUALITY"
    assert set(r["failing_inputs"]) == {"liquidity.csv", "managers.csv"}


def test_corrupted_file_is_rejected_with_the_right_rules():
    r = validate(load("corrupted.json"))
    assert not r["contract_accepted"] and r["state"] == "REJECTED"
    assert {"C02", "C06", "C07", "C08"} <= failing(r, "error")


def test_structure_errors_reject_before_invariants():
    d = load("valid_with_findings.json")
    del d["liquidity"]
    d["policy"][0]["current"] = "25"
    r = validate(d)
    assert not r["contract_accepted"]
    assert {e["path"] for e in r["structure_errors"]} >= {"liquidity", "policy[0].current"}


def test_old_major_version_is_rejected():
    d = load("valid_with_findings.json")
    d["contractVersion"] = "1.0.0"
    assert "contractVersion" in {e["path"] for e in validate(d)["structure_errors"]}


def test_target_allocations_must_sum_to_100():
    d = load("valid_with_findings.json")
    d["policy"][0]["target"] += 1
    d["policy"][0]["drift"] -= 1           # keep C12 consistent so only C11 fires
    r = validate(d)
    assert "C11" in failing(r, "error") and "C06" not in failing(r, "error")


def test_rounding_within_tolerance_is_accepted():
    d = load("valid_with_findings.json")
    first = d["policy"][0]
    first["current"] += 0.2                # 6 decimals in exports, 5 sleeves -> tolerance 0.25 pp
    first["drift"] += 0.2
    assert "C06" not in failing(validate(d), "error")
    first["current"] += 0.1
    first["drift"] += 0.1
    assert "C06" in failing(validate(d), "error")


def test_allocation_status_must_match_engine_rule():
    d = load("valid_with_findings.json")
    pe = next(p for p in d["policy"] if p["asset"] == "Private Equity")
    pe["status"] = "OK"                    # 25% against a 22% maximum is a BREACH under the engine's rule
    assert "C12" in failing(validate(d), "error")


def test_liquidity_must_be_cumulative_and_status_consistent():
    d = load("valid_with_findings.json")
    d["liquidity"][0]["status"] = "OK"     # 2.2M projected cash against a 5M floor
    assert "C07" in failing(validate(d), "error")


def test_unverified_hash_blocks_data_quality():
    d = copy.deepcopy(load("valid_with_findings.json"))
    d["inputs"][0]["sha256Verified"] = False
    r = validate(d)
    assert r["contract_accepted"] and r["state"] == "BLOCKED_DATA_QUALITY"


def test_exit_codes_separate_contract_from_data_quality():
    ex = str(EXAMPLES)
    assert main([f"{ex}/valid_with_findings.json"]) == 0
    assert main([f"{ex}/zero_exceptions.json"]) == 0
    assert main([f"{ex}/stale_inputs.json"]) == 3
    assert main([f"{ex}/stale_inputs.json", "--inspect"]) == 0
    assert main([f"{ex}/corrupted.json"]) == 1
    assert main([f"{ex}/does_not_exist.json"]) == 2


def test_json_schema_agrees_with_examples():
    jsonschema = __import__("pytest").importorskip("jsonschema")
    schema = json.loads((HERE.parent / "run_output.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    for name in ("valid_with_findings.json", "zero_exceptions.json", "stale_inputs.json"):
        errors = [e.message for e in validator.iter_errors(load(name))]
        assert errors == [], (name, errors)
    # the corrupted example violates C08 (timestamp format), which the schema pattern also catches
    assert any("does not match" in e.message for e in validator.iter_errors(load("corrupted.json")))


def test_stress_scenarios_must_be_the_scaled_base_forecast():
    d = load("valid_with_findings.json")
    assert d["liquidityStress"], "sample config defines scenarios"
    d["liquidityStress"][0]["path"][1]["projectedCash"] += 500_000   # no longer cumulative
    d["liquidityStress"][0]["lowestCash"] += 500_000                 # hide it in the summary too
    assert "C14" in failing(validate(d), "error")
    d = load("valid_with_findings.json")
    d["liquidityStress"][2]["fundingGap"] = 0                        # understate the gap
    assert "C14" in failing(validate(d), "error")


def test_files_without_stress_block_are_still_accepted():
    d = load("valid_with_findings.json")
    del d["liquidityStress"]
    d["contractVersion"] = "2.0.0"
    assert validate(d)["state"] == "DATA_QUALITY_CLEARED"
