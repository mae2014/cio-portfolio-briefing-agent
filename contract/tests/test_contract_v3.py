"""Contract 3.0.0, lot 1 (docs/CONTRACT-3.0-SPEC.md, section 11: groups 2, 3, 5, 9, 10, 11, 16, 17, the pointers of 13 and
the states of 6 that a file alone shows). Every file goes, byte for byte, to the Python validator and to the browser module.

Expected results: contract/cases/v3/cases.json and the table below, written by hand from the specification. The cases whose
list depends on O-4 (exact weight in C10 and C12) belong to lot 3.
"""

from __future__ import annotations

import copy
import json
import re
import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
import v3_support as support  # noqa: E402
from v3_support import CASES, NODE, ROOT, comparable, javascript_views, python_views, upgrade  # noqa: E402

from cio_agent import contract_v3 as v3  # noqa: E402

needs_node = pytest.mark.skipif(NODE is None, reason="node not installed")
LIBRARY = support.shared_cases()
FINDINGS = json.loads((CASES / "findings.json").read_text(encoding="utf-8"))
LIMITS = json.loads((CASES / "limits.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((ROOT / "contract" / "run_output.v3.schema.json").read_text(encoding="utf-8"))


def raw(d) -> bytes:
    return json.dumps(d).encode("utf-8")


def both(texts, folder):
    python, browser = python_views(texts), javascript_views(texts, folder)
    for i, (p, j) in enumerate(zip(python, browser)):
        assert comparable(p) == comparable(j), (i, texts[i][:200])
    return python


# ---------- the shared library ----------
@pytest.fixture(scope="module")
def browser_views(tmp_path_factory):
    texts = [c["text"].encode("utf-8") for c in LIBRARY.values()]
    return dict(zip(LIBRARY, javascript_views(texts, tmp_path_factory.mktemp("cases"))))


@pytest.mark.parametrize("name", list(LIBRARY))
def test_shared_case_in_python(name):
    case = LIBRARY[name]
    got = python_views([case["text"].encode("utf-8")])[0]
    assert {k: got[k] for k in case["expect"]} == case["expect"], got["paths"]


@needs_node
@pytest.mark.parametrize("name", list(LIBRARY))
def test_shared_case_in_the_browser_module(browser_views, name):
    case, got = LIBRARY[name], browser_views[name]
    assert {k: got[k] for k in case["expect"]} == case["expect"], got["paths"]
    assert comparable(got) == comparable(python_views([case["text"].encode("utf-8")])[0])


# Codes of section 8 with no case in lot 1: SOURCE_MISMATCH needs the source folder (lot 3); the three register codes are
# not validator verdicts (lot 2); W08 exists in 2.x files only (below).
ELSEWHERE = {"SOURCE_MISMATCH", "REVIEW_NOT_CLEARED", "APPROVED_NOT_CLEARED", "APPROVED_UNDER_2X"}


def test_every_code_of_the_check_table_has_a_case():
    spec = (ROOT / "docs" / "CONTRACT-3.0-SPEC.md").read_text(encoding="utf-8")
    table = spec.split("## 8. Check table")[1].split("**Order and parity")[0]
    codes = set(re.findall(r"^\| `([A-Z0-9_]+)` \|", table, re.M))
    assert len(codes) == 30
    seen = {c for case in LIBRARY.values() for c in case["expect"]["codes"] + case["expect"]["warnings"]}
    seen |= {c for codes_17 in RELABELLED.values() for c in codes_17}
    assert codes - ELSEWHERE - seen == set()
    assert {f"C{n:02}" for n in range(1, 16)} - seen == set()
    assert {"W01", "W02", "W03", "W04", "W05", "W06", "W10"} - seen == set()
    assert seen - codes - {f"C{n:02}" for n in range(1, 16)} - {"W01", "W02", "W03", "W04", "W05", "W06", "W10"} == set()


# ---------- group 17: every 2.2 rejection, relabelled 3.0.0 ----------
RELABELLED = {
    "corrupted.json": ["C08"], "C01 duplicate exception": ["C01"], "C02 broken link": ["C02"], "C03 foreign run": ["C03"],
    "C04 approved run": ["C04"], "C05 band order": ["C05"], "C06 current sum": ["C06"], "C07 status vs floor": ["C07"],
    "C08 timestamp": ["C08"], "C09 unknown severity": ["C09"], "C10 concentration": ["C10"], "C11 target sum": ["C11"],
    "C12 status": ["C12"], "C13 hash": ["C13"], "C14 stress gap": ["C14"], "C14 stress path": ["C14"],
    "structure: missing block": ["STRUCTURE"], "structure: wrong type": ["STRUCTURE"],
    "structure: 2.2 file without opening": ["STRUCTURE"], "structure: opening of the wrong type": ["STRUCTURE"],
    "C15 opening not on the cutoff date": ["C15"], "C15 negative shortfall": ["C15"],
    "cash exactly on the floor (cents)": ["C07"], "C15 opening status": ["C15"],
    "C15 opening cash": ["C07", "C14", "C15"],            # the forecast and the scenarios start from that cash
    "C14 opening gap ignored": ["C14"],
}


def relabelled_cases():
    import test_rules_js_parity as old
    rejected = {n: d for n, d in old.CASES.items() if old.contract.validate(d)["state"] == "REJECTED"}
    rejected.pop("structure: old major")                   # its only fault is the version that relabelling replaces
    return {n: upgrade(d, None if n == "C14 opening gap ignored" else FINDINGS["economicExposure"]) for n, d in rejected.items()}


@needs_node
def test_every_22_rejection_relabelled_is_still_rejected_by_the_same_rule(tmp_path):
    cases = relabelled_cases()
    assert set(cases) == set(RELABELLED)
    views = both([raw(d) for d in cases.values()], tmp_path)
    assert {n: v["codes"] for n, v in zip(cases, views)} == RELABELLED
    assert {v["state"] for v in views} == {"REJECTED"}


# ---------- both validators on every field, whatever it holds ----------
def places(d, path=()):
    """Every place of a file, one row per array (rows share one shape)."""
    if isinstance(d, dict):
        for k, v in d.items():
            yield path + (k,)
            yield from places(v, path + (k,))
    elif isinstance(d, list):
        for i, v in enumerate(d[:1]):
            yield path + (i,)
            yield from places(v, path + (i,))


ODD = [None, True, False, 0, -1, 0.5, 1e308, 5e-324, "", " ", "0", "1e5", "constructor", "2026-13-01 25:00 UTC", [], [1], {}, {"text": "1"}]


def with_value(d, path, value):
    out = copy.deepcopy(d)
    at = out
    for step in path[:-1]:
        at = at[step]
    if value is ODD:
        del at[path[-1]]
    else:
        at[path[-1]] = value
    return out


@needs_node
@pytest.mark.parametrize("base", ["findings", "limits"])
def test_any_value_in_any_place_gives_one_verdict_and_never_crashes(base, tmp_path):
    d = FINDINGS if base == "findings" else LIMITS
    texts = [raw(with_value(d, p, v)) for p in places(d) for v in [ODD, *ODD]]
    assert len(texts) > 3_000
    views = both(texts, tmp_path)
    assert {v["state"] for v in views} >= {"REJECTED"} and "UNREADABLE" not in {v["state"] for v in views}


@needs_node
def test_non_finite_numbers_are_unreadable_in_every_numeric_field(tmp_path):
    texts = []
    for d in (FINDINGS, LIMITS):
        for p in places(d):
            at = d
            for step in p:
                at = at[step]
            if isinstance(at, (int, float)) and not isinstance(at, bool):
                marked = json.dumps(with_value(d, p, "@@"))
                texts += [marked.replace('"@@"', t).encode() for t in ("NaN", "Infinity", "-Infinity", "1e999", "9" * 5000)]
    assert len(texts) > 300
    assert {(v["state"], *v["codes"]) for v in both(texts, tmp_path)} == {("UNREADABLE", "UNREADABLE")}


@needs_node
def test_bytes_that_are_not_a_json_file(tmp_path):
    good = raw(FINDINGS)
    deep = b'{"contractVersion": "3.0.0", "x": ' + b"[" * 600 + b"]" * 600 + b"}"
    very_deep = b"[" * 200_000 + b"]" * 200_000
    texts = [b"", b"null", b"[]", b"3", b"{", good + b"x", good[:-1], b"\xff\xfe", good.decode().encode("utf-16"), good.replace(b"USD", b"U\xffD", 1),
             b"\xef\xbb\xbf" + good, b"\xef\xbb\xbf\xef\xbb\xbf" + good, b" \n\t" + good, deep, very_deep, good.replace(b'"', b"'"),
             b'{"contractVersion": "\\ud800"}', b'{"contractVersion": "3.0.0", "contractVersion": "9"}']
    codes = [(v["state"], v["codes"]) for v in both(texts, tmp_path)]
    unreadable, version = ("UNREADABLE", ["UNREADABLE"]), ("REJECTED", ["UNSUPPORTED_VERSION"])
    cleared = ("DATA_QUALITY_CLEARED", [])
    assert codes == [unreadable, version, version, version, unreadable, unreadable, unreadable, unreadable, unreadable, unreadable,
                     cleared, unreadable, cleared, unreadable, unreadable, unreadable, version, version]


# ---------- group 6 bounds, and weights beyond the examples ----------
def many_classes(n):
    """A cleared review of n equal classes of 1 USD plus the cash class: 100,000 USD."""
    d = copy.deepcopy(FINDINGS)
    rest = n - 1
    cash = 100_000 - rest
    rows = [("Cash", float(cash))] + [(f"Class {i}", 1.0) for i in range(rest)]
    d["policy"] = [{"asset": a, "target": v / 1000, "current": v / 1000, "min": 0, "max": 100, "drift": 0, "status": "OK" if v > 1000 else "WATCH",
                    "concentrationStatus": "BREACH" if v / 1000 > 45 else "OK", "marketValue": v} for a, v in rows]
    d["concentration"] = [{"limit": "cap", "rule": "concentration_cap", "observed": p["current"], "limitPct": 45.0, "holder": p["asset"],
                           "status": "breach" if p["concentrationStatus"] == "BREACH" else "within"} for p in d["policy"]]
    d["reporting"]["totalMarketValue"] = 100_000.0
    d["liquidityOpening"].update(cash=float(cash), floor=5000.0)
    d["validationPolicy"]["liquidityFloor"] = 5000.0
    d["liquidity"] = [{"period": "2026-11-17", "inflows": 0, "outflows": 0, "netFlow": 0, "projectedCash": float(cash), "floor": 5000.0, "status": "OK"}]
    del d["liquidityStress"]
    return d


@needs_node
def test_ten_thousand_classes_are_calculated_and_one_more_is_not(tmp_path):
    at_limit, past = many_classes(10_000), many_classes(10_001)
    at_limit["economicExposure"] = support.block_of(at_limit)
    past["economicExposure"] = {**{k: FINDINGS["economicExposure"][k] for k in ("method", "measure", "additive", "currency")},
                                "status": "NOT_CALCULATED", "code": "TOO_MANY_CLASSES"}
    wrong = copy.deepcopy(at_limit)
    wrong["economicExposure"] = past["economicExposure"]
    assert [(v["state"], v["codes"]) for v in both([raw(d) for d in (at_limit, past, wrong)], tmp_path)] == [
        ("DATA_QUALITY_CLEARED", []), ("DATA_QUALITY_CLEARED", []), ("REJECTED", ["EXPOSURE_STATUS"])]


@needs_node
def test_a_market_value_over_256_characters_is_not_calculated(tmp_path):
    """1 followed by 254 zeros is written out in 255 characters, by 256 zeros in 257 (section 4.1)."""
    def book(power, block=None):
        d, value = many_classes(2), float(f"1e{power}")
        for i, current in enumerate((0.0, 100.0)):
            d["policy"][i].update(current=current, target=current, marketValue=[90_000.0, value][i], status="WATCH",
                                  concentrationStatus=["OK", "BREACH"][i])
            d["concentration"][i].update(observed=current, status=["within", "breach"][i])
        d["liquidityOpening"]["cash"] = d["liquidity"][0]["projectedCash"] = 90_000.0
        d["reporting"]["totalMarketValue"] = value
        d["economicExposure"] = block or support.block_of(d)
        return d
    marked = {**{k: FINDINGS["economicExposure"][k] for k in ("method", "measure", "additive", "currency")},
              "status": "NOT_CALCULATED", "code": "VALUE_TOO_LONG"}
    views = both([raw(d) for d in (book(255), book(255, marked), book(256, marked))], tmp_path)
    assert [(v["state"], v["codes"]) for v in views] == [("DATA_QUALITY_CLEARED", []), ("REJECTED", ["EXPOSURE_STATUS"]), ("DATA_QUALITY_CLEARED", [])]


# ---------- the figures of the specification, and the independent replay ----------
def test_the_two_example_classes_of_the_specification_are_in_the_base_file():
    spec = (ROOT / "docs" / "CONTRACT-3.0-SPEC.md").read_text(encoding="utf-8")
    first, second = re.findall(r"```json\n(\{.*?\})\n```", spec.split("### 4.3")[1].split("### 4.4")[0], re.S)[:2]
    assets = {a["asset"]: a for a in LIMITS["economicExposure"]["assets"]}
    assert json.loads(first)["assets"][0] == assets["Public Equity"] and json.loads(second) == assets["Legacy Holdings"]
    assert json.loads(first)["portfolioTotal"] == LIMITS["economicExposure"]["portfolioTotal"]


def test_the_sample_exposure_is_the_hand_calculated_one():
    figure = FINDINGS["economicExposure"]["assets"][0]["upper"]        # 30,000,000 held; 22 % of 120,000,000 allowed
    assert figure == {"state": "AVAILABLE", "amount": "3600000", "limitAmount": "26400000"}


# ---------- group 16: one shape in the schema and in both validators ----------
def shape_of(schema):
    if "$ref" in schema or "enum" in schema or "const" in schema:
        return "leaf"
    if schema.get("type") == "object" and "properties" in schema:
        return {k + ("" if k in schema["required"] else "?"): shape_of(v) for k, v in schema["properties"].items()}
    return [shape_of(schema["items"])] if schema.get("type") == "array" else "leaf"


def leaves(spec):
    if isinstance(spec, dict):
        return {k: leaves(v) for k, v in spec.items()}
    return [leaves(spec[0])] if isinstance(spec, list) else "leaf"


def test_schema_and_python_validator_list_the_same_keys():
    assert shape_of(SCHEMA) == leaves(v3.SHAPE)


@needs_node
def test_both_validators_hold_the_same_tables(tmp_path):
    import subprocess
    code = "const r = require(process.argv[1]); process.stdout.write(JSON.stringify([r.SHAPE3, r.FACTS, r.FACTS_COMMON, r.FACTS_OPENING, [...r.CURRENCIES].sort()]))"
    got = json.loads(subprocess.run([NODE, "-e", code, str(support.RULES_JS)], capture_output=True, text=True, check=True).stdout)
    assert got == [v3.SHAPE, v3.FACTS, v3.FACTS_COMMON, v3.FACTS_OPENING, sorted(v3.CURRENCIES)]


@needs_node
def test_label_characters_are_the_same_set_in_both_and_cover_unicode(tmp_path):
    import subprocess
    code = ("const r = require(process.argv[1]), out = [[], [], []]; for(let c = 0; c < 0x110000; c++){ if(c >= 0xd800 && c < 0xe000) continue;"
            "const s = String.fromCodePoint(c); if(r.LABEL_FAULT.test('a' + s + 'b')) out[0].push(c); if(r.LABEL_FAULT.test(s + 'b')) out[1].push(c);"
            "if(r.LABEL_FAULT.test('a' + s)) out[2].push(c); } process.stdout.write(JSON.stringify(out));")
    got = json.loads(subprocess.run([NODE, "-e", code, str(support.RULES_JS)], capture_output=True, text=True, check=True).stdout)
    chars = [chr(c) for c in range(0x110000) if not 0xD800 <= c < 0xE000]
    mine = [[ord(c) for c in chars if v3.LABEL_FAULT.search(t.format(c))] for t in ("a{}b", "{}b", "a{}")]
    assert got == mine
    assert {ord(c) for c in chars if unicodedata.category(c) in ("Cc", "Cf")} <= set(mine[0])
    spaces = {0x20, 0xA0, 0x1680, *range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F, 0x205F, 0x3000}
    assert set(mine[1]) - set(mine[0]) == spaces == set(mine[2]) - set(mine[0])


def test_the_currency_list_is_the_pinned_one():
    pinned = json.loads((ROOT / "contract" / "iso4217.json").read_text(encoding="utf-8"))
    assert v3.CURRENCIES == frozenset(pinned["codes"]) and len(pinned["codes"]) == 176
    assert not v3.CURRENCIES & {"XXX", "XTS"} and {"USD", "EUR", "XAF", "KES"} <= v3.CURRENCIES
    assert FINDINGS["reporting"]["currencyList"] == {"published": pinned["published"], "amendment": pinned["amendment"]}


def test_the_schema_is_closed_and_agrees_with_the_shared_cases():
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    validator = jsonschema.Draft202012Validator(SCHEMA)

    def closed(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                assert node["additionalProperties"] is False
            for v in node.values():
                closed(v)
        elif isinstance(node, list):
            for v in node:
                closed(v)
    closed(SCHEMA)
    structural = {"UNKNOWN_BLOCK", "UNKNOWN_KEY", "STRUCTURE", "FRESHNESS_SELECTOR_INVALID", "EXPOSURE_MISSING", "EXPOSURE_SHAPE"}
    for name, case in LIBRARY.items():
        codes = set(case["expect"]["codes"])
        if "UNREADABLE" in codes:
            continue
        document = json.loads(case["text"].removeprefix("\ufeff"))   # A2: one leading BOM is read as the readers read it
        valid = validator.is_valid(document)
        if not codes:
            assert valid, (name, [e.message for e in validator.iter_errors(document)][:2])
        if codes & structural and "configSha256" not in name and "configuration" not in name:
            assert not valid, name


def test_an_old_reader_refuses_a_3_0_file():
    assert v3.rules_2x().validate(FINDINGS)["state"] == "REJECTED"


# ---------- independence and command line ----------
def test_the_validator_imports_nothing_from_the_engine():
    text = Path(v3.__file__).read_text(encoding="utf-8")
    assert re.findall(r"^\s*(?:from|import) (cio_agent[\w.]*)", text, re.M) == ["cio_agent.resources"]


def test_exit_codes_age_limit_and_report(tmp_path, capsys):
    def run(name, *extra):
        path = tmp_path / "f.json"
        path.write_text(LIBRARY[name]["text"], encoding="utf-8")
        code = v3.main([str(path), *extra])
        return code, capsys.readouterr().out
    assert run("1 inputs: every input dated")[0] == 0
    code, out = run("1 inputs: four undated files", "--report", str(tmp_path / "r.json"))
    assert code == 3 and "age limit 168 h" in out and "NOT_RUN" in out
    report = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert report["sourceCheck"] == "NOT_RUN" and [i["computed_status"] for i in report["inputs"]].count("UNDATED") == 4
    assert run("1 inputs: four undated files", "--inspect")[0] == 0
    assert run("5 no block: economicExposure absent")[0] == 1
    assert run("3 reading: a truncated file")[0] == 2 and v3.main([str(tmp_path / "absent.json")]) == 2
    assert not re.search(r"source.verified|decision.ready", out, re.I)


# ---------- directive F (29 December 2026), points 3 and 4 ----------
def schema_node(*path):
    node = SCHEMA
    for step in path:
        node = node[step]
    return node


@needs_node
def test_directive_f_values_are_one_table_in_the_schema_and_both_validators(tmp_path):
    """Point 4: the schema, the Python validator and the browser accept exactly the same values of the six fields."""
    import subprocess
    item = lambda key: schema_node("properties", key, "items", "properties")  # noqa: E731
    assert item("exceptions")["category"]["enum"] == list(v3.CATEGORIES)
    assert item("exceptions")["materiality"]["enum"] == [*v3.MATERIALITIES, None]
    assert item("reviewQueue")["state"]["const"] == "PROPOSED" and v3.REVIEW_STATES == ("PROPOSED",)
    assert item("inputs")["schema"]["enum"] == list(v3.INPUT_SCHEMAS)
    code = "const r = require(process.argv[1]); process.stdout.write(JSON.stringify([r.CATEGORIES, r.MATERIALITIES, r.REVIEW_STATES, r.INPUT_SCHEMAS]))"
    got = json.loads(subprocess.run([NODE, "-e", code, str(support.RULES_JS)], capture_output=True, text=True, check=True).stdout)
    assert got == [list(v3.CATEGORIES), list(v3.MATERIALITIES), list(v3.REVIEW_STATES), list(v3.INPUT_SCHEMAS)]
    # The two patterns, value by value: Python's re (as jsonschema uses it), ECMA-262 (Node) and the validator's own test.
    detected = item("exceptions")["detected"]["pattern"]
    sha = schema_node("properties", "artifacts", "properties", "briefingSha256", "pattern")
    times = ["2026-11-25 10:07 UTC", "2026-11-25T10:07Z", "2026-11-25 10:07:75 UTC", "2026-11-25 10:07\tUTC", "2026-11-25",
             "2026-11-25 10:07 utc", "2026-11-25 10:07 UTC\n", "\n2026-11-25 10:07 UTC", "2026-11-25 10:07 UTC ", "x2026-11-25 10:07 UTC"]
    hexes = ["a" * 64, "A" * 64, "a" * 63, "a" * 65, "a" * 64 + "\n", "g" * 64]
    expected_times = [True, True, True, True, False, False, False, False, False, False]
    expected_hexes = [True, False, False, False, False, False]
    assert [bool(re.search(detected, t)) for t in times] == expected_times
    assert [bool(re.search(sha, h)) for h in hexes] == expected_hexes
    assert [bool(v3.TIMESTAMP.fullmatch(t)) for t in times] == expected_times
    assert [bool(v3.HEX64.fullmatch(h)) for h in hexes] == expected_hexes
    code = ("const [p, q, a, b] = JSON.parse(require('fs').readFileSync(0, 'utf8')); "
            "process.stdout.write(JSON.stringify([a.map(t => new RegExp(p, 'u').test(t)), b.map(h => new RegExp(q, 'u').test(h))]))")
    ecma = json.loads(subprocess.run([NODE, "-e", code], input=json.dumps([detected, sha, times, hexes]), capture_output=True,
                                     text=True, check=True).stdout)
    assert ecma == [expected_times, expected_hexes]


def coherent_book(value: float, text: str | None = None) -> dict:
    """Two classes: cash of 90,000 and one class of ``value``, large enough for the cash weight to stay below the
    0.0000005-point bound. The total is the nearest double of the exact sum (decimal module, not the validators)."""
    from decimal import Decimal
    d = many_classes(2)
    for i, current in enumerate((0.0, 100.0)):
        d["policy"][i].update(current=current, target=current, marketValue=[90_000.0, value][i], status="WATCH",
                              concentrationStatus=["OK", "BREACH"][i])
        d["concentration"][i].update(observed=current, status=["within", "breach"][i])
    d["liquidityOpening"]["cash"] = d["liquidity"][0]["projectedCash"] = 90_000.0
    d["reporting"]["totalMarketValue"] = float(Decimal("90000") + Decimal(repr(value)))
    d["economicExposure"] = support.block_of(d)
    if text is not None:
        d["economicExposure"]["assets"][1]["marketValue"]["text"] = text
    return d


@needs_node
def test_correct_large_and_fractional_market_values_pass_and_hidden_decimals_do_not(tmp_path):
    """Point 3: the market-value text is the exact canonical writing of the number of the file, else CROSS_CHECK."""
    correct = [25000000000000.125, 98765432109876.5, 4503599627370495.5, 1e20, 1.2345678901234568e20, 9007199254740993.0]
    texts = ["25000000000000.125", "98765432109876.5", "4503599627370495.5", "100000000000000000000",
             "123456789012345680000", "9007199254740992"]
    assert [support.text_of(v) for v in correct] == texts                 # written by hand above, checked by the decimal module
    hidden = [("25000000000000.1250000001", 25000000000000.125),          # a decimal the double cannot hold, in the text
              ("100000000000000000000.1", 1e20),
              ("9007199254740993", 9007199254740993.0),                   # the integer the file wrote, not the double it is
              ("25000000000000", 25000000000000.125),                     # the text hides the number's decimal
              ("98765432109876", 98765432109876.5)]
    files = [coherent_book(v) for v in correct] + [coherent_book(v, t) for t, v in hidden]
    views = both([raw(d) for d in files], tmp_path)
    assert [(v["state"], v["codes"]) for v in views[:len(correct)]] == [("DATA_QUALITY_CLEARED", [])] * len(correct)
    assert [(v["state"], v["stage"], v["codes"]) for v in views[len(correct):]] == [("REJECTED", "8b", ["CROSS_CHECK"])] * len(hidden)
