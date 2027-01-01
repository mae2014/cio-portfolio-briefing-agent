"""Lot 3, option A, in a real browser: a 3.0.0 review reaching the page by a new run, a reopen or an import is checked and
never displayed; the 2.2 review open at that moment, its source and its decisions stay exactly as they were.

The sentence is the lot 1 one, in English on every path (the French wording is for the owner to approve in lot 4)."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

from lot3_books import book  # noqa: E402

from cio_agent.server import CSV_FILES, make_server, run_engine, save_review  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "frontend" / "frozen" / "run_output-2.2.0.json"
OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"
SENTENCE = "3.0.0: DATA_QUALITY_CLEARED. Checked by the 3.0 rules; this version does not display 3.0 reviews yet."
OLD = "20261229T100822Z-caf9866cd593"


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
def workspace(tmp_path):
    """A workspace holding the frozen 2.2.0 review and, saved after it, a 3.0.0 review written by the engine."""
    ws = tmp_path / "ws"
    sample = {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}
    save_review(ws, json.loads(FROZEN.read_bytes()), "", {"institution": "Test Foundation"}, sample)
    settings, files = book([("Equity", "60", "60", "50", "70"), ("Cash", "40", "40", "30", "50")])
    status, body = run_engine(settings, files, ws)
    assert status == 200
    return ws, body["run"]


@pytest.fixture()
def page(browser, workspace):
    ws, new = workspace
    srv = make_server(0, ws)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Africa/Nairobi")
    p = ctx.new_page()
    errors: list[str] = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
    yield p, srv.server_address[1], new
    assert errors == []
    ctx.close()
    srv.shutdown()
    srv.server_close()


def state(p) -> dict:
    """What the page shows and holds of the displayed review: its run, its source, its decisions and its text."""
    return p.evaluate("""() => ({run: DB.reporting.runId, version: DB.contractVersion, source: JSON.stringify(SOURCE),
                                 mode: MODE, page: document.querySelector('#page')?.innerText || ''})""")


def open_old(p):
    p.click(f"[data-open-review='{OLD}']")
    p.wait_for_function(f"() => MODE === 'app' && DB.reporting.runId === '{OLD}'")
    p.wait_for_selector("#page")


def test_the_latest_review_being_3_0_0_the_page_stays_on_setup_and_says_why(page):
    p, _, new = page
    p.wait_for_selector(".toast", state="attached")
    assert SENTENCE in p.inner_text("body")
    assert p.evaluate("MODE") == "setup"
    assert new["reporting"]["runId"] in p.inner_html("#nav") and OLD in p.inner_html("#nav")


def test_reopening_a_3_0_0_review_leaves_the_open_2_2_review_untouched(page):
    p, port, new = page
    open_old(p)
    before = state(p)
    decisions_before = p.evaluate(f"fetch('/api/reviews/{OLD}/decisions').then(r => r.text())")
    assert json.loads(decisions_before)["ok"] is True
    p.click(f"[data-open-review='{new['reporting']['runId']}']")
    p.wait_for_function(f"() => document.body.innerText.includes({json.dumps(SENTENCE)})")
    assert state(p) == before
    assert p.evaluate(f"fetch('/api/reviews/{OLD}/decisions').then(r => r.text())") == decisions_before
    assert before["version"] == "2.2.0"


WORDS = {"en": ("Review saved on this computer", "Checks failed", "Compare the file with its template."),
         "fr": ("Revue conservée sur cet ordinateur", "Contrôles échoués", "Comparez le fichier avec son modèle.")}


def fill_setup(p, liquidity_date: str = "2026-11-13"):
    p.click("[data-su-new]")
    p.wait_for_selector(".su")
    p.fill("[name=institution]", "Test Foundation")
    p.fill("[name=liquidity_floor]", "5000000")
    p.fill("[name=data_cutoff]", "2026-11-13T17:00")
    p.fill("[name=reporting_period_start]", "2026-11-09")
    p.fill("[name=reporting_period_end]", "2026-11-13")
    p.fill("[name=committee_date]", "2026-11-17")
    with p.expect_file_chooser() as fc:
        p.click("#su-drop")
    fc.value.set_files([str(ROOT / "data" / "sample" / f) for f in CSV_FILES])
    p.locator(".su-file.ok").nth(4).wait_for()
    for name in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"):
        day = liquidity_date if name == "liquidity.csv" else "2026-11-13"
        p.fill(f"[data-su-date='{name}']", day)
        p.dispatch_event(f"[data-su-date='{name}']", "change")


IDS = "() => [...new Set([...document.querySelectorAll('[data-open-review]')].map(b => b.dataset.openReview))]"


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_a_new_run_giving_3_0_0_is_saved_listed_and_not_displayed(page, workspace, lang):
    p, port, _ = page
    ws, _ = workspace
    open_old(p)
    p.evaluate(f"setLang('{lang}')")
    before = {k: v for k, v in state(p).items() if k not in ("mode", "page")}
    analyst = p.evaluate("JSON.stringify(AN)")
    decisions = p.evaluate(f"fetch('/api/reviews/{OLD}/decisions').then(r => r.text())")
    assert json.loads(decisions)["ok"] is True
    fill_setup(p)
    listed = p.evaluate(IDS)
    p.click("#su-run")
    p.wait_for_selector(".su-notshown", timeout=30000)
    saved, failed, compare = WORDS[lang]
    block = p.inner_text(".su-notshown")
    assert SENTENCE in block and saved in block                    # kept in the block, not only in a passing toast
    assert failed not in p.inner_text("#main") and compare not in p.inner_text("#main")   # nothing says a check failed
    assert p.evaluate("MODE") == "setup"
    now = p.evaluate(IDS)
    assert len(now) == len(listed) + 1 and set(listed) < set(now)  # the run is kept and listed: not lost
    new_id = (set(now) - set(listed)).pop()
    on_disk = ws / "reviews" / new_id / "run_output.json"
    served = p.evaluate(f"fetch('/api/reviews/{new_id}').then(r => r.json()).then(j => JSON.stringify(j.run))")
    assert json.loads(on_disk.read_bytes()) == json.loads(served)    # the saved bytes are what the server gives back
    assert json.loads(on_disk.read_bytes())["contractVersion"] == "3.0.0"
    after = {k: v for k, v in state(p).items() if k not in ("mode", "page")}
    assert after == before                                         # DB and source of the review held: the same
    assert p.evaluate("JSON.stringify(AN)") == analyst             # Analyst state unchanged
    assert p.evaluate(f"fetch('/api/reviews/{OLD}/decisions').then(r => r.text())") == decisions
    open_old(p)                                                    # and it still opens as it was
    assert state(p)["run"] == OLD


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_a_run_really_refused_still_says_its_checks_failed(page, lang):
    p, _, _ = page
    p.evaluate(f"setLang('{lang}')")
    fill_setup(p, liquidity_date="2026-01-01")                       # stale: the engine refuses the run
    p.click("#su-run")
    p.wait_for_selector(".su-block", timeout=30000)
    assert WORDS[lang][1] in p.inner_text(".su-block") and "stale" in p.inner_text(".su-block")
    assert p.locator(".su-notshown").count() == 0


def test_after_a_reload_on_a_3_0_0_review_the_list_still_opens_a_2_2_review_and_its_decisions(page):
    p, port, _ = page
    status = p.evaluate(f"""fetch('/api/reviews/{OLD}/decisions', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{item: 'RE-01', decision: 'DEFER', author: 'Synthetic Evaluator', comment: 'Evidence pending'}})}})
        .then(r => r.status)""")
    assert status == 201
    p.reload()
    p.wait_for_function(f"() => document.body.innerText.includes({json.dumps(SENTENCE)})")
    assert p.evaluate("MODE") == "setup"
    open_old(p)
    p.wait_for_function(f"() => DEC.id === '{OLD}' && DEC.data !== null")
    assert "Evidence pending" in json.dumps(p.evaluate("DEC.data"))


def test_importing_a_3_0_0_file_is_refused_and_changes_nothing(page, tmp_path):
    p, _, new = page
    open_old(p)
    before = state(p)
    f = tmp_path / "run_output.json"
    f.write_text(json.dumps(new), encoding="utf-8")
    p.set_input_files("#file-in", str(f))
    p.wait_for_function(f"() => document.body.innerText.includes({json.dumps(SENTENCE)})")
    assert {k: v for k, v in state(p).items() if k != "page"} == {k: v for k, v in before.items() if k != "page"}
