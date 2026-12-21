"""The Analyst in a real browser, with a fake provider: consent, text, refusal, revocation. The browser calls only our server."""

from __future__ import annotations

import json
import os
import threading

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from analyst_helpers import BASE, KEY, ROOT, FakeProvider, blocks, good_summary, save

playwright_api = pytest.importorskip("playwright.sync_api")


from cio_agent.server import make_server  # noqa: E402

OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"
LABEL = "Drafted from fixed sentences; every figure checked against the review."


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox", OFFLINE]) if exe else p.chromium.launch(args=[OFFLINE])
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture()
def start(browser, tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    opened = []

    def go(*replies, **kw):
        run = kw.pop("run", None)
        save(tmp_path, run)
        provider = FakeProvider(*replies, **kw)
        srv = make_server(0, tmp_path, provider=provider)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));")
        problems, hosts = [], set()
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("request", lambda r: hosts.add(r.url.split("/")[2]))
        page.goto(live_session.url(srv.server_address[1], "/?notour"))
        page.wait_for_selector("#analyst")
        opened.append((srv, page, problems, hosts))
        return page, provider
    yield go
    for srv, page, problems, hosts in opened:
        assert problems == [] and page.evaluate("window.__csp") == [] and KEY not in page.content()
        assert {h for h in hosts if not h.startswith("127.0.0.1")} == set()
        page.close()
        srv.shutdown()
        srv.server_close()


def consent(page):
    page.click("#analyst [data-an-consent-open]")
    page.wait_for_selector("#analyst [data-an-preview]")
    page.fill("#analyst [name=an-author]", "Ada <b>Chair</b>")
    page.click("#analyst [data-an-consent-form] [type=submit]")
    page.wait_for_selector("#analyst [data-an-generate]")


def test_off_by_default_consent_shows_exactly_what_is_sent_then_draft(start):
    page, provider = start(good_summary())
    assert page.locator("[data-an-generate]").count() == 0 and provider.requests == []
    page.click("#analyst [data-an-consent-open]")
    page.wait_for_selector("#analyst [data-an-preview]")
    shown = page.locator("#analyst [data-an-preview]").text_content()
    assert "anthropic" in page.inner_text("#analyst") and "claude-haiku-5-5" in page.inner_text("#analyst")
    page.click("#analyst [data-an-consent-close]")
    consent(page)
    assert provider.requests == []                                # consent alone sends nothing
    page.click("#analyst [data-an-generate]")
    page.wait_for_selector("#analyst [data-an-text]")
    text = page.inner_text("#analyst")
    assert LABEL in text and "25.0\u00a0%" in text and "{{" not in text
    assert provider.requests[0].user in shown and provider.requests[0].system in shown and len(provider.requests) == 1
    page.click('[data-nav="data"]')
    page.click('[data-nav="overview"]')
    assert page.is_visible("#analyst [data-an-text]") and len(provider.requests) == 1


def test_finding_explanation_and_revocation(start):
    pe = next(i for i, p in enumerate(BASE["policy"]) if p["status"] == "BREACH")
    page, provider = start(blocks(("allocation_breach", f"/policy/{pe}")), good_summary())
    consent(page)
    page.click('[data-nav="exceptions"]')
    page.click("#exc-detail [data-an-generate]")
    page.wait_for_selector("#exc-detail [data-an-text]")
    assert LABEL in page.inner_text("#exc-detail") and "25.0\u00a0%" in page.inner_text("#exc-detail [data-an-text]")
    page.click('[data-nav="overview"]')
    page.fill("#analyst [name=an-author]", "Ada")
    page.click("#analyst [data-an-revoke]")
    page.wait_for_selector("#analyst [data-an-consent-open]")
    assert page.locator("[data-an-generate], [data-an-text]").count() == 0 and len(provider.requests) == 1


def test_refusal_shows_reasons_and_no_text(start):
    run = json.loads(json.dumps(BASE))
    next(p for p in run["policy"] if p["status"] == "BREACH")["asset"] = "Guaranteed notes"
    page, provider = start(good_summary(), good_summary(), run=run)
    consent(page)
    page.click("#analyst [data-an-generate]")
    page.wait_for_selector("#analyst [data-an-refused]")
    text = page.inner_text("#analyst [data-an-refused]")
    assert "Refused by the Control" in text and "FORBIDDEN_WORDING" in text and len(provider.requests) == 2
    assert page.locator("#analyst [data-an-text]").count() == 0


def test_missing_key_is_explained(start):
    page, provider = start(ready="KEY_MISSING")
    consent(page)
    assert "ANTHROPIC_API_KEY" in page.inner_text("#analyst") and page.is_disabled("#analyst [data-an-generate]")


def test_error_and_mobile(start):
    page, _ = start(RuntimeError(KEY))
    consent(page)
    page.set_viewport_size({"width": 390, "height": 844})
    page.click("#analyst [data-an-generate]")
    page.wait_for_selector("#analyst [data-an-error]")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_no_panel_without_a_saved_review(browser):
    page = browser.new_page()
    page.goto(f"{(ROOT / 'frontend' / 'index.html').as_uri()}?sample&notour")
    page.wait_for_selector("#prep")
    assert page.locator("#analyst, [data-an-generate]").count() == 0
    page.close()
