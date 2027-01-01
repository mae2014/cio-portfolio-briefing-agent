"""Economic Exposure Core (EVI-001C) against the independent oracle, a JavaScript replay, hostile inputs and mutants."""

import ast
import csv
import hashlib
import json
import random
import shutil
import subprocess
import sys
import types
from dataclasses import replace
from decimal import Decimal, Inexact, localcontext
from fractions import Fraction
from pathlib import Path

import pytest

from cio_agent import exposure as core
from cio_agent.exposure import (
    AVAILABLE,
    MISSING,
    NOT_EXACT,
    UNAVAILABLE,
    AssetClass,
    ExposureError,
    Operand,
    evaluate,
    written,
)
from cio_agent.loader import load_inputs
from cio_agent.rules import allocations

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "reference"
SOURCE = Path(core.__file__).read_text(encoding="utf-8")
SHA256 = {
    "financial_oracle.py.txt": "aafa3f6d8976640163359c67d88f5893feda76e265172a332114852562ddb75e",
    "reference_vectors.json": "8f50253babcfca07c9584483c682051b35f0c4f1a269ba37fb51bf6a53062d22",
}
oracle = types.ModuleType("financial_oracle")
exec(compile((REFERENCE / "financial_oracle.py.txt").read_text(encoding="utf-8"), "financial_oracle.py", "exec"), oracle.__dict__)
VECTORS = json.loads((REFERENCE / "reference_vectors.json").read_text(encoding="utf-8"))
NODE = shutil.which("node")


def text(value: Fraction) -> str:
    return oracle.decimal_text(value)


def book(mod, rows, cap="100"):
    """rows: (value, minimum, maximum) as text, None for a missing number."""
    def op(value, source):
        return mod.Operand(value, source, None if value is not None else mod.MISSING)
    return [mod.AssetClass(f"Class {i}", op(v, f"portfolio.csv:{i + 2}:market_value"), op(low, f"policy.csv:{i + 2}:min_pct"),
                           op(high, f"policy.csv:{i + 2}:max_pct")) for i, (v, low, high) in enumerate(rows)], op(cap, "config.yaml:cap")


def run(rows, cap="100", mod=core):
    assets, limit = book(mod, rows, cap)
    return mod.evaluate(assets, limit, "USD")


def against_oracle(rows, cap, mod=core):
    """Every figure of a complete book equals the rational oracle."""
    report = run(rows, cap, mod)
    total = sum((Fraction(v) for v, _, _ in rows), Fraction(0))
    assert report.total.amount == text(total)
    for (value, low, high), got in zip(rows, report.assets, strict=True):
        want = oracle.exposure(text(total), value, low, high, cap)
        assert (got.upper.amount, got.lower.amount, got.concentration.amount) == tuple(
            text(want[k]) for k in ("upper_excess", "lower_shortfall", "concentration_excess"))
        assert (got.upper.limit, got.lower.limit, got.concentration.limit) == tuple(
            text(want[k]) for k in ("upper_limit", "lower_limit", "cap_limit"))
    return report


def number(rng, whole, places):
    """A canonical decimal below 10**whole with up to ``places`` decimals."""
    k = rng.randint(0, places)
    return text(Fraction(rng.randrange(10 ** (whole + k)), 10 ** k))


def percent(rng, places=18):
    k = rng.randint(0, places)
    return Fraction(rng.randint(0, 100 * 10 ** k), 10 ** k)


def random_book(rng):
    rows = []
    for _ in range(rng.randint(1, 8)):
        low, high = sorted((percent(rng), percent(rng)))
        rows.append((number(rng, rng.randint(1, 15), 12), text(low), text(high)))
    if all(v == "0" for v, _, _ in rows):
        rows[0] = ("1", *rows[0][1:])
    return rows, text(percent(rng))


# --- references -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", SHA256)
def test_the_references_are_the_supplied_files(name):
    assert hashlib.sha256((REFERENCE / name).read_bytes()).hexdigest() == SHA256[name]


@pytest.mark.parametrize("vector", VECTORS, ids=lambda v: v["id"])
def test_reference_vectors(vector):
    total, asset, low, high, cap = vector["inputs"]
    rest = text(Fraction(total) - Fraction(asset))
    got = against_oracle([(asset, low, high), (rest, "0", "100")], cap).assets[0]
    assert [got.upper.amount, got.lower.amount, got.concentration.amount] == vector["expected"]


def test_random_fractional_books_equal_the_oracle():
    rng = random.Random(20261221)
    positive = 0
    for _ in range(2500):
        rows, cap = random_book(rng)
        report = against_oracle(rows, cap)
        positive += sum(a.upper.amount != "0" for a in report.assets)
        for a in report.assets:
            assert a.upper.amount == "0" or a.lower.amount == "0"
    assert positive > 500


# --- boundaries -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("step", ["0.01", "0.000000005", "0.000000000000000000000000000001"])
def test_boundary_mirrors(step):
    """Exactly on a limit is zero on both sides; one step across it is exactly that step."""
    d = Fraction(step)
    for value, upper, lower in ((Fraction(100), 0, 0), (100 + d, d, 0), (100 - d, 0, d)):
        # minimum = maximum = concentration limit = 10 % of a total kept at 1000
        got = against_oracle([(text(value), "10", "10"), (text(1000 - value), "0", "100")], "10").assets[0]
        assert (got.upper.amount, got.lower.amount, got.concentration.amount) == (text(Fraction(upper)), text(Fraction(lower)), text(Fraction(upper)))


def test_zero_value_zero_limits_and_full_limits():
    report = against_oracle([("0", "5", "10"), ("1000", "0", "0"), ("0", "100", "100")], "0")
    assert [a.lower.amount for a in report.assets] == ["50", "0", "1000"]
    assert [a.upper.amount for a in report.assets] == ["0", "1000", "0"]


def test_largest_operands_stay_exact():
    """The total outgrows the oracle's 256-character bound here, so the formulas are applied directly to fractions."""
    big, tiny = "9" * core.MAX_TEXT, "0." + "0" * (core.MAX_TEXT - 3) + "1"
    near, third = "99." + "9" * (core.MAX_TEXT - 3), "33." + "3" * (core.MAX_TEXT - 3)
    rows = [(big, tiny, near), (tiny, "0", "100"), (big, "0", tiny), (tiny, third, near)] + [(big, near, near), (tiny, near, near)] * 200
    total = sum(Fraction(v) for v, _, _ in rows)
    report = run(rows, third)
    assert Fraction(report.total.amount) == total
    for (value, low, high), got in zip(rows, report.assets, strict=True):
        v = Fraction(value)
        assert Fraction(got.upper.amount) == max(0, v - total * Fraction(high) / 100)
        assert Fraction(got.lower.amount) == max(0, total * Fraction(low) / 100 - v)
        assert Fraction(got.concentration.amount) == max(0, v - total * Fraction(third) / 100)


def test_the_total_is_the_exact_sum_not_the_float_sum():
    rows = [("0.1", "0", "50"), ("0.2", "0", "50")]
    assert 0.1 + 0.2 != 0.3
    assert run(rows).total.amount == "0.3"
    assert run(rows).assets[1].upper.amount == "0.05"


def test_a_book_exactly_at_the_largest_size():
    assert len(run([("1", "0", "100")] * core.MAX_ASSETS).assets) == core.MAX_ASSETS
    with pytest.raises(ExposureError, match="^TOO_MANY"):
        run([("1", "0", "100")] * (core.MAX_ASSETS + 1))


# --- properties -----------------------------------------------------------------------------------------------------

def test_scaling_and_order():
    rng = random.Random(7)
    for _ in range(300):
        rows, cap = random_book(rng)
        base = run(rows, cap)
        scaled = run([(text(Fraction(v) * Fraction("1000.25")), low, high) for v, low, high in rows], cap)
        turned = run(rows[::-1], cap)
        assert turned.total == base.total
        for a, s, t in zip(base.assets, scaled.assets, turned.assets[::-1], strict=True):
            assert Fraction(s.upper.amount) == Fraction(a.upper.amount) * Fraction("1000.25")
            assert (t.upper, t.lower, t.concentration) == (a.upper, a.lower, a.concentration)


def test_overlap_is_declared_and_never_summed():
    report = run([("600", "10", "50"), ("400", "0", "100")], "45")
    assert (report.assets[0].upper.amount, report.assets[0].concentration.amount) == ("100", "150")
    assert [a.overlap for a in report.assets] == [True, False]
    data = report.as_dict()
    assert data["additive"] is False
    assert set(data) == {"method", "measure", "currency", "additive", "concentrationPct", "total", "assets"}   # no sum of exposures


def test_same_report_same_bytes_whatever_the_caller_context():
    rows, cap = random_book(random.Random(3))
    first = run(rows, cap).to_json()
    with localcontext() as ctx:
        ctx.prec = 3
        assert run(rows, cap).to_json() == first
    assert not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in _leaves(json.loads(first)))


def _leaves(node):
    if isinstance(node, dict):
        node = list(node.values())
    if isinstance(node, list):
        return [x for child in node for x in _leaves(child)]
    return [node]


# --- missing is not zero --------------------------------------------------------------------------------------------

def test_a_missing_limit_blocks_only_its_own_figure():
    a, b = run([("600", None, "50"), ("400", "10", "100")], None).assets
    assert (a.upper.state, a.upper.amount) == (AVAILABLE, "100")
    assert (a.lower.state, a.lower.amount, a.lower.limit) == (UNAVAILABLE, None, None)
    assert [o.source for o in a.lower.absent] == ["policy.csv:2:min_pct"]
    assert b.lower.state == AVAILABLE and b.concentration.state == UNAVAILABLE
    assert a.overlap is None
    assert "amount" not in a.lower.as_dict()


def test_a_missing_value_blocks_every_figure_of_the_book():
    report = run([(None, "0", "50"), ("400", "10", "20")])
    assert report.total.state == UNAVAILABLE
    for a in report.assets:
        for f in (a.upper, a.lower, a.concentration):
            assert f.state == UNAVAILABLE and f.amount is None and f.total_unknown
    assert [o.source for o in report.total.absent] == ["portfolio.csv:2:market_value"]
    assert [[o.source for o in a.upper.absent] for a in report.assets] == [["portfolio.csv:2:market_value"], []]


def test_a_large_book_with_nothing_written_stays_small():
    """Each absent value is named once by the total, not once per figure of every class."""
    report = run([(None, None, None)] * core.MAX_ASSETS, None)
    assert report.total.state == UNAVAILABLE and len(report.to_json()) < 1500 * core.MAX_ASSETS


def test_not_exact_is_reported_as_such():
    assets, cap = book(core, [("600", "10", "50"), ("400", "0", "100")])
    lost = Operand(None, "policy.csv:2:max_pct", NOT_EXACT)
    report = evaluate([replace(assets[0], maximum_pct=lost), assets[1]], cap, "USD")
    assert report.assets[0].upper.as_dict() == {
        "state": UNAVAILABLE, "absent": [{"source": lost.source, "reason": NOT_EXACT}], "totalUnknown": False}


# --- refusals -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", [
    "", " ", "1 ", "+1", "-1", "-0", "01", "1.", ".5", "1.0", "1.50", "1e3", "1E+3", "NaN", "sNaN", "Infinity", "1,000", "1_000",
    "0x10", "5%", "\u0665", "\uff11", "1\n", "1\x00", "1" * (core.MAX_TEXT + 1)])
def test_only_canonical_text_is_an_operand(value):
    with pytest.raises(ExposureError):
        Operand(value, "x")


@pytest.mark.parametrize("value", [1, 1.5, True, Decimal("1"), Fraction(1, 2), b"1", ["1"]])
def test_only_text_is_an_operand(value):
    with pytest.raises(ExposureError, match="^NOT_TEXT"):
        Operand(value, "x")
    with pytest.raises(ExposureError, match="^NOT_TEXT"):
        written(value)


@pytest.mark.parametrize("args,code", [
    ((None, "x"), "REASON"), ((None, "x", "ZERO"), "REASON"), (("1", "x", MISSING), "REASON"),
    (("1", ""), "LABEL"), (("1", " "), "LABEL"), (("1", None), "LABEL"), (("1", "x" * 201), "LABEL")])
def test_operand_consistency(args, code):
    with pytest.raises(ExposureError, match=f"^{code}"):
        Operand(*args)


@pytest.mark.parametrize("rows,cap,code", [
    ([], "10", "EMPTY"),
    ([("0", "0", "10"), ("0", "0", "10")], "10", "ZERO_TOTAL"),
    ([("1", "20", "10")], "10", "LIMIT_ORDER"),
    ([("1", "0", "100.000000000000000000001")], "10", "PERCENT_RANGE"),
    ([("1", "101", None)], "10", "PERCENT_RANGE"),
    ([(None, "0", "101")], "10", "PERCENT_RANGE"),
    ([("1", "0", "10")], "100.01", "PERCENT_RANGE")])
def test_invalid_books(rows, cap, code):
    with pytest.raises(ExposureError, match=f"^{code}") as caught:
        run(rows, cap)
    assert caught.value.code == code


def test_duplicate_asset_and_empty_currency():
    assets, cap = book(core, [("1", "0", "10")])
    with pytest.raises(ExposureError, match="^DUPLICATE"):
        evaluate(assets * 2, cap, "USD")
    with pytest.raises(ExposureError, match="^LABEL"):
        evaluate(assets, cap, "")


@pytest.mark.parametrize("raw,canonical", [
    ("5", "5"), ("+5", "5"), ("005", "5"), ("5.", "5"), (".50", "0.5"), (" 12.340 ", "12.34"), ("-0.00", "0"), ("1000", "1000"),
    ("9007199254740993", "9007199254740993")])
def test_written_keeps_the_value(raw, canonical):
    assert written(raw) == canonical
    assert Operand(canonical, "x").value == Decimal(raw)


@pytest.mark.parametrize("raw,code", [
    ("", "NOT_DECIMAL"), ("1e1", "NOT_DECIMAL"), ("5%", "NOT_DECIMAL"), ("nan", "NOT_DECIMAL"), ("\u0665", "NOT_DECIMAL"),
    ("-0.01", "NEGATIVE"), ("1" * 257, "TOO_LONG")])
def test_written_refuses(raw, code):
    with pytest.raises(ExposureError, match=f"^{code}"):
        written(raw)


def test_a_result_that_would_need_rounding_raises(monkeypatch):
    short = core.EXACT.copy()
    short.prec = 5
    monkeypatch.setattr(core, "EXACT", short)
    with pytest.raises(Inexact):
        run([("1234.5678", "0", "33.333"), ("1", "0", "1")])


# --- beside the engine: same files, classification untouched ----------------------------------------------------------

def _from_files(values=None, limits=None):
    """The bundled synthetic book read as text, never through the loader's numbers. Returns (inputs of the engine, report)."""
    sample = ROOT / "data" / "sample"
    inputs = load_inputs(ROOT / "config" / "example.yaml", sample)
    held = {r["asset_class"]: r["market_value"] for r in csv.DictReader((sample / "portfolio.csv").open(encoding="utf-8"))} | (values or {})
    policy = {r["asset_class"]: r for r in csv.DictReader((sample / "policy.csv").open(encoding="utf-8"))}
    for asset, changed in (limits or {}).items():
        policy[asset] = policy[asset] | changed
    p, q = inputs.portfolio.copy(), inputs.policy.copy()
    p["market_value"] = [float(held[a]) for a in p.asset_class]
    for column in ("min_pct", "max_pct"):
        q[column] = [float(policy[a][column]) for a in q.asset_class]
    assets = [AssetClass(a, Operand(written(v), f"portfolio.csv:{a}:market_value"), Operand(written(policy[a]["min_pct"]), f"policy.csv:{a}:min_pct"),
                         Operand(written(policy[a]["max_pct"]), f"policy.csv:{a}:max_pct")) for a, v in held.items()]
    report = evaluate(assets, Operand("45", "config.yaml:monitoring.max_asset_class_concentration_pct"), inputs.settings.currency)
    return {a.asset_class: a for a in allocations(replace(inputs, portfolio=p, policy=q))}, {a.asset.asset: a for a in report.assets}


def test_the_bundled_book():
    engine, exact = _from_files()
    assert (exact["Private Equity"].upper.amount, exact["Private Equity"].upper.limit) == ("3600000", "26400000")
    for asset, line in engine.items():
        outside = exact[asset].upper.amount != "0" or exact[asset].lower.amount != "0"
        assert (line.status == "BREACH") == outside and exact[asset].concentration.amount == "0"


def test_a_positive_exposure_may_coexist_with_a_class_the_rules_do_not_report():
    """The rules keep their 1e-9 point tolerance; the exact amount is stated beside it and changes no status."""
    moved = {"Private Equity": "26400000.0001", "Cash": "9599999.9999"}
    engine, exact = _from_files(moved)
    assert exact["Private Equity"].upper.amount == "0.0001"
    assert engine["Private Equity"].status == "WATCH"


def test_a_long_limit_is_exact_here_and_lost_in_the_engine_number():
    long = "21.9999999999999999"
    assert Decimal(repr(float(long))) != Decimal(long)
    engine, exact = _from_files({"Private Equity": "26400000", "Cash": "9600000"}, {"Private Equity": {"max_pct": long}})
    assert engine["Private Equity"].max_pct == 22.0
    assert exact["Private Equity"].upper.amount == "0.00000000012"


# --- isolation ------------------------------------------------------------------------------------------------------

def test_the_core_has_no_float_and_no_outside_dependency():
    tree = ast.parse(SOURCE)
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not names & {"float", "round", "open", "eval", "exec", "__import__"}
    assert not [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, float)]
    modules = {(n.module if isinstance(n, ast.ImportFrom) else n.names[0].name).split(".")[0]
               for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))}
    assert modules == {"__future__", "collections", "dataclasses", "decimal", "json", "re", "typing"}


def test_nothing_in_the_product_shows_the_amounts_yet():
    """EVI-001D (approved 21 Dec 2026) reads the operands through ``exposure_inputs``. Showing the amounts is EVI-001F,
    after contract 2.3 is reviewed: until then no other module imports the core or its bridge. Lot 3 (contract 3.0):
    the exporter writes the ``economicExposure`` block, so ``export.py`` alone may import the bridge; the server, the
    briefing and the screens still may not (the screens are lot 4)."""
    for path in (ROOT / "src" / "cio_agent").glob("*.py"):
        if path.name not in ("exposure.py", "exposure_inputs.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            used = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
            used |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            allowed = {"exposure_inputs"} if path.name == "export.py" else set()
            assert not [u for u in used if u.split(".")[-1] in ({"exposure", "exposure_inputs"} - allowed)], path.name


# --- second implementation, on the serialized report -----------------------------------------------------------------

def replay(reports):
    out = subprocess.run([NODE, str(REFERENCE / "exposure_replay.js")], input=json.dumps(reports), capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_javascript_replays_the_serialized_reports():
    rng = random.Random(99)
    reports = []
    for i in range(1500):
        rows, cap = random_book(rng)
        if i % 5 == 0:   # some numbers absent
            rows = [tuple(None if rng.random() < 0.15 else x for x in row) for row in rows]
            if all(v in ("0", None) for v, _, _ in rows):
                rows[0] = ("1", *rows[0][1:])
        reports.append(run(rows, cap).to_json())
    assert replay(reports) == [[]] * len(reports)


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_javascript_replay_names_an_altered_report():
    base = run([("600", "10", "50"), ("400", "0", "100")], "45").as_dict()
    changes = [
        lambda d: d["total"].update(amount="1000.01"),
        lambda d: d["assets"][0]["upper"].update(amount="100.000000001"),
        lambda d: d["assets"][0]["upper"].update(limit="501"),
        lambda d: d["assets"][0]["lower"].update(amount="1"),
        lambda d: d["assets"][0]["concentration"].update(amount=150),
        lambda d: d["assets"][0].update(overlap=False),
        lambda d: d["assets"][0]["marketValue"].update(text="601"),
        lambda d: d["assets"][0].update(upper={"state": UNAVAILABLE, "absent": []}),
        lambda d: d.update(additive=True),
    ]
    altered = []
    for change in changes:
        d = json.loads(json.dumps(base))
        change(d)
        altered.append(json.dumps(d))
    assert all(replay(altered))


# --- mutants: each one changes the code, and the checks above must notice ---------------------------------------------

MUTANTS = {
    "divide by 1000": ("HUNDRED = Decimal(0), Decimal(100)", "HUNDRED = Decimal(0), Decimal(1000)"),
    "upper uses the minimum": ("row.market_value, row.maximum_pct, above=True", "row.market_value, row.minimum_pct, above=True"),
    "lower uses the maximum": ("row.market_value, row.minimum_pct, above=False", "row.market_value, row.maximum_pct, above=False"),
    "lower measured above": ("row.minimum_pct, above=False", "row.minimum_pct, above=True"),
    "concentration uses the maximum": ("row.market_value, concentration_pct, above=True", "row.market_value, row.maximum_pct, above=True"),
    "no floor at zero": ("gap if gap > 0 else ZERO", "abs(gap)"),
    "legacy tolerance": ("gap if gap > 0 else", "gap if gap > Decimal('0.00000001') else"),
    "rounded to cents": ("return Figure(AVAILABLE, _text(gap if gap > 0 else ZERO)", "return Figure(AVAILABLE, _text(round(gap, 2) if gap > 0 else ZERO)"),
    "limit rounded to cents": ("limit = EXACT.divide(EXACT.multiply(total, percent.value), HUNDRED)", "limit = round(EXACT.divide(EXACT.multiply(total, percent.value), HUNDRED), 2)"),
    "float operand": ("return None if self.text is None else Decimal(self.text)", "return None if self.text is None else Decimal(float(self.text))"),
    "float round trip": ("return None if self.text is None else Decimal(self.text)", "return None if self.text is None else Decimal(repr(float(self.text)))"),
    "total skips the last class": ("for row in rows:\n            total =", "for row in rows[:-1]:\n            total ="),
    "missing total read as zero": ("if missing or total is None:", "if False:"),
    "unknown total not said": ("absent=missing, total_unknown=total is None)", "absent=missing)"),
    "28 digits": ("prec=2000", "prec=28"),
    "silent rounding": ("prec=2000, Emin=-999_999, Emax=999_999, traps=[Inexact, ", "prec=28, Emin=-999_999, Emax=999_999, traps=["),
    "missing value read as zero": ("absent = tuple(row.market_value for row in rows if row.market_value.text is None)", "absent = ()"),
    "limit order not checked": ("low > high", "False"),
    "percent above 100 accepted": ("value > HUNDRED", "False"),
    "percent of 100 refused": ("value > HUNDRED", "value >= HUNDRED"),
    "equal limits refused": ("low > high", "low >= high"),
    "duplicates accepted": ("in seen:", "in ():"),
    "zero total accepted": ("if total == 0:", "if False:"),
    "overlap when either": ('self.upper.amount != "0" and self', 'self.upper.amount != "0" or self'),
    "overlap guessed when unknown": ("return None\n        return self.upper", "return False\n        return self.upper"),
    "non-canonical text accepted": ("if not CANONICAL.fullmatch(self.text):", "if False:"),
    "trailing newline accepted": ("CANONICAL.fullmatch(self.text)", "re.match(CANONICAL.pattern + '$', self.text)"),
    "declared additive": ('"additive": False', '"additive": True'),
}


def check(mod):
    """A compact pass over the behaviours above, for one loaded copy of the module."""
    for vector in VECTORS:
        total, asset, low, high, cap = vector["inputs"]
        against_oracle([(asset, low, high), (text(Fraction(total) - Fraction(asset)), "0", "100")], cap, mod)
    rng = random.Random(5)
    for _ in range(60):
        against_oracle(*random_book(rng), mod)
    against_oracle([("9" * 40 + ".01", "12.5", "12.5"), ("7", "0", "100")], "33.3", mod)
    gone = run([(None, "0", "50"), ("400", None, "20")], "45", mod)
    assert gone.total.state == UNAVAILABLE and gone.assets[1].upper.state == UNAVAILABLE and gone.assets[1].overlap is None
    assert gone.assets[1].upper.total_unknown and not gone.assets[1].upper.absent
    limit = run([("600", "10", None), ("400", "0", "100")], "45", mod).assets[0]
    assert limit.upper.state == UNAVAILABLE and limit.lower.state == AVAILABLE
    assert [a.overlap for a in run([("600", "10", "50"), ("400", "0", "30")], "45", mod).assets] == [True, False]
    assert run([("1", "0", "100")], "100", mod).as_dict()["additive"] is False
    for rows, cap in (([("1", "20", "10")], "10"), ([("1", "0", "101")], "10"), ([("0", "0", "10")], "10"), ([("01", "0", "10")], "10"),
                      ([("1\n", "0", "10")], "10")):
        with pytest.raises(mod.ExposureError):
            run(rows, cap, mod)
    assets, cap = book(mod, [("1", "0", "10")])
    with pytest.raises(mod.ExposureError):
        mod.evaluate(assets * 2, cap, "USD")


def load(source, name):
    mod = types.ModuleType(name)
    sys.modules[name] = mod   # dataclasses look their module up
    try:
        exec(compile(source, name, "exec"), mod.__dict__)
    finally:
        del sys.modules[name]
    return mod


def test_the_original_passes_the_mutation_check():
    check(load(SOURCE, "exposure_original"))


@pytest.mark.parametrize("name", MUTANTS)
def test_mutants_are_caught(name):
    before, after = MUTANTS[name]
    assert SOURCE.count(before) == 1, "the mutation no longer applies"
    mod = load(SOURCE.replace(before, after), "exposure_mutant")
    with pytest.raises(BaseException) as caught:
        check(mod)
    assert not isinstance(caught.value, (KeyboardInterrupt, SystemExit, NameError, SyntaxError))
