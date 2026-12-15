"""The frontend shows exactly what the engine computed, and reaches the same contract verdicts as Python.

Runs the real engine, opens frontend/index.html in a headless browser, imports the run output and reads
the rendered page back. Skipped when Playwright or a Chromium browser is not available
(install with: pip install playwright && python -m playwright install chromium).
Set CIO_CHROME to use an existing Chrome/Chromium binary instead.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

import pytest

from cio_agent.cli import main as engine

playwright_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"  # web fonts must not decide whether tests pass
PAGE = ROOT / "frontend" / "index.html"
EXAMPLES = ROOT / "contract" / "examples"
_spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(contract)

STATUS_LABEL = {"BREACH": "Breach", "WATCH": "Watch", "OK": "Within range"}


@pytest.fixture(scope="module")
def browser():
    if not PAGE.exists():
        pytest.skip("frontend/index.html not built (run `make frontend`)")
    with playwright_api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox", OFFLINE]) if exe else p.chromium.launch(args=[OFFLINE])
        except Exception as exc:  # no browser installed in this environment
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture(scope="module")
def engine_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("run")
    code = engine(["--config", str(ROOT / "config/example.yaml"), "--data-dir", str(ROOT / "data/sample"),
                   "--output", str(out / "briefing.md"), "--run-output", str(out / "run_output.json")])
    assert code == 0
    return out / "run_output.json", json.loads((out / "run_output.json").read_text(encoding="utf-8"))


def open_page(browser, route="data"):
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{PAGE.as_uri()}?sample&notour#{route}")
    page.wait_for_selector(".ws #ws-run:not(:empty)")
    return page, errors


def details(page, selector: str) -> str:
    """Text of the Details drawer, where technical facts are kept."""
    page.click("#details-btn")
    text = page.inner_text(selector)
    page.keyboard.press("Escape")
    return text


def import_file(page, path: Path) -> bool:
    page.set_input_files("#file-in", str(path))
    page.wait_for_timeout(400)
    return page.is_visible("#err-sheet.open")


def money_m(n: float, floor: float = 5_000_000) -> str:
    from cio_agent.formats import short
    return short(n, limit=floor)


def column(values, n: float, floor: float = 5_000_000) -> str:
    from cio_agent.formats import Column
    return Column(values, "USD", limit=floor).cell(n)


def test_imported_engine_run_is_displayed_exactly(browser, engine_run):
    path, data = engine_run
    page, errors = open_page(browser)
    assert not import_file(page, path), page.inner_text("#err-list")
    assert details(page, "#sys .vstate .a") == "IMPORTED_UNVERIFIED"

    page.click('[data-nav="overview"]')
    for p in data["policy"]:
        row = page.locator(f'tr[data-asset="{p["asset"]}"]')
        assert row.locator('[data-k="current"]').inner_text() == f"{p['current']:.2f}\u00a0%"
        shown = row.locator('[data-k="status"]')                   # a state most classes share is said once above the table
        if shown.count():
            assert shown.inner_text().strip() == STATUS_LABEL[p["status"]]
        else:
            assert f"Unless stated: {STATUS_LABEL[p['status']]}" in page.inner_text("#alloc .card-s")
    page.click("#liq [data-panel=liquidity]")                     # dated rows and stress table: in the liquidity panel
    for r in data["liquidity"]:
        shown = page.locator(f'.liq-row[data-period="{r["period"]}"] [data-k="projectedCash"]').inner_text()
        assert shown == money_m(r["projectedCash"])
    assert data["liquidityStress"], "sample config defines stress scenarios"
    for st in data["liquidityStress"]:
        row = page.locator(f'tr[data-scenario="{st["name"]}"]')
        stress = [v for s in data["liquidityStress"] for v in (s["lowestCash"], s["fundingGap"])]
        assert row.locator('[data-k="lowestCash"]').inner_text() == column(stress, st["lowestCash"])
        assert row.locator('[data-k="fundingGap"]').inner_text() == column(stress, st["fundingGap"])
    page.keyboard.press("Escape")
    stats = page.locator(".stat .v").all_inner_texts()
    assert stats[0] == str(len(data["exceptions"]))
    assert page.locator(f'#alloc tbody [data-k="status"]:has-text("{STATUS_LABEL["BREACH"]}")').count() == sum(p["status"] == "BREACH" for p in data["policy"])
    assert stats[1] == money_m(min(r["projectedCash"] for r in data["liquidity"]))
    assert stats[2] == str(len(data["reviewQueue"]))

    page.click('[data-nav="exceptions"]')
    ids = page.locator(".ri").evaluate_all("els => els.map(e => e.dataset.exc)")
    assert ids == [e["id"] for e in data["exceptions"]]  # engine order, nothing added or dropped

    assert data["artifacts"]["briefingSha256"] in details(page, "#details-body")
    assert errors == []
    page.close()


@pytest.mark.parametrize("name", ["valid_with_findings.json", "zero_exceptions.json", "stale_inputs.json", "corrupted.json"])
def test_browser_and_python_reach_the_same_verdict(browser, name):
    path = EXAMPLES / name
    report = contract.validate(json.loads(path.read_text(encoding="utf-8")))
    py_errors = sorted(c["id"] for c in report["invariants"] if c["level"] == "error" and c["violations"])
    page, errors = open_page(browser)
    rejected = import_file(page, path)
    if report["state"] == "REJECTED":
        assert rejected
        ui_errors = sorted(set(re.findall(r"\b(C\d\d)\b", page.inner_text("#err-list"))))
        assert ui_errors == py_errors
    else:
        assert not rejected
        ui_state = details(page, "#sys .vstate .a")
        expected = "BLOCKED_DATA_QUALITY" if report["state"] == "BLOCKED_DATA_QUALITY" else "IMPORTED_UNVERIFIED"
        assert ui_state == expected
        page.click("#details-btn")
        page.click('#details [data-goto="checks"]')
        py_warnings = sorted(c["id"] for c in report["invariants"] if c["level"] == "warning" and c["violations"])
        ui_rows = page.locator("tr[data-rule]").evaluate_all(
            "els => els.filter(e => e.innerText.includes('notice')).map(e => e.dataset.rule)")
        assert sorted(ui_rows) == py_warnings
    assert errors == []
    page.close()


def test_bundled_page_shows_a_cleared_engine_run(browser):
    page, errors = open_page(browser, "overview")
    assert details(page, "#sys .vstate .a") == "BUNDLED_SAMPLE"
    bundled = page.evaluate("BUNDLED")
    assert contract.validate(bundled)["state"] == "DATA_QUALITY_CLEARED"
    assert bundled["reporting"]["engineVersion"].startswith("cio-portfolio-briefing-agent v")
    assert errors == []
    page.close()


def test_first_visit_guide_opens_only_on_demand_closes_and_stays_closed(browser):
    """Opening the sample never opens the guide by itself; Help opens it; Escape closes it; it does not reopen on the next visit."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{PAGE.as_uri()}?sample#overview")
    page.wait_for_selector("#prep")
    page.wait_for_timeout(800)
    assert not page.is_visible("#tour.open") and not page.is_visible("#scrim.open")
    page.click("#help-btn")
    page.click("#help-menu [data-tour-open]")
    page.wait_for_selector("#tour.open")
    assert "1 / 4" in page.inner_text("#tour .tour-k")
    page.click("[data-tour-next]")
    assert "2 / 4" in page.inner_text("#tour .tour-k")
    page.keyboard.press("Escape")
    page.wait_for_timeout(100)
    assert not page.is_visible("#tour.open")
    page.reload()
    page.wait_for_timeout(800)
    assert not page.is_visible("#tour.open")
    assert page.is_visible("#prep") and page.is_visible("#liq-chart")
    assert errors == []
    ctx.close()


def test_an_opening_below_the_floor_is_shown_as_the_lowest_cash(browser, tmp_path):
    """LIQ-001 (FIN-002): cash already below the floor at the data cutoff is the low point and a Liquidity finding."""
    from test_liquidity_opening import FILES, SETTINGS

    from cio_agent.server import run_engine
    status, body = run_engine(SETTINGS, FILES)
    assert status == 200, body
    data = body["run"]
    path = tmp_path / "run_output.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    page, errors = open_page(browser)
    assert not import_file(page, path), page.inner_text("#err-list")
    page.click('[data-nav="overview"]')
    floor = data["validationPolicy"]["liquidityFloor"]
    assert page.locator(".stat .v").all_inner_texts()[1] == money_m(data["liquidityOpening"]["cash"], floor)
    assert page.locator("[data-prep-liq] .dot.crit").count() == 1
    page.click('[data-nav="exceptions"]')
    ids = page.locator(".ri").evaluate_all("els => els.map(e => e.dataset.exc)")
    assert "LIQ-OPENING" in ids and ids == [e["id"] for e in data["exceptions"]]
    assert errors == []
    page.close()


def test_a_file_older_than_22_says_the_opening_was_not_checked(browser, tmp_path):
    """LIQ-001: a 2.1 run has no opening test; the cash figure says so instead of passing for checked."""
    d = json.loads((ROOT / "contract" / "examples" / "valid_with_findings.json").read_text(encoding="utf-8"))
    d.pop("liquidityOpening")
    d["contractVersion"] = "2.1.0"
    path = tmp_path / "run_21.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    page, errors = open_page(browser)
    assert not import_file(page, path), page.inner_text("#err-list")
    page.click('[data-nav="overview"]')
    assert page.locator("[data-prep-liq] [data-opening-unchecked]").inner_text() == "opening not checked"
    page.close()
    page, errors2 = open_page(browser)                            # the bundled 2.2 run carries no such mark
    page.click('[data-nav="overview"]')
    assert page.locator("[data-opening-unchecked]").count() == 0
    assert errors == [] and errors2 == []
    page.close()


def test_the_chart_start_point_opens_the_opening_finding(browser, tmp_path):
    """LIQ-001R (idea from package A): a start point below the floor leads to LIQ-OPENING, like any dated point."""
    from test_liquidity_opening import FILES, SETTINGS

    from cio_agent.server import run_engine
    run = run_engine(SETTINGS, FILES)[1]["run"]
    path = tmp_path / "opening_breach.json"
    path.write_text(json.dumps(run), encoding="utf-8")
    page, errors = open_page(browser)
    assert not import_file(page, path), page.inner_text("#err-list")
    page.click('[data-nav="overview"]')
    hit = page.locator('.lc-s:not(.off) .lc-hit[data-lc-period="opening"]')
    assert hit.count() >= 1
    hit.last.click()                                              # the four series share the start point; the forecast is on top
    page.wait_for_function("currentRoute === 'exceptions'")
    assert page.evaluate("EXC_STATE.sel") == "LIQ-OPENING"
    assert errors == []
    page.close()
