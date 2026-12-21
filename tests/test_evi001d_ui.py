"""EVI-001D in a real browser: a file's date is declared on the setup screen; an undated file is shown as such; another
currency is refused in words."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

import test_workspace_ui as workspace_ui  # noqa: E402

from cio_agent.server import CSV_FILES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"


browser, port, fill_and_add = workspace_ui.browser, workspace_ui.port, workspace_ui.fill_and_add   # shared fixtures


def open_setup(browser, port):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Africa/Nairobi")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    return ctx, page, errors


def data_checks(page):
    page.evaluate("goto('data')")
    page.wait_for_selector("#page .tbl")
    return page.inner_text("#page")


def test_a_declared_date_reaches_the_review_and_the_undated_files_say_so(browser, port):
    ctx, page, errors = open_setup(browser, port)
    fill_and_add(page, SAMPLE)
    assert page.locator("[data-su-date]").count() == 4            # portfolio.csv is dated by its own valuation dates
    assert "Dated by its valuation dates." in page.inner_text(".su")
    page.fill("[data-su-date='policy.csv']", "2026-11-10")
    page.dispatch_event("[data-su-date='policy.csv']", "change")
    assert page.input_value("[data-su-date='policy.csv']") == "2026-11-10"
    page.click("#su-run")
    page.wait_for_selector("#prep", timeout=20000)
    inputs = {i["file"]: i for i in page.evaluate("DB.inputs")}
    assert inputs["policy.csv"]["asOf"].startswith("2026-11-10") and inputs["policy.csv"]["status"] == "VERIFIED"
    assert inputs["managers.csv"]["status"] == "VALID"
    data_checks(page)
    assert page.locator("#page td .res", has_text="date not declared").count() == 3   # the age column: not "recent"
    assert page.locator("#page td", has_text="date not declared, age not checked").count() == 3   # the source column
    assert errors == []
    ctx.close()


def test_another_currency_is_refused_in_words(browser, port, tmp_path):
    for f in CSV_FILES:
        (tmp_path / f).write_text((SAMPLE / f).read_text(encoding="utf-8"), encoding="utf-8")
    lines = (tmp_path / "portfolio.csv").read_text(encoding="utf-8").splitlines()
    (tmp_path / "portfolio.csv").write_text("\n".join([lines[0] + ",currency", *(x + ",EUR" for x in lines[1:])]) + "\n", encoding="utf-8")
    ctx, page, errors = open_setup(browser, port)
    fill_and_add(page, tmp_path)
    page.click("#su-run")
    page.wait_for_selector(".su-block", timeout=20000)
    assert "Amounts are never converted." in page.inner_text(".su-block")
    assert errors == []
    ctx.close()
