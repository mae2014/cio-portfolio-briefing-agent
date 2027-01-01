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


# ---------- directive F (29 December 2026) ----------
def in_version(version, fn=lambda d: None):
    """BASE relabelled: 2.0 and 2.1 files have no opening block; a 2.0 file keeps its stress scenarios here on purpose."""
    d = copy.deepcopy(BASE)
    d["contractVersion"] = version
    if version != "2.2.0":
        d.pop("liquidityOpening")
    fn(d)
    return json.dumps(d).encode()


@needs_node
@pytest.mark.parametrize("version", ["2.0.0", "2.1.0", "2.2.0"])
def test_an_input_file_name_that_is_an_object_or_a_list_is_structure_on_both_sides(version, tmp_path):
    """Point 1: the 2.2 helper stopped on an object or a list in inputs[].file; the answer is REJECTED, STRUCTURE."""
    texts = [in_version(version, lambda d, v=value: d["inputs"][0].update(file=v)) for value in ({}, [], {"a": 1}, ["portfolio.csv"])]
    assert [(v["state"], v["stage"], v["codes"]) for v in both(texts, tmp_path)] == [("REJECTED", "3", ["STRUCTURE"])] * 4


@needs_node
def test_documented_2x_differences_between_the_two_sides(tmp_path):
    """Point 6, kept as a documented limit (docs/CONTRACT-3.0-LOT1-EVIDENCE.md, section 5): 2.x files are read by the 2.2
    rules of 21130b4, unchanged, and these differences between their Python and browser sides are known. This test
    records them; it fails when one disappears, so that the documentation is updated with it."""
    def first_path(d):
        return d["liquidityStress"][0]["path"][0]

    def zero_inflow_to_false(d):
        next(p for s in d["liquidityStress"] for p in s["path"] if p["inflows"] == 0).update(inflows=False)
    cases = {   # name: (file, Python (state, codes), browser (state, codes))
        "seconds 75 (2.2.0)": (in_version("2.2.0", lambda d: d["reporting"].update(cutoff="2026-11-13 14:00:75 UTC")),
                               ("REJECTED", ["C08"]), ("DATA_QUALITY_CLEARED", [])),
        "severity toString (2.2.0)": (in_version("2.2.0", lambda d: d["exceptions"][0].update(severity="toString")),
                                      ("REJECTED", ["C09"]), ("DATA_QUALITY_CLEARED", [])),
        "severity __proto__ (2.1.0)": (in_version("2.1.0", lambda d: d["exceptions"][0].update(severity="__proto__")),
                                       ("REJECTED", ["C09"]), ("DATA_QUALITY_CLEARED", [])),
        "boolean for a 0 stress inflow (2.2.0)": (in_version("2.2.0", zero_inflow_to_false),
                                                  ("DATA_QUALITY_CLEARED", []), ("REJECTED", ["C14"])),
        # Not named in directive F: a stress path figure missing, or a text the browser reads as the expected figure, in a
        # 2.0 or 2.1 file.
        "stress inflow missing (2.1.0)": (in_version("2.1.0", lambda d: first_path(d).pop("inflows")),
                                          ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        "stress inflow missing (2.0.0)": (in_version("2.0.0", lambda d: first_path(d).pop("inflows")),
                                          ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        "stress inflow as text (2.1.0)": (in_version("2.1.0", lambda d: first_path(d).update(inflows="200000.0")),
                                          ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        # Found by the directive F fuzz, not named in directive F: the same for the outflows and the net flow, and a time
        # ending in a newline, which Python's 2.2 pattern accepts ($ matches before a final newline) and the browser not.
        "stress outflow missing (2.1.0)": (in_version("2.1.0", lambda d: first_path(d).pop("outflows")),
                                           ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        "stress net flow missing (2.1.0)": (in_version("2.1.0", lambda d: first_path(d).pop("netFlow")),
                                            ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        "stress outflow missing (2.0.0)": (in_version("2.0.0", lambda d: first_path(d).pop("outflows")),
                                           ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        "stress net flow missing (2.0.0)": (in_version("2.0.0", lambda d: first_path(d).pop("netFlow")),
                                            ("REJECTED", ["C14"]), ("DATA_QUALITY_CLEARED", [])),
        "cutoff ending in a newline (2.2.0)": (in_version("2.2.0", lambda d: d["reporting"].update(cutoff=d["reporting"]["cutoff"] + "\n")),
                                               ("DATA_QUALITY_CLEARED", []), ("REJECTED", ["C08"])),
    }
    texts = [t for t, _, _ in cases.values()]
    python, browser = python_views(texts), javascript_views(texts, tmp_path)
    for (name, (_, py, js)), p, b in zip(cases.items(), python, browser):
        assert ((p["state"], p["codes"]), (b["state"], b["codes"])) == (py, js), name


@needs_node
@pytest.mark.parametrize("figure", ["inflows", "outflows", "netFlow"])
def test_the_stress_scenario_gap_leaves_2_2_and_3_0_files_alone(tmp_path, figure):
    """Owner, 29 December 2026: the gap above affects 2.0.0 and 2.1.0 only. A figure missing from a stress path gives the
    same verdict on both sides in 2.2.0 (C14) and in 3.0.0 (STRUCTURE). Its correction is a separate lot, before G4."""
    three = json.loads((CASES / "findings.json").read_text(encoding="utf-8"))
    three["liquidityStress"][0]["path"][0].pop(figure)
    texts = [in_version("2.2.0", lambda d: d["liquidityStress"][0]["path"][0].pop(figure)), json.dumps(three).encode()]
    views = both(texts, tmp_path)
    assert [(v["state"], v["codes"]) for v in views] == [("REJECTED", ["C14"]), ("REJECTED", ["STRUCTURE"])]


TWO_X = json.loads((HISTORY / "cases_2x.json").read_text(encoding="utf-8"))


@needs_node
def test_2x_cases_imported_from_the_first_lot_1_version(tmp_path):
    """Directive F: the 2.x cases of 5e4f600 that fit this version, with their hand-written expectations, on both sides."""
    from v3_support import apply
    texts = [apply(json.loads((HISTORY / TWO_X["bases"][c["base"]]).read_text(encoding="utf-8")), c["ops"]).encode() for c in TWO_X["cases"]]
    for case, view in zip(TWO_X["cases"], both(texts, tmp_path)):
        assert {k: view[k] for k in case["expect"]} == case["expect"], case["name"]
