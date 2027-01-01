"""LIQ-002: exact amounts at every boundary other than the CSV files (YAML, HTTP, browser).

The CSV boundary is covered by test_liq002_ingestion.py. Here: the cash floor of the YAML configuration, the floor of
an /api/run request as written in its JSON body, and the browser's unit conversion and reopening. Each amount is either
carried exactly or refused by name; a refused run saves nothing.
"""

from __future__ import annotations

import http.client
import json
import re
import shutil
import subprocess
import threading
from decimal import Decimal
from pathlib import Path

import pytest
from declared_dates import declared
from test_plain_ui import browser, until  # noqa: F401  (fixture)

from cio_agent.loader import InputError, load_settings
from cio_agent.server import make_server, run_engine

ROOT = Path(__file__).resolve().parents[1]

SETTINGS = {"institution": "Floor test (synthetic)", "reporting_period_start": "2026-12-28", "reporting_period_end": "2026-12-31",
            "data_cutoff": "2026-12-31T17:00:00+00:00", "committee_date": "2027-01-04", "currency": "USD",
            "source_dates": declared("2026-12-31")}
FILES = {
    "portfolio.csv": "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n"
                     "Cash,2007000,0,0,2026-12-31\nPublic Equity,60000000,0,0,2026-12-31\n",
    "policy.csv": "asset_class,target_pct,min_pct,max_pct\nCash,20,0,100\nPublic Equity,80,0,100\n",
    "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n2027-01-10,0,0,none\n",
    "managers.csv": "manager,asset_class,status,watchlist,update,action,owner,due_date\nM1,Public Equity,Active,no,ok,none,Team,2027-01-15\n",
    "compliance.csv": "exception_id,category,description,policy_limit,observed_value,materiality,status,owner,due_date,source_ref\n"
                      "C1,Ops,none,none,none,Low,Closed,Ops,2027-01-15,ref\n",
}


# ---------- YAML configuration ----------

def _config(tmp_path, written: str) -> Path:
    text = (ROOT / "config" / "example.yaml").read_text(encoding="utf-8")
    path = tmp_path / "config.yaml"
    path.write_text(re.sub(r"(?m)^(\s*liquidity_floor:).*$", rf"\g<1> {written}", text), encoding="utf-8")
    return path


@pytest.mark.parametrize("written,expected", [
    ("5000000", "5000000"), ("2007000", "2007000"), ("2006999.99", "2006999.99"), ("10000000.005", "10000000.005"),
    ("0.0099999999", "0.0099999999"), ("'10000000'", "10000000"), ("1_000_000", "1000000"), ("1.0e+7", "10000000"),
    ("9007199254740992", "9007199254740992"),
])
def test_yaml_floor_is_the_written_value(tmp_path, written, expected):
    assert Decimal(repr(load_settings(_config(tmp_path, written)).liquidity_floor)) == Decimal(expected)


@pytest.mark.parametrize("written", ["9007199254740993", "12345678901234567.89", "1000000000000000.01", ".inf", ".nan",
                                     "0x10", "true", "'1,000'", "'1e3'", "''"])
def test_yaml_floor_that_cannot_be_carried_exactly_is_refused_by_name(tmp_path, written):
    with pytest.raises(InputError, match="liquidity_floor"):
        load_settings(_config(tmp_path, written))


def test_yaml_other_settings_keep_their_meaning(tmp_path):
    """Only the amount is read as written: percentages and days are parsed by YAML as before."""
    path = _config(tmp_path, "5000000")
    path.write_text(path.read_text(encoding="utf-8").replace("max_asset_class_concentration_pct: 45.0",
                                                            "max_asset_class_concentration_pct: 4_5.0"), encoding="utf-8")
    assert load_settings(path).max_asset_class_concentration_pct == 45.0


def test_yaml_negative_floor_keeps_its_message(tmp_path):
    with pytest.raises(InputError, match="Invalid monitoring thresholds"):
        load_settings(_config(tmp_path, "-1"))


# ---------- HTTP: the amount as written in the request ----------

@pytest.fixture()
def server(tmp_path):
    srv = make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], tmp_path / "ws"
    srv.shutdown()
    srv.server_close()


def post_raw(port: int, floor_json: str):
    """The request body is written by hand, so the floor's digits are exactly the ones a client would send."""
    body = json.dumps({"settings": SETTINGS, "files": FILES})
    body = body.replace('"settings": {', '"settings": {"liquidity_floor": ' + floor_json + ", ", 1)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    conn.request("POST", "/api/run", body=body.encode(), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
    r = conn.getresponse()
    return r.status, json.loads(r.read())


def saved(ws: Path) -> list[Path]:
    return sorted(ws.glob("reviews/*/settings.json"))


@pytest.mark.parametrize("floor_json,cash_status", [
    ("2007000", "OK"),             # cash equal to the floor
    ("2007000.0", "OK"),
    ('"2007000"', "OK"),           # the browser sends decimal text
    ("2007000.01", "CONSTRAINT"),  # one cent short
    ('"2007000.01"', "CONSTRAINT"),
    ("2007000.0000001", "CONSTRAINT"),
])
def test_http_floor_is_classified_on_the_written_value(server, floor_json, cash_status):
    port, ws = server
    status, body = post_raw(port, floor_json)
    assert status == 200, body
    expected = Decimal(json.loads(floor_json) if floor_json.startswith('"') else floor_json)
    assert Decimal(repr(body["run"]["validationPolicy"]["liquidityFloor"])) == expected
    assert body["run"]["liquidityOpening"]["status"] == cash_status
    kept = json.loads(saved(ws)[0].read_text(encoding="utf-8"))["liquidity_floor"]
    assert isinstance(kept, (int, float)) and Decimal(repr(float(kept))) == expected   # reopened exactly as used


@pytest.mark.parametrize("floor_json", ["9007199254740993", "12345678901234567.89", '"9007199254740993"', "NaN", "Infinity",
                                        "-Infinity", '"1e3"', '"1,000"', '"abc"', '""', "null", "true", "[]", "-0.01", '"-5"'])
def test_http_floor_that_cannot_be_carried_exactly_is_refused_and_nothing_is_saved(server, floor_json):
    port, ws = server
    status, body = post_raw(port, floor_json)
    assert status == 400 and body["ok"] is False and "liquidity_floor" in body["error"], body
    assert not saved(ws) and not list(ws.glob("reviews/*/run_output.json"))


def test_python_callers_keep_passing_floats(tmp_path):
    status, body = run_engine({**SETTINGS, "liquidity_floor": 2007000.0}, FILES, tmp_path / "ws")
    assert status == 200 and body["run"]["liquidityOpening"]["status"] == "OK"


# ---------- browser: unit conversion and reopening ----------

def _dec_scale_js() -> str:
    src = (ROOT / "frontend" / "src" / "setup.js").read_text(encoding="utf-8")
    start = src.index("function decScale(")
    return src[start:src.index("\n}\n", start) + 3]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_browser_unit_scaling_is_exact_on_the_written_digits():
    cases = [("2.007", 6, "2007000"), ("2.007", 9, "2007000000"), ("2006999.99", 0, "2006999.99"), ("0.5", 6, "500000"),
             ("1.23456789", 6, "1234567.89"), ("007", 0, "7"), ("2007000", -6, "2.007"), ("500000", -6, "0.5"),
             ("1", -9, "0.000000001"), ("12.", 6, "12000000"), (".5", 6, "500000"), ("0", 9, "0"),
             ("1e3", 0, None), ("-1", 0, None), ("1,000", 0, None), ("", 6, None), ("abc", 6, None), (".", 6, None)]
    script = _dec_scale_js() + f"\nconsole.log(JSON.stringify({json.dumps([[t, e] for t, e, _ in cases])}.map(([t, e]) => decScale(t, e))))"
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [expected for *_, expected in cases]
    # the old binary multiplication, for the record: it is what this replaces
    assert 2.007 * 1e6 != 2007000


def test_browser_sends_the_exact_floor_and_reopens_it(browser, tmp_path):  # noqa: F811
    """2.007 million is sent as exactly 2007000 and reopens as 2.007 million; the cash equal to it is OK."""
    srv = make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        page.goto(f"http://127.0.0.1:{port}/?notour")
        page.wait_for_selector(".su")
        page.fill("[name=institution]", SETTINGS["institution"])
        page.select_option("[name=floor_unit]", "1000000")
        page.fill("[name=liquidity_floor]", "2.007")
        assert page.evaluate("[floorText(), floorAmount()]") == ["2007000", 2007000]
        sent = page.evaluate("""async ([files, dates]) => {
            const settings = { ...SETUP.s, liquidity_floor: floorText() };
            const s = JSON.stringify({ settings: { ...settings, reporting_period_start: '2026-12-28', reporting_period_end: '2026-12-31',
              data_cutoff: '2026-12-31T17:00:00+00:00', committee_date: '2027-01-04', currency: 'USD', source_dates: dates }, files });
            const r = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: s });
            return [s.includes('"liquidity_floor":"2007000"'), await r.json()]; }""", [FILES, declared("2026-12-31")])
        assert sent[0] is True and sent[1]["ok"] is True, sent[1].get("error")
        run = sent[1]["run"]
        assert run["validationPolicy"]["liquidityFloor"] == 2007000 and run["liquidityOpening"]["status"] == "OK"
        page.close()
        page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        page.goto(f"http://127.0.0.1:{port}/?notour")
        until(page, "typeof SETUP !== 'undefined' && SETUP.checked")
        assert page.evaluate("[String(SETUP.s.liquidity_floor), +SETUP.s.floor_unit, floorText()]") == ["2.007", 1000000, "2007000"]
        page.context.close()
    finally:
        srv.shutdown()
        srv.server_close()
