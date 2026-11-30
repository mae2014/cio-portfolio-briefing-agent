"""One formatter (docs/EDITORIAL.md, section 3): the engine, the Control and the screen write every figure the same way."""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from cio_agent import formats as f

ROOT = Path(__file__).resolve().parents[1]
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def plain(text):
    return text.replace(" ", " ").replace(" ", " ")


@pytest.mark.parametrize("value, en, fr", [
    (1_500_000_000, "1.50 bn XAF", "1,50 Md XAF"), (230_000_000, "230 m XAF", "230 M XAF"), (45_000, "45,000 XAF", "45 000 XAF"),
    (-1_475_000_000, "−1.48 bn XAF", "−1,48 Md XAF"), (0, "0 XAF", "0 XAF"), (999_999_999, "1.00 bn XAF", "1,00 Md XAF"),
    (999_999.6, "1.00 m XAF", "1,00 M XAF"), (22_500_000, "22.5 m XAF", "22,5 M XAF"), (1_234_567_890_123, "1.23 tn XAF", "1 235 Md XAF")])
def test_amounts_of_the_charter(value, en, fr):
    assert plain(f.money(value, "XAF")) == en and plain(f.money(value, "XAF", "fr")) == fr


def test_percentages_points_ranges_and_dates_of_the_charter():
    assert [plain(f.pct(17.25, lang, table=t)) for lang in ("en", "fr") for t in (True, False)] == ["17.25 %", "17.3 %", "17,25 %", "17,3 %"]
    assert [plain(f.points(7.25, lang)) for lang in ("en", "fr")] == ["+7.25 pp", "+7,25 pts"]
    assert f.points(-5) .startswith("−") and plain(f.span(5, 15)) == "5–15 %"
    assert [plain(x) for x in (f.day_year("2026-11-26"), f.day_year("2026-11-26", "fr"), f.day_table("2026-11-26"), f.day_table("2026-11-26", "fr"))] == [
        "26 Nov 2026", "26 nov. 2026", "26 Nov 2026", "26/11/2026"]
    column = f.Column([2_200_000, -750_000], "XAF")
    assert (column.header, column.cell(2_200_000), column.cell(-750_000)) == ("XAF m", "2.20", "−0.75")
    assert f.Column([2_200_000], "XAF", "fr").header == "M XAF"


def test_a_value_never_reads_like_a_limit_it_does_not_equal():
    assert plain(f.money(1_504_999_999, "XAF", limit=1_500_000_000)) == "1.505 bn XAF" and plain(f.money(1_500_000_000, "XAF", limit=1_500_000_000)) == "1.50 bn XAF"
    assert plain(f.pct(22.04, limits=[22])) == "22.04 %" and plain(f.pct(22, limits=[22])) == "22.0 %"
    rnd = random.Random(4)
    for _ in range(3000):
        limit = rnd.randrange(1, 10**rnd.randrange(3, 13))
        value = limit + rnd.choice([-1, 1]) * rnd.randrange(1, 10**rnd.randrange(1, 8))
        for lang in f.LANGUAGES:
            assert f.short(value, lang, limit) != f.short(limit, lang, limit), (value, limit)
            c = f.Column([value, limit], "X", lang, limit)
            assert c.cell(value) != c.cell(limit) or c.decimals == 9


@node
def test_screen_and_engine_write_the_same_characters():
    rnd = random.Random(8)
    amounts = [rnd.randrange(-10**e, 10**e) for e in (3, 5, 6, 7, 9, 10, 12, 14) for _ in range(150)] + [10**e + d for e in (6, 9, 12) for d in (-5_000_001, -1, 0, 1, 5_000_000)]
    amounts += [rnd.uniform(-1e11, 1e11) for _ in range(400)] + [0, 999_999.5, 999_999.4, -0.4]
    weights = [rnd.uniform(0, 100) for _ in range(400)] + [rnd.randrange(0, 800) / 8 for _ in range(400)] + [22.004, 22.0, 45.001, 1e-5, -5.0]
    limits = [22, 45, 10]
    js = ((ROOT / "frontend" / "src" / "i18n.js").read_text(encoding="utf-8")
          + "\nlet DB={reporting:{currency:'XAF'},policy:[{min:22,max:45}],validationPolicy:{concentrationCapPct:10,liquidityFloor:5000000}}; const {a,w}=JSON.parse(require('fs').readFileSync(0,'utf8')); const out={};"
          "for(const l of ['en','fr']){LANG=l;out[l]={money:a.map(v=>FMT.money(v)),short:a.map(v=>FMT.short(v,null)),full:a.map(v=>FMT.full(v)),signed:a.map(v=>FMT.signed(v)),col:a.map(v=>{const c=FMT.column([v,5000000]);return c.header+c.cell(v)}),"
          "pct:w.map(v=>FMT.pct(v)),tab:w.map(v=>FMT.pct(v,true)),pp:w.map(v=>FMT.points(v)),plain:w.map(v=>FMT.plain(v)),dates:['2026-11-26','2026-02-01'].map(d=>FMT.day(d)+FMT.dayYear(d)+FMT.dayTable(d)),period:[FMT.period('2026-11-09','2026-11-13'),FMT.period('2026-11-30','2026-12-04'),FMT.period('2026-12-30','2027-01-02')],words:[0,1,2,12,13].map(n=>FMT.words(n)+FMT.words(n,true))}}"
          "console.log(JSON.stringify(out))")
    out = json.loads(subprocess.run(["node", "-e", "const CATALOG={en:{},fr:{}};" + js], input=json.dumps({"a": amounts, "w": weights}), capture_output=True, text=True, check=True).stdout)
    for lang in f.LANGUAGES:
        o = out[lang]
        assert o["money"] == [f.money(v, "XAF", lang, 5_000_000) for v in amounts]
        assert o["short"] == [f.short(v, lang) for v in amounts]
        assert o["full"] == [f.full(v, "XAF", lang) for v in amounts]
        assert o["signed"] == [f.money(v, "XAF", lang, plus=True) for v in amounts]
        assert o["col"] == [(lambda c: c.header + c.cell(v))(f.Column([v, 5_000_000], "XAF", lang, 5_000_000)) for v in amounts]
        assert o["pct"] == [f.pct(v, lang, limits) for v in weights] and o["tab"] == [f.pct(v, lang, limits, table=True) for v in weights]
        assert o["pp"] == [f.points(v, lang) for v in weights] and o["plain"] == [f.plain(v, lang) for v in weights]
        assert o["dates"] == [f.day(d, lang) + f.day_year(d, lang) + f.day_table(d, lang) for d in ("2026-11-26", "2026-02-01")]
        assert o["period"] == [f.period(*p, lang) for p in (("2026-11-09", "2026-11-13"), ("2026-11-30", "2026-12-04"), ("2026-12-30", "2027-01-02"))]
        assert o["words"] == [f.words(n, lang) + f.words(n, lang, True) for n in (0, 1, 2, 12, 13)]


@pytest.mark.parametrize("name", ["app", "guide", "setup", "decisions", "analyst", "art", "liqchart", "details", "systemmap"])
def test_no_other_module_formats_a_figure(name):
    code = (ROOT / "frontend" / "src" / f"{name}.js").read_text(encoding="utf-8")
    assert not re.search(r"toLocaleString|Intl\.|currencyDisplay", code)
    # what is left of toFixed places drawings (coordinates and CSS), never a text
    for line in code.split("\n"):
        for m in re.finditer(r"toFixed", line):
            around = line[max(0, m.start() - 90):m.end() + 40]
            assert re.search(r"=\"|px|%|points|\bM\$|' '|\.join|style|delay|begin|at = v|px \*", around), around
