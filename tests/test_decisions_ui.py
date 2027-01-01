"""Full journey in a real browser: record a decision, reload, find it again; correction and alteration included."""

from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

from declared_dates import declared  # noqa: E402

from cio_agent.server import CSV_FILES, make_server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
SETTINGS = {
    "institution": "Test Foundation", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13",
    "data_cutoff": "2026-11-13T17:00:00+03:00", "committee_date": "2026-11-17", "currency": "USD", "liquidity_floor": 5000000,
    "source_dates": declared("2026-11-13"),
}


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


FROZEN = ROOT / "frontend" / "frozen" / "run_output-2.2.0.json"


def saved_frozen_review(ws: Path) -> tuple[Path, dict]:
    """Lot 3 (option A): the page shows only 2.2 reviews until lot 4, so the journey runs on the frozen 2.2.0 run, saved
    as the local application saves a review: its exact bytes, the sample's files (the run's hashes match them), and the
    settings. It replaced a fresh engine run (now 3.0.0, refused by the page)."""
    run = json.loads(FROZEN.read_bytes().decode("utf-8"))
    folder = ws / "reviews" / run["reporting"]["runId"]
    (folder / "inputs").mkdir(parents=True)
    (folder / "run_output.json").write_bytes(FROZEN.read_bytes())
    (folder / "briefing.md").write_text("Frozen 2.2.0 review (synthetic).\n", encoding="utf-8")
    (folder / "settings.json").write_text(json.dumps(SETTINGS), encoding="utf-8")
    for name in (*CSV_FILES, "meta.json", "data_manifest.json"):
        (folder / "inputs" / name).write_bytes((SAMPLE / name).read_bytes())
    return folder, run


@pytest.fixture()
def workspace(tmp_path):
    folder, run = saved_frozen_review(tmp_path / "ws")
    srv = make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], folder, run
    srv.shutdown()
    srv.server_close()


@pytest.fixture()
def page(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("http://127.0.0.1:") else r.abort())  # fonts are not under test
    ctx.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));")
    pg = ctx.new_page()
    pg.problems = []
    pg.on("pageerror", lambda e: pg.problems.append(str(e)))
    yield pg
    assert pg.problems == []
    assert pg.evaluate("window.__csp") == []
    ctx.close()


def open_overview(page, port):
    page.goto(f"http://127.0.0.1:{port}/?notour")     # the first-visit guide has its own tests
    page.wait_for_selector("#prep", timeout=20000)
    for _ in range(200):                                        # wait_for_function uses eval, which the CSP forbids
        if "Loading" not in page.inner_text("#dec-progress"):
            break
        page.wait_for_timeout(40)


def fill(page, item, decision, comment, author="Ada <b>Chair</b>"):
    form = f'[data-dec-form="{item}"]'
    page.select_option(f"{form} [name=decision]", decision)
    page.fill(f"{form} [name=author]", author)
    page.fill(f"{form} [name=comment]", comment)
    page.click(f"{form} [type=submit]")


def recorded(page):
    """The decisions figure: recorded out of requested."""
    return page.evaluate("document.getElementById('dec-progress').closest('.stat').querySelector('.v').textContent")


def test_record_reload_find_again_and_correct(page, workspace):
    port, folder, run = workspace
    total = len(run["reviewQueue"])
    before = {n: (folder / n).read_bytes() for n in ("run_output.json", "briefing.md")}
    open_overview(page, port)
    assert recorded(page) == f"0/{total}"

    # From the review queue
    page.click('[data-dec-toggle="RE-01"]')
    panel = '[data-dec-panel="RE-01"]'
    page.select_option(f"{panel} [name=decision]", "DEFER")
    page.fill(f"{panel} [name=author]", "Ada")
    page.click(f"{panel} [type=submit]")                       # comment missing: the browser refuses
    assert not (folder / "decisions.jsonl").exists()
    fill(page, "RE-01", "DEFER", "Wait for the valuation\n<img src=x onerror=alert(1)>")
    page.wait_for_selector(f"{panel} [data-dec-seq='1']")
    assert recorded(page) == f"1/{total}"

    # Reload: still there, in the detail of the exception too, and shown as text
    open_overview(page, port)
    assert recorded(page) == f"1/{total}"
    assert "Defer" in page.inner_text('[data-dec-state="RE-01"]')
    page.click(f'tr[data-goto-exc="{run["reviewQueue"][0]["linked"]}"] .sub >> nth=0')
    page.wait_for_selector(f"#exc-detail {panel}")
    text = page.inner_text(f"#exc-detail {panel}")
    assert "Ada <b>Chair</b>" in text and "name given by the person" in text and "<img src=x" in text and re.search(r"\d{1,2}\u00a0\w{3}\u00a0\d{4}, \d{2}:\d{2}", text)
    assert page.locator(f"#exc-detail {panel} .dec-trail img, #exc-detail {panel} .dec-trail .w b").count() == 0

    # A correction from the detail replaces it without erasing it
    fill(page, "RE-01", "REJECT", "Corrected")                 # lot 2: REJECT until lot 4; back to APPROVE in lot 4
    page.wait_for_selector(f"#exc-detail {panel} [data-dec-seq='2']")
    page.reload()                                               # reopening a review lands on the overview
    page.wait_for_selector('[data-dec-state="RE-01"]')
    assert "Reject" in page.inner_text('[data-dec-state="RE-01"]')
    page.click('[data-dec-toggle="RE-01"]')
    page.wait_for_selector("[data-dec-seq='2']")
    assert "in force" in page.inner_text("[data-dec-seq='2']") and "replaced" in page.inner_text("[data-dec-seq='1']")
    assert "in force" not in page.inner_text("[data-dec-seq='1']")
    records = [json.loads(x) for x in (folder / "decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(r["decision"], r["supersedes"]) for r in records] == [("DEFER", None), ("REJECT", 1)]
    assert {n: (folder / n).read_bytes() for n in before} == before


def test_altered_register_is_announced_and_recording_stops(page, workspace):
    port, folder, _ = workspace
    open_overview(page, port)
    page.click('[data-dec-toggle="RE-01"]')
    fill(page, "RE-01", "REJECT", "No")
    page.wait_for_selector("[data-dec-seq='1']")
    log = folder / "decisions.jsonl"
    log.write_bytes(log.read_bytes().replace(b'"prev":"0', b'"prev":"1'))
    open_overview(page, port)
    assert "altered" in page.inner_text(".dec-alert") and "altered" in page.inner_text("#dec-progress")
    page.click('[data-dec-toggle="RE-01"]')
    assert page.locator("[data-dec-form]").count() == 0


def test_mobile_panel_does_not_overflow(page, workspace):
    page.set_viewport_size({"width": 390, "height": 844})
    open_overview(page, workspace[0])
    page.click('[data-dec-toggle="RE-01"]')
    page.wait_for_selector('[data-dec-panel="RE-01"]')
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_unsaved_sample_offers_no_recording(page, workspace):
    page.goto(f"http://127.0.0.1:{workspace[0]}/?sample&notour")
    page.wait_for_selector("#prep")
    assert page.locator("[data-dec-toggle], [data-dec-form]").count() == 0


def test_approve_on_a_2x_review_is_refused_in_the_existing_error_area_then_defer_works(page, workspace):
    """Lot 2 condition (a): the engine writes 2.2.0 until lot 3, so APPROVE is refused (REVIEW_NOT_CLEARED); the page
    shows it in the panel's existing error area, the register is unchanged, and a DEFER on the same item is recorded."""
    port, folder, run = workspace
    open_overview(page, port)
    page.click('[data-dec-toggle="RE-01"]')
    panel = '[data-dec-panel="RE-01"]'
    before = (folder / "decisions.jsonl").read_bytes() if (folder / "decisions.jsonl").exists() else b""
    fill(page, "RE-01", "APPROVE", "")
    page.wait_for_selector(f"{panel} .su-err")
    assert page.inner_text(f"{panel} .su-err").strip()
    after = (folder / "decisions.jsonl").read_bytes() if (folder / "decisions.jsonl").exists() else b""
    assert after == before
    fill(page, "RE-01", "DEFER", "Wait for the valuation")
    page.wait_for_selector(f"{panel} [data-dec-seq='1']")
    records = [json.loads(x) for x in (folder / "decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["decision"] for r in records] == ["DEFER"]
