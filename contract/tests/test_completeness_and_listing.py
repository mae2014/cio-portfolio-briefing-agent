"""A-E1S, contract 2.2 (L-3R findings R-m2 and R-M10). Version unchanged: 2.2.0.

1. ``inputs[].completeness`` was read by Python's float() in the validator and by parseFloat() in the browser rules, which
   disagree: "100abc" was BLOCKED in Python and CLEARED in the browser; "inf", "1_00" or Arabic-Indic digits the reverse.
   Both validators now read the text both ways and keep the lower, blocking, value.
2. Contract 2.2 does not require the six source files to be listed in ``inputs[]``. The verdict of such a file is
   unchanged; the command line now prints the limit with the verdict (the screens are tested in tests/test_listed_inputs_ui.py).
"""

from __future__ import annotations

import copy
import importlib.util
import json
import random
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
EXAMPLE = ROOT / "contract" / "examples" / "valid_with_findings.json"
BASE = json.loads(EXAMPLE.read_text(encoding="utf-8"))
C, B = "DATA_QUALITY_CLEARED", "BLOCKED_DATA_QUALITY"

# Shared vectors: text -> expected state of the whole file, in both validators. "before" is the Python result at 44433eb.
VECTORS = [
    ("100", C, C), ("100%", C, C), ("100%%", C, C), ("100 %", C, C), (" 100", C, C), ("100 ", C, C), ("\t100\n", C, C),
    ("+100", C, C), ("1e2", C, C), ("1E2", C, C), ("100.0", C, C), ("100.", C, C), ("1e3", C, C), (".5e3", C, C),
    ("100e-0", C, C), ("99.99999999999999999", C, C), ("100\u00a0", C, C), ("Infinity", C, C),
    # browser used to clear these (parseFloat reads a prefix); Python blocked them: now blocked in both
    ("100abc", B, B), ("100 abc", B, B), ("100%abc", B, B),
    # Python used to clear these (float() reads them, parseFloat does not): now blocked in both, a listed Python change
    ("1_00", B, C), ("inf", B, C), ("+inf", B, C), ("infinity", B, C), ("\u0661\u0660\u0660", B, C),
    # blocked before and after, in both
    ("1__00", B, B), ("nan", B, B), ("NaN", B, B), ("-Infinity", B, B), ("0x64", B, B), ("", B, B), ("%", B, B),
    ("99.9999", B, B), ("1e", B, B), ("abc100", B, B),
]
PYTHON_CHANGES = [v for v, now, before in VECTORS if now != before]


def with_completeness(text):
    d = copy.deepcopy(BASE)
    d["inputs"][1]["completeness"] = text
    return d


def node(script, *args):
    if NODE is None:
        pytest.skip("node not installed")
    run = subprocess.run([NODE, "-e", script, str(RULES_JS), *map(str, args)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@pytest.fixture(scope="module")
def js_states(tmp_path_factory):
    path = tmp_path_factory.mktemp("completeness") / "cases.json"
    path.write_text(json.dumps([with_completeness(v) for v, _, _ in VECTORS]), encoding="utf-8")
    return node("const r=require(process.argv[1]);const c=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                "process.stdout.write(JSON.stringify(c.map(d=>r.evaluate(d).state)));", path)


@pytest.mark.parametrize("index", range(len(VECTORS)))
def test_completeness_gives_the_same_blocking_verdict_in_both(js_states, index):
    text, expected, _ = VECTORS[index]
    assert contract.validate(with_completeness(text))["state"] == expected, repr(text)
    assert js_states[index] == expected, repr(text)


def test_the_python_verdict_changes_are_the_listed_ones():
    """Disclosed in CONTRACT-2.2-SECURITY-PATCH.md section 9: only these texts changed verdict in Python."""
    assert PYTHON_CHANGES == ["1_00", "inf", "+inf", "infinity", "\u0661\u0660\u0660"]


ALPHABET = list("0123456789.eE+-_% \tinfaINFAxyN") + ["\u00a0", "\u2003", "\ufeff", "\x1c", "\x85", "\u0661", "\u0660",
                                                       "\uff11", "\uff10", "\u2028", "\n"]


def fuzz(n=3000, seed=20261227):
    rng = random.Random(seed)
    words = ["100", "1e2", "inf", "Infinity", "nan", "1_0_0", "100%", "  ", "\u0661\u0660\u0660"]
    out = []
    for _ in range(n):
        parts = [rng.choice(words) if rng.random() < 0.3 else rng.choice(ALPHABET) for _ in range(rng.randint(0, 7))]
        out.append("".join(parts))
    return out


def py_float(text):
    try:
        return float(text)
    except ValueError:
        return float("nan")


def test_each_validator_reproduces_the_other_reading(tmp_path):
    """The browser's pyFloat() equals Python's float(), and Python's js_parse_float() equals parseFloat(), on 3,000
    seeded strings with signs, exponents, underscores, percent signs, Unicode spaces and digits."""
    texts = fuzz()
    path = tmp_path / "texts.json"
    path.write_text(json.dumps(texts), encoding="utf-8")
    js = node("const r=require(process.argv[1]);const t=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
              "const k=v=>Number.isNaN(v)?'nan':Object.is(v,-0)?'-0':String(v);"
              "process.stdout.write(JSON.stringify(t.map(s=>[k(r.pyFloat(s)),k(parseFloat(s)),k(r.completenessPct(s))])));", path)

    def key(v):
        return "nan" if v != v else ("Infinity" if v == float("inf") else "-Infinity" if v == float("-inf") else repr(v))

    def js_key(v):
        return v if v in ("nan", "Infinity", "-Infinity") else repr(float(v))
    for text, (js_py, js_parse, js_pct) in zip(texts, js):
        assert js_key(js_py) == key(py_float(text)), repr(text)
        assert js_key(js_parse) == key(contract.js_parse_float(text)), repr(text)
        assert js_key(js_pct) == key(contract.completeness_pct(text)), repr(text)


def one_input_file():
    d = copy.deepcopy(BASE)
    d["inputs"] = d["inputs"][:1]
    d["manifest"]["inputsHashed"] = d["manifest"]["verified"] = 1
    return d


def test_an_incomplete_input_list_keeps_its_verdict_and_the_count_agrees(tmp_path):
    d = one_input_file()
    assert contract.validate(d)["state"] == C            # unchanged in 2.2: a known limit, not a verdict change
    assert contract.required_listed(d) == 1 and contract.required_listed(BASE) == 6
    path = tmp_path / "one.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    counts = node("const r=require(process.argv[1]);const d=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                  "process.stdout.write(JSON.stringify([r.evaluate(d).state, r.requiredListed(d), r.REQUIRED_INPUT_FILES]));", path)
    assert counts == [C, 1, list(contract.REQUIRED_INPUT_FILES)]


def test_the_command_line_prints_the_limit_with_the_verdict(tmp_path, capsys):
    path = tmp_path / "one.json"
    path.write_text(json.dumps(one_input_file()), encoding="utf-8")
    assert contract.main([str(path)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("DATA_QUALITY_CLEARED")
    assert out[1] == ("  limit      1 of 6 required files listed: this result is not proof of a complete review "
                      "(contract 2.2 does not require every source file to be listed)")
    assert contract.main([str(EXAMPLE)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[1] == "  note       contract 2.2 does not require every source file to be listed; this file lists all six"


def test_the_report_note_states_the_limit():
    assert "not proof of a complete review" in contract.validate(one_input_file())["note"]
