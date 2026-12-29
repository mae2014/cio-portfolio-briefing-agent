"""2.x files read by the 3.0 reader (docs/CONTRACT-3.0-SPEC.md, sections 9 and 10; groups 2, 3, 4 and 5, reader part).

contract/cases/history holds genuine files of earlier versions (README.md there) and the reports that the 2.2 validator
of 21130b4 gave for them. The 3.0 reader must give the same reports, except the differences listed in section 9.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from v3_support import CASES, NODE, ROOT, comparable, javascript_views, python_views  # noqa: E402

from cio_agent import contract_v3 as v3  # noqa: E402

HISTORY = ROOT / "contract" / "cases" / "history"
EXPECTED = json.loads((HISTORY / "expected.json").read_text(encoding="utf-8"))
UNDATED = "server-5db99c6-undated.json"
CSV = ["policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"]
needs_node = pytest.mark.skipif(NODE is None, reason="node not installed")
BASE = json.loads((HISTORY / "run-21130b4.json").read_text(encoding="utf-8"))


def both(texts, folder):
    python, browser = python_views(texts), javascript_views(texts, folder)
    assert [comparable(p) for p in python] == [comparable(b) for b in browser]
    return python


def test_the_22_validator_has_not_changed_since_21130b4():
    digest = hashlib.sha256((ROOT / "contract" / "validate_contract.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert digest == "af6aaf0852714f2bb5167a794b9f88d82c690e94984e9dd421ea33432a333547"
    digest = hashlib.sha256((ROOT / "frontend" / "src" / "contract_rules.js").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert digest == "0408105e7d16d19568ac5f256e7e9a123436dc7ec9271471ef785e03d17e02fb"


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_same_report_as_the_22_validator_except_the_listed_differences(name):
    raw = (HISTORY / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED[name]["sha256"]
    report, before = v3.validate_bytes(raw), copy.deepcopy(EXPECTED[name]["report"])
    if name == UNDATED:                                    # difference 6, O-2
        assert before["state"] == "DATA_QUALITY_CLEARED"
        before.update(state="BLOCKED_DATA_QUALITY", data_quality_cleared=False, failing_inputs=CSV)
        for i in before["inputs"]:
            i["computed_status"] = "UNDATED" if i["file"] in CSV else i["computed_status"]
        before["note"] = report["note"]
    assert {k: report[k] for k in before} == before
    assert "date basis not recorded" in report["notes"]
    assert (HISTORY / name).read_bytes() == raw


@needs_node
def test_the_browser_reads_the_same_history(tmp_path):
    views = dict(zip(sorted(EXPECTED), both([(HISTORY / n).read_bytes() for n in sorted(EXPECTED)], tmp_path)))
    blocked = {n for n, v in views.items() if v["state"] != "DATA_QUALITY_CLEARED"}
    assert blocked == {UNDATED} and views[UNDATED]["failing"] == CSV


def test_exit_code_and_words_for_an_undated_file(capsys):
    assert v3.main([str(HISTORY / UNDATED)]) == 3
    out = capsys.readouterr().out
    assert "date basis not recorded" in out and all(f"{f}: date not declared" in out for f in CSV)


def changed(fn, **top):
    d = copy.deepcopy(BASE)
    fn(d)
    d.update(top)
    return d


@needs_node
def test_listed_differences_and_unknown_blocks(tmp_path):
    one = changed(lambda d: d.update(inputs=d["inputs"][:1], manifest={**d["manifest"], "inputsHashed": 1, "verified": 1}))
    big = changed(lambda d: (d["validationPolicy"].update(liquidityFloor=9007199254740992), d["liquidityOpening"].update(
        floor=9007199254740992, status="CONSTRAINT", shortfall=9007199254740992 - d["liquidityOpening"]["cash"]),
        [r.update(floor=9007199254740992, status="CONSTRAINT") for r in d["liquidity"]], d.pop("liquidityStress")))
    big_text = json.dumps(big)
    first = big_text.index('"floor": 9007199254740992', big_text.index('"liquidity": ['))
    big_text = big_text[:first] + '"floor": 9007199254740993' + big_text[first + len('"floor": 9007199254740992'):]
    cases = {
        "2.x with the exposure block": (changed(lambda d: None, economicExposure={}), ["EXPOSURE_SHAPE"]),
        "2.3.0": (changed(lambda d: None, contractVersion="2.3.0"), ["UNSUPPORTED_VERSION"]),
        "2.1.7": (changed(lambda d: None, contractVersion="2.1.7"), ["UNSUPPORTED_VERSION"]),
        "array selector": (changed(lambda d: d["validationPolicy"].update(freshnessAppliesTo=["portfolio"])), ["FRESHNESS_SELECTOR_INVALID"]),
        "only meta, CSV files from 2020": (changed(lambda d: (d["validationPolicy"].update(freshnessAppliesTo=["meta"]), [
            i.update(asOf="2020-01-01 00:00 UTC") for i in d["inputs"][:5]])), ["FRESHNESS_SELECTOR_INVALID"]),
        "exceptions as a number": (changed(lambda d: None, exceptions=5), ["STRUCTURE"]),
        "one input listed": (one, []),
        "an unknown block": (changed(lambda d: None, somethingElse={"a": 1}), []),
    }
    texts = [json.dumps(d).encode() for d, _ in cases.values()] + [big_text.encode()]
    views = dict(zip([*cases, "big"], both(texts, tmp_path)))
    for name, (_, codes) in cases.items():
        assert views[name]["codes"] == codes, name
    assert views["an unknown block"]["warnings"] == ["W08"] and views["an unknown block"]["state"] == "DATA_QUALITY_CLEARED"
    assert views["one input listed"]["state"] == "DATA_QUALITY_CLEARED"
    assert "incomplete input list: 1 of 6 required files listed" in views["one input listed"]["notes"]
    # difference 7: read as the same double, the row floor and the policy floor agree; the 2.2 Python validator saw two
    assert "C07" not in views["big"]["codes"]
    before = v3.rules_2x().validate(json.loads(big_text))
    assert "C07" in [c["id"] for c in before["invariants"] if c["violations"] and c["level"] == "error"]


@needs_node
def test_every_older_test_file_keeps_its_verdict(tmp_path):
    """The 2.2 parity cases and selector cases, through the 3.0 reader: same state, but for the versions now refused."""
    import test_freshness_selector as selector
    import test_rules_js_parity as parity
    cases = {**parity.CASES, **selector.CASES}
    views = dict(zip(cases, both([json.dumps(d).encode() for d in cases.values()], tmp_path)))
    for name, d in cases.items():
        before = v3.rules_2x().validate(d)
        assert views[name]["state"] == before["state"], name
        if d["contractVersion"] != "1.0.0" and not before["structure_errors"]:
            errors = sorted(c["id"] for c in before["invariants"] if c["level"] == "error" and c["violations"])
            assert views[name]["codes"] == errors, name
    assert views["structure: old major"]["codes"] == ["UNSUPPORTED_VERSION"]


def test_3_0_base_files_are_not_mistaken_for_history():
    assert v3.validate_bytes((CASES / "findings.json").read_bytes())["file_version"] == "3.0.0"
