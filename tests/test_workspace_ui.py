"""End to end in a real browser: empty workspace -> five files -> local engine -> overview."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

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


def fill_and_add(page, folder: Path):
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


def test_new_user_starts_empty_and_reaches_a_drafted_review(browser, port):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Africa/Nairobi")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector(".su")
    assert "No review yet" in page.inner_text(".ws")
    assert "sample" not in page.inner_text("body").lower()
    assert not page.is_visible("#tour.open")          # no guide before there is anything to show
    fill_and_add(page, ROOT / "data" / "sample")
    page.click("#su-run")
    page.wait_for_selector("#prep", timeout=20000)
    assert "Test Foundation · review 9–13 Nov 2026" in page.inner_text(".ws")
    assert "Test Foundation" in page.inner_text("#page")
    # The review is kept: reopening the workspace lands on it, and it is listed in the left bar.
    page.goto(f"http://127.0.0.1:{port}/")
    page.wait_for_selector("#prep", timeout=20000)
    assert "Test Foundation" in page.inner_text("#nav")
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
