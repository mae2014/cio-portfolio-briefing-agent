"""Contract 3.0, group 8 (docs/CONTRACT-3.0-SPEC.md, section 11): random parity, and the exact total of section 6.1.

(1) 10,000 reports written by the engine from seeded synthetic books, read by both product validators: zero disagreement,
    with at least 500 reports of each block status, 1,000 with an unavailable operand, 1,000 with an overlap and 1,000
    books of 9 or more classes. One report in ten is also read with `totalMarketValue` moved by one unit in the last place:
    both validators reject it.
(2) 20,000 seeded books: the engine's total, the Python validator's and the browser module's are the same double, and
    that double is the correctly rounded value of the exact sum, computed independently with rational numbers.

Seeds are fixed and recorded here. Synthetic data only; nothing is saved (no workspace).
"""

from __future__ import annotations

import json
import math
import random
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest
from lot3_books import book

from cio_agent import contract_v3
from cio_agent.export import reference_total
from cio_agent.server import run_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contract" / "tests"))
from v3_support import NODE, javascript_views, view  # noqa: E402

REPORT_SEED, REPORTS = 20261230, 10_000
BOOK_SEED, BOOKS = 20261231, 20_000
TOO_LONG = "1" + "0" * 256          # 257 code points as a market value: NOT_CALCULATED (VALUE_TOO_LONG)


def amount(r: random.Random) -> str:
    whole = r.randint(1, 10 ** r.randint(1, 11))      # at most 15 significant digits: the loader keeps the text exactly
    places = r.choice((0, 0, 1, 2, 2, 3, 4))
    return f"{whole}.{r.randint(0, 10 ** places - 1):0{places}d}" if places else str(whole)


def limit(r: random.Random, x: float) -> str:
    return format(round(min(100.0, max(0.0, x)), r.choice((0, 0, 1, 2, 3, 6))), "f").rstrip("0").rstrip(".") or "0"


def random_book(r: random.Random) -> tuple[dict, dict, str]:
    """One book and the block status it is meant to give (counted from the output, not trusted)."""
    n = r.randint(2, 14)
    names = ["Cash"] + [f"Class {i:02d}" for i in range(1, n)]
    values = [amount(r) for _ in names]
    kind = r.choices(("withheld", "too_long", "calculated"), weights=(15, 10, 75))[0]
    if kind == "too_long":
        values[r.randrange(n)] = TOO_LONG
    total = sum(Decimal(v) for v in values)
    cuts = sorted(r.sample(range(1, 100), n - 1)) if n <= 99 else []
    targets = [b - a for a, b in zip([0, *cuts], [*cuts, 100])]
    rows = []
    for name, value, target in zip(names, values, targets):
        w = float(Decimal(value) * 100 / total)
        low, high = limit(r, w - r.uniform(-4, 6)), limit(r, w + r.uniform(-4, 6))
        low = min(Decimal(low), Decimal(target)) == Decimal(low) and low or str(target)      # the loader asks
        high = max(Decimal(high), Decimal(target)) == Decimal(high) and high or str(target)  # min <= target <= max
        rows.append((name, value, str(target), low, high))
    if kind == "calculated" and r.random() < 0.25:             # an operand the engine must refuse: INVALID, TOO_LONG
        i = r.randrange(n)
        rows[i] = (*rows[i][:3], "1e-300", rows[i][4])
    cap = limit(r, r.uniform(15, 70))
    buffer = r.choice(("0", "0.5", "1", "2.25"))
    settings, files = book(rows, cap=cap, buffer=buffer, undated=("managers.csv",) if kind == "withheld" else ())
    return settings, files, kind


@pytest.fixture(scope="module")
def reports() -> list[dict]:
    r = random.Random(REPORT_SEED)
    out = []
    for _ in range(REPORTS):
        settings, files, _ = random_book(r)
        status, body = run_engine(settings, files)
        assert status == 200, body
        out.append(body["run"])
    return out


def _unavailable(block: dict) -> bool:
    return any(a[k].get("state") == "UNAVAILABLE" for a in block.get("assets", ()) for k in ("upper", "lower", "concentration"))


def test_g8_the_reports_meet_the_minimum_counts(reports):
    statuses = Counter(d["economicExposure"]["status"] for d in reports)
    assert min(statuses[s] for s in ("CALCULATED", "NOT_CALCULATED", "WITHHELD")) >= 500, statuses
    assert sum(_unavailable(d["economicExposure"]) for d in reports) >= 1_000
    assert sum(any(a["overlap"] for a in d["economicExposure"].get("assets", ())) for d in reports) >= 1_000
    assert sum(len(d["policy"]) >= 9 for d in reports) >= 1_000


def _both(docs: list[dict], tmp_path: Path) -> tuple[list[dict], list[dict]]:
    texts = [json.dumps(d).encode("utf-8") for d in docs]
    py = [view(contract_v3.validate_bytes(t)) for t in texts]
    return py, (javascript_views(texts, tmp_path) if NODE else py)


def test_g8_zero_disagreement_between_the_engine_and_each_validator(reports, tmp_path):
    py, js = _both(reports, tmp_path)
    for i, (d, p, j) in enumerate(zip(reports, py, js)):
        expected = "BLOCKED_DATA_QUALITY" if d["economicExposure"]["status"] == "WITHHELD" else "DATA_QUALITY_CLEARED"
        assert (p["state"], p["codes"]) == (expected, []), (i, p)
        assert j == p, i


def test_g8_one_ulp_off_the_total_is_rejected_by_both(reports, tmp_path):
    docs = []
    for i, d in enumerate(reports[::10]):
        e = json.loads(json.dumps(d))
        e["reporting"]["totalMarketValue"] = math.nextafter(d["reporting"]["totalMarketValue"], math.inf if i % 2 else -math.inf)
        docs.append(e)
    py, js = _both(docs, tmp_path)
    for p, j in zip(py, js):
        assert (p["state"], p["codes"], p["stage"]) == ("REJECTED", ["EXPOSURE_TOTAL"], "6"), p
        assert j == p


JS_TOTALS = r"""
const rules = require(process.argv[1]), fs = require('fs'), books = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
process.stdout.write(JSON.stringify(books.map(b => rules.toDouble(rules.totalOf({policy: b.map(v => ({marketValue: v}))})))));
"""


def test_g8_twenty_thousand_totals_are_the_correctly_rounded_exact_sum(tmp_path):
    r = random.Random(BOOK_SEED)
    books = []
    for _ in range(BOOKS):
        texts = [amount(r) for _ in range(r.randint(1, 40))]
        books.append([float(t) for t in texts])            # what the loader holds: one double per written amount
    # Section 6.1: the exact sum of the shortest round-trip texts of the doubles; Fraction -> float rounds correctly
    oracle = [float(sum((Fraction(repr(v)) for v in b), Fraction(0))) for b in books]
    assert [reference_total(b) for b in books] == oracle
    assert [contract_v3._double(contract_v3.total_of({"policy": [{"marketValue": v} for v in b]})) for b in books] == oracle
    if NODE:
        index = tmp_path / "books.json"
        index.write_text(json.dumps(books), encoding="utf-8")
        run = subprocess.run([NODE, "-e", JS_TOTALS, str(ROOT / "frontend" / "src" / "contract_v3.js"), str(index)],
                             capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stderr[-2000:]
        assert json.loads(run.stdout) == oracle
    # the books are not trivial: the exact total differs from the naive running float sum in a share of them
    assert sum(sum(b) != o for b, o in zip(books, oracle)) >= 100


def test_g8_a_book_where_a_28_digit_sum_would_round_the_other_way(tmp_path):
    """Written by hand. 1,267,650,600,228,229,400,000,000,000,000 is the shortest text of 2**100; adding
    142,234,191,560,501 and 0.4 puts the exact sum 202.6 below the midpoint between 2**100 and 2**100 + 2**48, so its
    nearest double is 2**100. Summed in a 28-digit decimal context, the first addition already rounds above the midpoint
    and the double would be 2**100 + 2**48: the total must be summed exactly (section 6.1)."""
    rows = [("Equity", "1267650600228229400000000000000", "60", "0", "100"), ("Credit", "142234191560501", "35", "0", "100"),
            ("Cash", "0.4", "5", "0", "100")]
    settings, files = book(rows, cap="100")
    status, body = run_engine(settings, files)
    assert status == 200, body
    run = body["run"]
    assert run["reporting"]["totalMarketValue"] == float(2 ** 100)
    assert run["economicExposure"]["portfolioTotal"]["amount"] == "1267650600228229542234191560501.4"
    py, js = _both([run], tmp_path)
    assert (py[0]["state"], py[0]["codes"]) == ("DATA_QUALITY_CLEARED", []) and js == py


def test_g13_the_re_read_checks_the_asset_name_at_each_record(tmp_path):
    """Two classes with the same figures: their pointers swapped still point to the same cells, so only the asset name
    of the record tells them apart (section 6.5)."""
    import shutil

    from cio_agent import contract_v3 as v3
    rows = [("Alpha", "50", "50", "40", "60"), ("Cash", "50", "50", "40", "60")]
    settings, files = book(rows, cap="100")
    status, body = run_engine(settings, files, tmp_path / "ws")
    assert status == 200
    folder = Path(body["savedTo"])
    raw = (folder / "run_output.json").read_bytes()
    assert v3.validate_bytes(raw, folder / "inputs")["sourceCheck"] == "MATCH"
    doc = json.loads(raw)
    a, b = doc["economicExposure"]["assets"]
    for key in ("marketValue", "minimumPct", "maximumPct"):
        a[key]["pointer"], b[key]["pointer"] = b[key]["pointer"], a[key]["pointer"]
    assert v3.validate_bytes(json.dumps(doc).encode("utf-8"))["state"] == "DATA_QUALITY_CLEARED"   # the file alone
    r = v3.validate_bytes(json.dumps(doc).encode("utf-8"), folder / "inputs")
    assert (r["state"], r["codes"], r["sourceCheck"]) == ("REJECTED", ["SOURCE_MISMATCH"], "MISMATCH")
    shutil.rmtree(tmp_path / "ws")
