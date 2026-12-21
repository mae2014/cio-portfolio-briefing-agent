"""The integrity band: on every screen, naming the review whose register was altered, in English and French."""

from __future__ import annotations

import threading

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from analyst_helpers import BASE
from test_plain_ui import OFFLINE, until  # noqa: F401
from workspace_helpers import SECOND, SECOND_NAME, flip, workspace

from cio_agent.server import make_server

playwright_api = pytest.importorskip("playwright.sync_api")
A = BASE["reporting"]["runId"]
TEXT = {"en": ("Integrity check failed.", "the decision register has been altered", "Every other review opens and reads as usual."),
        "fr": ("La vérification d’intégrité a échoué.", "le registre des décisions a été altéré", "Toutes les autres revues s’ouvrent et se lisent normalement.")}


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=[OFFLINE])
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture()
def opened(browser, tmp_path):
    made = []

    def go(altered=True, width=1440, lang="en"):
        w = workspace(tmp_path / str(len(made)))
        if altered:
            flip(w["b"] / "decisions.jsonl", 1)
        srv = make_server(0, w["ws"])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        context = browser.new_context(viewport={"width": width, "height": 900 if width > 400 else 780}, reduced_motion="reduce")
        page = context.new_page()
        page.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective));")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(live_session.url(srv.server_address[1], "/?notour"))
        page.wait_for_selector("#prep", state="attached")
        until(page, "SETUP.checked && MODE === 'app'")
        page.evaluate("l => setLang(l)", lang)
        made.append((srv, context, page, errors))
        return page
    yield go
    for srv, context, page, errors in made:
        assert errors == [] and page.evaluate("window.__csp") == []
        context.close()
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_the_band_names_the_altered_review_on_every_screen(opened, lang):
    page = opened(lang=lang)
    for route in ("overview", "exceptions", "policy", "briefing", "data", "checks", "runs", "system"):
        page.evaluate("r => goto(r)", route)
        band = page.locator("#integrity-bar")
        assert band.is_visible() and band.get_attribute("role") == "alert", route
        text = band.inner_text()
        assert all(t in text for t in TEXT[lang]) and SECOND_NAME in text and "cio-control verify" in text, (route, text)
        assert band.locator(f"[data-review='{SECOND}']").count() == 1 and band.locator(f"[data-review='{A}']").count() == 0
        box, ctx = band.bounding_box(), page.evaluate("document.querySelector('.ctx').getBoundingClientRect().top")
        assert box["y"] == 0 and ctx >= box["height"] - 1, route          # the band pushes the screen down, hides nothing
    page.evaluate("startOver()")
    assert page.locator("#integrity-bar").is_visible()                    # the setup screen too


def test_the_other_review_opens_and_records_as_usual(opened):
    page = opened()
    page.evaluate("id => openReview(id)", A)
    until(page, f"DB.reporting.runId === '{A}' && DEC.data && DEC.data.chain.ok")
    assert page.evaluate("DEC.data.decided") == 3 and page.locator("#integrity-bar").is_visible()
    page.evaluate("id => openReview(id)", SECOND)
    until(page, f"DB.reporting.runId === '{SECOND}' && DEC.data")
    assert page.evaluate("DEC.data.chain.ok") is False and page.evaluate("DB.reporting.institution") == SECOND_NAME


def test_a_sound_workspace_shows_no_band(opened):
    page = opened(altered=False)
    assert page.locator("#integrity-bar").count() == 0
    assert page.evaluate("document.documentElement.classList.contains('has-integrity')") is False


def test_the_band_fits_a_phone(opened):
    page = opened(width=360, lang="fr")
    band = page.locator("#integrity-bar")
    assert band.is_visible() and page.evaluate("document.documentElement.scrollWidth") <= 360
    assert page.evaluate("document.querySelector('.ctx').getBoundingClientRect().top") >= band.bounding_box()["height"] - 1
