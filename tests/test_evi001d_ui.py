"""EVI-001D in a real browser: a file's date is declared on the setup screen; an undated file stops the run (C-1);
another currency is refused in words."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

import lot3_page  # noqa: E402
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


def saved(port_dir: Path, run_id: str) -> dict:
    return json.loads((port_dir / "reviews" / run_id / "run_output.json").read_bytes())


def test_a_declared_date_reaches_the_review_and_the_undated_files_say_so(browser, port, tmp_path):
    """Lot 3 (option A): the declared date is read from the saved 3.0.0 run, which the page does not display; the Data
    checks assertions run on the frozen 2.2.0 review opened from the list. RESTORE_IN_LOT_4 quotes the rest."""
    ws = tmp_path / "ws"
    ctx, page, errors = open_setup(browser, port)
    fill_and_add(page, SAMPLE)                                     # declares each date at the cutoff day
    assert page.locator("[data-su-date]").count() == 4            # portfolio.csv is dated by its own valuation dates
    assert "Dated by its valuation dates." in page.inner_text(".su")
    page.fill("[data-su-date='policy.csv']", "2026-11-10")
    page.dispatch_event("[data-su-date='policy.csv']", "change")
    assert page.input_value("[data-su-date='policy.csv']") == "2026-11-10"
    before = lot3_page.held(page)
    page.click("#su-run")
    new_id = lot3_page.run_not_shown(page, ws, [], before)
    inputs = {i["file"]: i for i in saved(ws, new_id)["inputs"]}
    assert inputs["policy.csv"]["asOf"].startswith("2026-11-10") and inputs["policy.csv"]["status"] == "VERIFIED"
    assert inputs["managers.csv"]["status"] == "VERIFIED"
    lot3_page.save_frozen(ws)
    page.reload()
    page.wait_for_selector(".su")
    lot3_page.open_from_list(page)
    data_checks(page)
    assert page.locator("#page td .res", has_text="date not declared").count() == 0
    assert page.locator("#page td", has_text="date not declared").count() == 0
    assert errors == []
    ctx.close()


@pytest.mark.parametrize("lang, words", [("en", "this review cannot be cleared"), ("fr", "cette revue ne peut pas être validée")])
def test_an_undated_file_stops_the_run_in_words(browser, port, tmp_path, lang, words):
    """With a date left empty, the hint says it is required. Contract 3.0 (section 3.4, M3) replaces C-1: the run is no
    longer refused; the review is saved, marked BLOCKED_DATA_QUALITY with its exposure withheld, and (lot 3, option A)
    not displayed. `words` was the refusal text (RESTORE_IN_LOT_4 says what replaces it)."""
    ws = tmp_path / "ws"
    ctx, page, errors = open_setup(browser, port)
    if lang == "fr":
        page.evaluate("setLang('fr')")
    fill_and_add(page, SAMPLE, dated=False)
    hint = {"en": "Required: without this date the review cannot be cleared.",
            "fr": "Obligatoire : sans cette date, la revue ne peut pas être validée."}[lang]
    assert page.inner_text(".su").count(hint) == 4
    before = lot3_page.held(page)
    page.click("#su-run")
    new_id = lot3_page.run_not_shown(page, ws, [], before, state="BLOCKED_DATA_QUALITY")
    run = saved(ws, new_id)
    undated = [i["file"] for i in run["inputs"] if i["status"] == "UNDATED"]
    assert undated == ["policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"]
    assert (run["inputsCleared"], run["economicExposure"]["status"]) == (False, "WITHHELD")
    assert words not in page.inner_text(".su-notshown")           # nothing says the run was refused: it was kept
    assert page.is_visible(".su") and page.locator("#prep").count() == 0   # still on setup, no review displayed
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


# Lot 3, option A: the original assertions that cannot run while the page does not display 3.0.0 reviews, quoted as
# they were at f7b9615. Lot 4 restores the first two on the displayed 3.0.0 review. The third was C-1's refusal, which
# contract 3.0 (section 3.4, M3) replaced: lot 4 asserts the displayed review's mark and the undated files' names.
RESTORE_IN_LOT_4 = {
    "test_a_declared_date_reaches_the_review_and_the_undated_files_say_so": [
        'page.wait_for_selector("#prep", timeout=20000)',
        'inputs = {i["file"]: i for i in page.evaluate("DB.inputs")}   # the date read from the displayed review',
    ],
    "test_an_undated_file_stops_the_run_in_words": [
        'page.wait_for_selector(".su-block", timeout=20000)',
        'assert words in page.inner_text(".su-block")',
    ],
}
