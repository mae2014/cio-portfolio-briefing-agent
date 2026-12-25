"""Amounts: one rule for the screen, the engine's briefing and the Control, and no value leaves its box."""

from __future__ import annotations

import copy
import json
import random

import pytest
from analyst_helpers import BASE, ROOT, save
from declared_dates import declared
from test_plain_ui import browser, start  # noqa: F401  (fixtures)

from cio_agent.control import control_text
from cio_agent.server import CSV_FILES, run_engine

BIG = 1_234_567_890_123                         # 13 digits
CASES = [(v, a.replace(" ", "\u00a0"), b.replace(" ", "\u00a0")) for v, a, b in [
    (0, "0 XAF", "0"), (450_000, "450,000 XAF", "450,000"), (5_000_000, "5.00 m XAF", "5.00 m"), (999_994_999, "1.00 bn XAF", "1.00 bn"),
    (999_999_999, "1.00 bn XAF", "1.00 bn"), (1_000_000_000, "1.00 bn XAF", "1.00 bn"), (1_500_000_000, "1.50 bn XAF", "1.50 bn"),
    (1_504_999_999, "1.50 bn XAF", "1.50 bn"), (1_125_000_000, "1.13 bn XAF", "1.13 bn"),
    (-1_500_000_000, "−1.50 bn XAF", "−1.50 bn"), (25_000_000_000, "25.0 bn XAF", "25.0 bn"), (999_999_999_999, "1.00 tn XAF", "1.00 tn"),
    (BIG, "1.23 tn XAF", "1.23 tn")]]


@pytest.mark.parametrize("value, full, short", CASES)
def test_engine_rule(value, full, short):
    from cio_agent.formats import money
    from cio_agent.formats import short as abbreviate
    assert money(value, "XAF") == full and abbreviate(value) == short


def set_amount(run, value):
    run["reporting"].update(currency="XAF", totalMarketValue=value)
    run["validationPolicy"]["liquidityFloor"] = value
    for p in run["policy"]:
        p["marketValue"] = value
    for item in run["liquidity"]:
        item.update(projectedCash=value, floor=value, inflows=value, outflows=value, netFlow=value)
    return run


@pytest.mark.parametrize("value, full, short", CASES)
def test_control_rule(tmp_path, value, full, short):
    review = save(tmp_path, set_amount(copy.deepcopy(BASE), value))
    r = control_text("Cash {{money:/liquidity/0/projectedCash}}; floor {{money.m:/validationPolicy/liquidityFloor}}", review, "amounts-test")
    assert r.accepted and r.text == f"Cash {full}; floor {short}", r.violations


def test_screen_rule(start):  # noqa: F811
    page = start()
    page.evaluate("DB.reporting.currency = 'XAF'")
    for value, full, short in CASES:
        assert page.evaluate("v => [money(v), moneyM(v), FMT.short(v, null)]", value) == [full, short, full.replace("\u00a0XAF", "")], value


def test_screen_engine_and_control_agree_on_many_amounts(start, tmp_path):  # noqa: F811
    from cio_agent.formats import money, short
    from cio_agent.sourced import render
    rnd = random.Random(13)
    values = [rnd.randrange(-10**e, 10**e) for e in (5, 7, 9, 10, 12, 13) for _ in range(120)] + [10**e + d for e in (6, 9, 12) for d in (-5_000_001, -1, 0, 1, 5_000_000)] + [1_125_000_000 + k * 10_000_000 for k in range(40)]
    page = start()
    shown = page.evaluate("vs => { DB.reporting.currency = 'XAF'; return vs.map(v => [money(v), moneyM(v)]); }", values)
    fields = {"money": ["/v"], "money.m": ["/v"]}
    for v, (full, short_) in zip(values, shown):
        run = {"reporting": {"currency": "XAF"}, "validationPolicy": {"liquidityFloor": 5_000_000}, "v": v}
        assert (money(v, "XAF", limit=5_000_000), short(v, limit=5_000_000)) == (full, short_) == (render(run, "money:/v", fields), render(run, "money.m:/v", fields)), v


def scaled_run(tmp_path, factor):
    """A real engine run on the sample, every amount multiplied (XAF)."""
    files = {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}
    for name, columns in (("portfolio.csv", ("market_value",)), ("liquidity.csv", ("expected_inflows", "expected_outflows"))):
        lines = files[name].strip().split("\n")
        head = lines[0].split(",")
        out = [lines[0]]
        for line in lines[1:]:
            cells = line.split(",")
            for c in columns:
                cells[head.index(c)] = str(int(float(cells[head.index(c)]) * factor))
            out.append(",".join(cells))
        files[name] = "\n".join(out) + "\n"
    settings = {"institution": "Fondation", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13", "data_cutoff": "2026-11-13T17:00:00+03:00",
                "committee_date": "2026-11-17", "currency": "XAF", "liquidity_floor": 5_000_000 * factor,
                "source_dates": declared("2026-11-13")}
    status, body = run_engine(settings, files, tmp_path / "ws")
    assert status == 200, body
    return body


def test_one_run_reads_the_same_in_the_briefing_the_control_and_on_screen(start, tmp_path):  # noqa: F811
    body = scaled_run(tmp_path, 1000)
    run, briefing = body["run"], body["briefing"]
    review = tmp_path / "ws" / "reviews" / run["reporting"]["runId"]
    page = start()
    page.evaluate("r => { DB = r; render(); }", run)
    from cio_agent.formats import Column, full
    column = Column([v for r in run["liquidity"] for v in (r["inflows"], r["outflows"], r["netFlow"], r["projectedCash"])], "XAF", limit=run["validationPolicy"]["liquidityFloor"])
    assert column.header == "XAF bn" and "(XAF bn)" in briefing
    for i, item in enumerate(run["liquidity"]):
        text = control_text(f"{{{{money:/liquidity/{i}/projectedCash}}}}", review, "amounts-test").text
        assert text.endswith("bn\u00a0XAF") and f"| {column.cell(item['projectedCash'])} |" in briefing and page.evaluate("v => money(v)", item["projectedCash"]) == text
        page.evaluate("goto('briefing')")
        assert column.cell(item["projectedCash"]) in page.inner_text("#doc")
    floor = control_text("{{money:/validationPolicy/liquidityFloor}}", review, "amounts-test").text
    assert floor == "5.00\u00a0bn\u00a0XAF" and floor in briefing and floor in page.inner_text("#doc")
    assert any(full(5_000_000_000, "XAF") in e["permitted"] for e in run["exceptions"])


@pytest.mark.parametrize("route", ["overview", "exceptions", "policy", "briefing", "data"])
def test_never_thousands_of_millions(start, tmp_path, route):  # noqa: F811
    import re
    body = scaled_run(tmp_path, 1000)
    assert not re.search(r"\d{4,}\.\d\d\s?(?:m|bn|tn)\b|\d,\d{3}\.\d\d", body["briefing"] + json.dumps(body["run"]))
    page = start()
    page.evaluate("([r, t]) => { DB = r; resetState(); goto(t); }", [body["run"], route])
    assert not re.search(r"\d{4,}\.\d\d\s?(?:m|bn|tn)\b|\d,\d{3}\.\d\d", page.inner_text("body")) and "NaN" not in page.inner_text("body")


# ---------- boxes ----------

BOXES = """() => { const out = [], R = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  for (const [box, val] of [['.stat', '.v'], ['.fig', '.v'], ['.liq-row', '.v'], ['.kvl', 'span:last-child']]) for (const b of document.querySelectorAll('#page ' + box)) { const v = b.querySelector(val); if (!v || !v.getClientRects().length) continue;
    const a = R(v), c = b.getBoundingClientRect(); if (a.right > c.right + 1 || a.left < c.left - 1) out.push([box, v.textContent, Math.round(a.right - c.right)]); }
  const vs = [...document.querySelectorAll('#page .stat .v')].map(v => [v.textContent, R(v)]);
  vs.forEach(([t, a], i) => vs.slice(i + 1).forEach(([u, b]) => { if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) out.push(['overlap', t, u]); }));
  return out; }"""


@pytest.mark.parametrize("width", [360, 390, 768, 861, 1010, 1180, 1280, 1440, 1920])
@pytest.mark.parametrize("value", [230_000_000, 999_994_999, BIG, -BIG])
def test_no_value_leaves_its_box(start, width, value):  # noqa: F811
    page = start(width=width)
    page.evaluate("v => { DB.reporting.totalMarketValue = v; DB.validationPolicy.liquidityFloor = v; DB.liquidity.forEach(l => { l.projectedCash = v; l.floor = v; }); DB.exceptions[0].observed = money(v); DB.exceptions[0].permitted = money(v); render(); }", value)
    assert page.evaluate(BOXES) == []
    page.evaluate("goto('exceptions')")
    assert page.evaluate(BOXES) == []


@pytest.mark.parametrize("text", ["1234567890123", "1,234,567,890,123 XAF", "230.00M"])
def test_any_text_in_the_figures_row_stays_in_its_box(start, text):  # noqa: F811
    page = start(width=1010)
    page.evaluate("t => document.querySelectorAll('#page .stat .v').forEach(v => { v.textContent = t; fitFigure(v); })", text)
    assert page.evaluate(BOXES) == []


def test_ordinary_figures_stay_large(start):  # noqa: F811
    page = start(width=1440)
    assert all(s >= 48 for s in page.evaluate("[...document.querySelectorAll('#page .stat .v')].map(v => parseFloat(getComputedStyle(v).fontSize))"))
