"""End to end in a real browser: empty workspace -> five files -> local engine -> overview."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

import lot3_page  # noqa: E402
from declared_dates import UNDATED_FILES  # noqa: E402

from cio_agent.server import CSV_FILES, make_server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"  # web fonts must not decide whether tests pass


@pytest.fixture(scope="module")
def browser():
    if not (ROOT / "frontend" / "index.html").exists():
        pytest.skip("frontend/index.html not built (run `make frontend`)")
    with playwright_api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox", OFFLINE]) if exe else p.chromium.launch(args=[OFFLINE])
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture()
def port(tmp_path):
    srv = make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def fill_and_add(page, folder: Path, dated: bool = True):
    page.fill("[name=institution]", "Test Foundation")
    page.fill("[name=liquidity_floor]", "5000000")
    page.fill("[name=data_cutoff]", "2026-11-13T17:00")
    page.fill("[name=reporting_period_start]", "2026-11-09")
    page.fill("[name=reporting_period_end]", "2026-11-13")
    page.fill("[name=committee_date]", "2026-11-17")
    with page.expect_file_chooser() as fc:
        page.click("#su-drop")
    fc.value.set_files([str(folder / f) for f in CSV_FILES])
    page.locator(".su-file.ok").nth(4).wait_for()
    if dated:  # C-1: an undated file stops the run, so each file other than portfolio.csv is declared at the cutoff day
        for name in UNDATED_FILES:
            page.fill(f"[data-su-date='{name}']", "2026-11-13")
            page.dispatch_event(f"[data-su-date='{name}']", "change")


def test_new_user_starts_empty_and_reaches_a_drafted_review(browser, port, tmp_path):
    """Lot 3 (option A): the first run is 3.0.0, saved and listed, not displayed. The display assertions run on the
    frozen 2.2.0 review opened from the list; what cannot run until lot 4 is in RESTORE_IN_LOT_4 below."""
    ws = tmp_path / "ws"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Africa/Nairobi")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    assert "No review" in page.inner_text(".ws")
    assert "sample" not in page.inner_text("body").lower()
    assert not page.is_visible("#tour.open")          # no guide before there is anything to show
    before = lot3_page.held(page)
    fill_and_add(page, ROOT / "data" / "sample")
    page.click("#su-run")
    new_id = lot3_page.run_not_shown(page, ws, [], before)
    assert not page.is_visible("#tour.open")          # nothing is displayed, so no guide either
    # The original display assertions, on the frozen 2.2.0 review of the same files saved beside it, opened from the list.
    lot3_page.save_frozen(ws)
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_function(f"() => document.body.innerText.includes({lot3_page.SENTENCE!r})")   # latest is 3.0.0
    assert set(page.evaluate(lot3_page.IDS)) == {new_id, lot3_page.OLD}
    lot3_page.open_from_list(page)
    assert "Illustrative Investment Office (synthetic) · 9–13\u00a0Nov\u00a02026" in page.inner_text(".ws")
    assert "Illustrative Investment Office (synthetic)" in page.inner_text("#page")
    page.click("#details-btn")
    assert "Saved on this computer" in page.inner_text("#details")
    page.keyboard.press("Escape")
    assert "sample" not in page.inner_text("#nav").lower()
    # "New review" goes back to an empty setup, prefilled with the last institution, and stays there.
    page.click("[data-su-new]")
    page.wait_for_selector(".su")
    assert page.input_value("[name=institution]") == "Test Foundation"
    assert errors == []
    ctx.close()


def test_engine_refusal_is_explained_in_the_setup_screen(browser, port, tmp_path):
    for f in CSV_FILES:
        (tmp_path / f).write_text((ROOT / "data" / "sample" / f).read_text(encoding="utf-8"), encoding="utf-8")
    policy = tmp_path / "policy.csv"
    policy.write_text(policy.read_text().replace("Public Equity,40,35,45", "Public Equity,41,35,45"))
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Africa/Nairobi")
    page = ctx.new_page()
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    fill_and_add(page, tmp_path)
    page.click("#su-run")
    page.wait_for_selector(".su-block")
    text = page.inner_text(".su-block")
    assert "100%" in text and "policy.csv" in text
    assert page.is_visible(".su")                     # still on setup, files kept
    ctx.close()


def test_guide_opens_at_once_after_the_first_review_and_never_on_a_reopened_one(browser, port, tmp_path):
    """The guide's veil once caught a click made about a second after a saved review reopened. It now opens only right
    after a review is created, in the same turn as the review appears, never over an open panel and never on reopening.
    Lot 3 (option A): the created review is 3.0.0 and not displayed, so the guide does not open; "opens at once" is in
    RESTORE_IN_LOT_4. Reopening, from the list, is tested on the frozen 2.2.0 review."""
    ws = tmp_path / "ws"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Africa/Nairobi")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    before = lot3_page.held(page)
    fill_and_add(page, ROOT / "data" / "sample")
    page.click("#su-run")
    lot3_page.run_not_shown(page, ws, [], before)
    assert not page.evaluate("TOUR.open || document.querySelector('#scrim').classList.contains('open')")
    lot3_page.save_frozen(ws)
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    lot3_page.open_from_list(page)
    page.wait_for_timeout(1500)
    assert not page.evaluate("TOUR.open || document.querySelector('#scrim').classList.contains('open')")
    page.evaluate("localStorage.removeItem('cio.tour.v1')")
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    lot3_page.open_from_list(page)
    page.wait_for_timeout(1500)
    assert not page.evaluate("TOUR.open")                       # a reopened review never opens it, even when it was never seen
    page.evaluate("detailsOpen(); guideBoot()")
    assert not page.evaluate("TOUR.open")                       # never over an open panel
    assert errors == []
    ctx.close()


# Lot 3, option A: the original assertions that cannot run while the page does not display 3.0.0 reviews. Lot 4 must
# restore each, quoted as it was at f7b9615.
RESTORE_IN_LOT_4 = {
    "test_new_user_starts_empty_and_reaches_a_drafted_review": [
        'page.wait_for_selector("#prep", timeout=20000)   # right after page.click("#su-run")',
        'assert "Test Foundation · 9–13\\u00a0Nov\\u00a02026" in page.inner_text(".ws")',
        'assert "Test Foundation" in page.inner_text("#page")',
        '# The review is kept: reopening the workspace lands on it, and it is listed in the left bar.',
        'page.goto(f"http://127.0.0.1:{port}/"); page.wait_for_selector("#prep", timeout=20000)',
        'assert "Test Foundation" in page.inner_text("#nav")',
    ],
    "test_guide_opens_at_once_after_the_first_review_and_never_on_a_reopened_one": [
        'page.wait_for_selector("#prep", timeout=20000)   # right after page.click("#su-run")',
        "assert page.evaluate(\"TOUR.open && document.querySelector('#scrim').classList.contains('open')\")   # at once, no timer",
        'page.goto(f"http://127.0.0.1:{port}/"); page.wait_for_selector("#prep", timeout=20000)   # reopening lands on the review',
    ],
}
