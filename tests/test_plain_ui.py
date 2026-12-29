"""Plain screens for a committee: no technical identifier outside Details, and an interactive liquidity chart."""

from __future__ import annotations

import os
import re
import threading

import pytest
from analyst_helpers import BASE, FakeProvider, good_summary, save

playwright_api = pytest.importorskip("playwright.sync_api")

from cio_agent.server import make_server  # noqa: E402

OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"
MAIN = ("overview", "exceptions", "policy", "briefing", "data")
TECHNICAL = {
    "run id": r"\d{8}T\d{6}Z", "run id tail": r"\b[0-9a-f]{12}\b", "fingerprint": r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{8,}\b", "short fingerprint": r"[0-9a-f]{6,}…",
    "finding id": r"\b(?:ALLOC|CONC|LIQ|CMP|MGR)-[A-Z0-9]", "review item id": r"\bRE-\d", "rule id": r"\b[CW]\d\d\b", "state code": r"\b[A-Z]{4,}_[A-Z_]{3,}\b",
    "snake case": r"\b[a-z]+_[a-z_]+\b(?!\.json|\.md|\.csv)", "jargon": r"(?i)\b(?:SHA-?256|provenance|unrated|contract|hash(?:es)?|manifest|schema|unattested|invariant|deterministic|fixture|fails? closed|run output|bundled)\b",
    "engine version": r"(?i)\bengine v\d",
}


def until(page, expression, timeout=8000):
    """Like wait_for_function, without the eval in the page that the CSP forbids."""
    for _ in range(timeout // 40):
        if page.evaluate(expression):
            return
        page.wait_for_timeout(40)
    raise AssertionError(f"never true: {expression}")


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
def start(browser, tmp_path):
    opened = []

    def go(query="?notour", width=1440, height=900, **ctx):
        save(tmp_path)
        srv = make_server(0, tmp_path, provider=FakeProvider(good_summary()))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        context = browser.new_context(viewport={"width": width, "height": height}, **ctx)
        page = context.new_page()
        page.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective));")
        problems = []
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/{query}")
        page.wait_for_selector("#prep")
        until(page, "!document.querySelector('#analyst') || !/Loading/.test(document.querySelector('#analyst').textContent)")
        opened.append((srv, context, page, problems))
        return page
    yield go
    for srv, context, page, problems in opened:
        assert problems == [] and page.evaluate("window.__csp") == []
        context.close()
        srv.shutdown()
        srv.server_close()


def visible(page) -> str:
    """Everything a person can read or hover: visible text, and title, aria-label, alt and placeholder of visible elements."""
    return page.evaluate("""() => { const out = [document.body.innerText];
        for (const e of document.body.querySelectorAll('*')) { if (!e.getClientRects().length) continue;
          for (const a of ['title','aria-label','alt','placeholder']) if (e.hasAttribute(a)) out.push(e.getAttribute(a));
          if (e.tagName === 'text' || e.tagName === 'title') out.push(e.textContent); }
        return out.join('\\n'); }""")


def technical(text: str) -> dict:
    return {k: sorted(set(re.findall(p, text))) for k, p in TECHNICAL.items() if re.search(p, text)}


def nav(page, route):
    page.click(f'[data-nav="{route}"]')
    until(page, f"currentRoute === '{route}'")


# ---------- no technical identifier ----------

@pytest.mark.parametrize("route", MAIN)
def test_main_screens_show_no_technical_identifier(start, route):
    page = start()
    nav(page, route)
    assert technical(visible(page)) == {}


def test_every_finding_every_decision_panel_the_analyst_the_guide_and_the_search_are_plain(start):
    page = start()
    page.click('[data-dec-toggle="RE-01"]')
    page.select_option("[data-dec-form='RE-01'] [name=decision]", "REJECT")  # lot 2: REJECT until lot 4 (no 3.0.0 review on the page); back to APPROVE in lot 4
    page.fill("[data-dec-form='RE-01'] [name=author]", "Ada")
    page.fill("[data-dec-form='RE-01'] [name=comment]", "Synthetic comment")
    page.click("[data-dec-form='RE-01'] [type=submit]")
    page.wait_for_selector("[data-dec-seq='1']")
    page.wait_for_timeout(200)
    assert technical(visible(page)) == {}
    page.evaluate("AN.author='Ada'; anConsent('GRANT')")
    page.wait_for_selector("#analyst [data-an-generate]")
    page.click("#analyst [data-an-generate]")
    page.wait_for_selector("#analyst [data-an-text]")
    assert technical(visible(page)) == {}
    nav(page, "exceptions")
    for e in BASE["exceptions"]:
        page.click(f'[data-exc="{e["id"]}"]')
        assert technical(visible(page)) == {}, e["id"]
    page.click("#open-palette")
    assert technical(visible(page)) == {}
    page.keyboard.press("Escape")
    page.click("#help-btn")
    assert technical(visible(page)) == {}
    page.click("#help-menu [data-tour-open]")
    for _ in range(4):
        assert technical(visible(page)) == {}
        if page.is_visible("[data-tour-next]"):
            page.click("[data-tour-next]")


def test_the_check_itself_detects_each_kind_of_identifier():
    for text in ("20261122T140808Z-bf1ca4a3a278", "ALLOC-PRIVATE-EQUITY", "IMPORTED_UNVERIFIED", "c326293570b0f1a2", "7de2ead9…9c12", "RE-01", "CMP-002", "SHA-256", "C07", "allocation_band", "Engine v0.2.1"):
        assert technical(text), text
    assert technical("Private Equity stands at 25.00%, 9–13 Nov 2026, 2,200,000 USD, portfolio.csv") == {}


def test_setup_screen_is_plain(browser, tmp_path):
    srv = make_server(0, tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    page = browser.new_page()
    page.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
    page.wait_for_selector(".su")
    found = technical(visible(page))
    found.pop("snake case", None)          # column names of the files to supply
    assert found == {}
    page.close()
    srv.shutdown()
    srv.server_close()


# ---------- what moved ----------

def test_bars_are_light_and_the_review_is_named(start):
    page = start()
    for gone in ("#src-chip", ".ro", "#clock"):
        assert page.locator(gone).count() == 0
    box = page.inner_text(".ws")
    assert BASE["reporting"]["institution"] in box and "9–13\u00a0Nov\u00a02026" in box
    side = page.inner_text("#side")
    for words in ("How it works", "Runs & audit", "Saved on this computer", "processed on this computer", "Active run"):
        assert words not in side
    assert "Policy breach: Private Equity" in page.inner_text("section.summary")


def test_details_keeps_everything_and_is_keyboard_friendly(start):
    page = start()
    assert not page.is_visible("#details")
    page.focus("#details-btn")
    page.keyboard.press("Enter")
    assert page.is_visible("#details")
    text = page.inner_text("#details")
    r = BASE["reporting"]
    assert page.locator(f'#details [data-copy="{r["runId"]}"]').count() == 1
    for value in (r["runId"], "IMPORTED_UNVERIFIED", "Engine v0.2.1", "Saved on this computer", BASE["artifacts"]["briefingSha256"], BASE["manifest"]["fullHash"]):
        assert value in text, value
    for _ in range(40):
        page.keyboard.press("Tab")
        assert page.evaluate("document.querySelector('#details').contains(document.activeElement)")
    page.keyboard.press("Escape")
    page.wait_for_selector("#details", state="hidden")
    assert page.evaluate("document.activeElement.id") == "details-btn"


def test_details_of_a_finding(start):
    page = start()
    nav(page, "exceptions")
    e = BASE["exceptions"][0]
    page.click(f'[data-exc="{e["id"]}"]')
    page.click("#details-btn")
    text = page.inner_text("#details")
    for value in (e["id"], e["rule"], e["ruleRef"], *(f"{v:g}" if isinstance(v, float) else str(v) for v in e["facts"].values())):
        assert value in text, value
    assert page.locator("#details [data-copy-json]").count() == 1


@pytest.mark.parametrize("route, words", [("runs", "Runs and audit"), ("system", "How it works"), ("checks", "Contract and consistency")])
def test_technical_pages_are_reached_from_details(start, route, words):
    page = start()
    page.click("#details-btn")
    page.click(f'#details [data-goto="{route}"]')
    assert words in page.inner_text("#page")
    page.wait_for_selector("#details", state="hidden")
    nav(page, "overview")


def test_how_it_works_is_in_the_help_menu(start):
    page = start()
    page.click("#help-btn")
    page.click('#help-menu [data-goto="system"]')
    assert "How it works" in page.inner_text("#page")
    page.wait_for_selector("#help-menu", state="hidden")


def test_fingerprint_of_the_decision_register_is_in_details(start):
    page = start()
    page.click('[data-dec-toggle="RE-01"]')
    page.select_option("[data-dec-form='RE-01'] [name=decision]", "REJECT")  # lot 2: REJECT until lot 4 (no 3.0.0 review on the page); back to APPROVE in lot 4
    page.fill("[data-dec-form='RE-01'] [name=author]", "Ada")
    page.fill("[data-dec-form='RE-01'] [name=comment]", "Synthetic comment")
    page.click("[data-dec-form='RE-01'] [type=submit]")
    page.wait_for_selector("[data-dec-seq='1']")
    page.click("#details-btn")
    assert page.evaluate("DEC.data.chain.head") in page.inner_text("#details")


# ---------- what must stay visible ----------

def test_honest_status_stays_visible(start):
    page = start()
    for route in MAIN:
        nav(page, route)
        assert "Figures come from your files" in page.inner_text(".foot") and "executes nothing" in page.inner_text(".foot")


def test_sample_is_marked_on_every_screen(start):
    page = start("?sample&notour")
    for route in MAIN:
        nav(page, route)
        assert "Sample data" in page.inner_text(".ws") and "Sample data" in page.inner_text("#page")


def test_failed_checks_are_announced_in_plain_words_on_every_screen(start):
    page = start()
    page.evaluate("DB.inputs[0].asOf = '2026-01-01 00:00 UTC'; render()")
    for route in MAIN:
        nav(page, route)
        text = page.inner_text(".ws") + page.inner_text("#page")
        assert "Checks failed" in text and "portfolio.csv" in text
        assert technical(visible(page)) == {}


# ---------- interactive chart ----------

def money(n):
    from cio_agent.formats import money as written
    return written(n, BASE["reporting"]["currency"], limit=BASE["validationPolicy"]["liquidityFloor"])


def signed(n):
    from cio_agent.formats import money as written
    return written(n, BASE["reporting"]["currency"], plus=True)


def hover(page, i):
    page.locator("#liq-chart").scroll_into_view_if_needed()
    box = page.locator("#liq-chart svg").bounding_box()
    x = page.evaluate(f"LC.geo.x({i})")
    page.mouse.move(box["x"] + x / 440 * box["width"], box["y"] + box["height"] / 2)
    page.wait_for_selector("#liq-chart .lc-tip.on")


@pytest.mark.parametrize("i", range(1, len(BASE["liquidity"]) + 1))
def test_tooltip_equals_the_run(start, i):
    page = start()
    hover(page, i)
    tip, item = page.inner_text(".lc-tip"), BASE["liquidity"][i - 1]
    day = {"2026-11-17": "17\u00a0Nov\u00a02026", "2026-12-01": "1\u00a0Dec\u00a02026"}[item["period"]]
    assert day in tip and money(item["projectedCash"]) in tip and signed(item["projectedCash"] - item["floor"]) in tip
    for st in BASE["liquidityStress"]:
        v = st["path"][i - 1]["projectedCash"]
        row = page.inner_text(f'.lc-tip [data-tip="{st["name"]}"]')
        assert money(v) in row and signed(v - item["floor"]) in row
    assert page.locator(".lc-cursor.on").count() == 1


def test_tooltip_start_and_leaving(start):
    page = start()
    hover(page, 0)
    assert "Start" in page.inner_text(".lc-tip") and money(BASE["liquidityStress"][0]["startingCash"]) in page.inner_text(".lc-tip")
    page.mouse.move(5, 5)
    until(page, "!document.querySelector('.lc-tip').classList.contains('on')")


def test_text_is_exact_at_every_frame_while_moving(start):
    page = start()
    hover(page, 1)
    page.evaluate("""() => { window.__seen = []; const t = document.querySelector('.lc-tip');
        const f = () => { window.__seen.push([t.dataset.i, t.innerText, document.querySelector('.lc-cursor').getAttribute('x1')]); if (window.__seen.length < 60) requestAnimationFrame(f); }; f(); }""")
    for i in (2, 1, 0, 2, 1):
        hover(page, i)
        page.wait_for_timeout(60)
    until(page, "window.__seen.length >= 60")
    expected = {str(i): page.evaluate(f"(() => {{ LC.show({i}); return [document.querySelector('.lc-tip').innerText, document.querySelector('.lc-cursor').getAttribute('x1')]; }})()") for i in range(3)}
    for i, text, x in page.evaluate("window.__seen"):
        assert [text, x] == expected[i]


def test_legend_hides_and_shows_each_scenario(start):
    page = start()
    for st in BASE["liquidityStress"]:
        b = page.locator(f'.lc-leg button[data-lc-toggle="{st["name"]}"]')
        assert b.get_attribute("aria-pressed") == "true"
        scale = page.evaluate("[...document.querySelectorAll('.lc-ax')].map(e => e.textContent + e.getAttribute('y')).join()")
        b.click()
        assert b.get_attribute("aria-pressed") == "false"
        page.wait_for_timeout(400)
        assert page.evaluate("n => getComputedStyle(document.querySelector(`.lc-s[data-series=\"${CSS.escape(n)}\"]`)).opacity", st["name"]) == "0"
        hover(page, 1)
        assert page.locator(f'.lc-tip [data-tip="{st["name"]}"]').count() == 0
        assert page.evaluate("[...document.querySelectorAll('.lc-ax')].map(e => e.textContent + e.getAttribute('y')).join()") == scale
        b.click()
        assert b.get_attribute("aria-pressed") == "true"
    page.locator(".lc-leg button").first.click()
    nav(page, "policy")
    nav(page, "overview")
    assert page.locator('.lc-leg button[aria-pressed="false"]').count() == 1


def test_click_below_the_floor_opens_the_matching_finding(start):
    page = start()
    page.locator(f'.lc-hit[data-lc-period="{BASE["liquidity"][1]["period"]}"]').first.click()
    until(page, "currentRoute === 'exceptions'")
    assert page.evaluate("EXC_STATE.sel") == f"LIQ-{BASE['liquidity'][1]['period']}"


def test_points_above_the_floor_or_without_finding_do_not_open_anything(start):
    page = start()
    period = BASE["liquidity"][0]["period"]
    below = sum(v < BASE["liquidity"][0]["floor"] for v in [BASE["liquidity"][0]["projectedCash"], *(s["path"][0]["projectedCash"] for s in BASE["liquidityStress"])])
    assert page.locator(f'.lc-hit[data-lc-period="{period}"]').count() == below
    page.evaluate("DB.liquidity[0].projectedCash = DB.liquidity[0].floor + 1; render()")
    assert page.locator(f'.lc-hit[data-lc-period="{period}"]').count() == below - 1
    assert page.locator('.lc-hit[data-lc-period=""]').count() == 0
    page.evaluate("DB.exceptions = DB.exceptions.filter(e => e.category !== 'Liquidity'); DB.reviewQueue = DB.reviewQueue.filter(r => !r.linked.startsWith('LIQ')); render()")
    assert page.locator(".lc-hit").count() == 0


def test_keyboard(start):
    page = start()
    page.focus(".lc-plot")
    page.keyboard.press("ArrowRight")
    assert "Start" in page.inner_text(".lc-tip")
    page.keyboard.press("ArrowRight")
    assert "17\u00a0Nov\u00a02026" in page.inner_text(".lc-tip") and "17\u00a0Nov\u00a02026" in page.locator("#liq-chart [aria-live]").text_content()
    page.keyboard.press("End")
    assert "1\u00a0Dec\u00a02026" in page.inner_text(".lc-tip")
    page.keyboard.press("Escape")
    assert page.locator(".lc-tip.on").count() == 0
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Enter")
    until(page, "currentRoute === 'exceptions'")
    nav(page, "overview")
    page.focus(".lc-leg button >> nth=0")
    page.keyboard.press("Space")
    assert page.locator('.lc-leg button[aria-pressed="false"]').count() == 1
    assert page.evaluate("document.activeElement.matches('.lc-leg button')")


def test_hostile_names_are_shown_as_text(start):
    page = start()
    page.evaluate("DB.liquidityStress[0].name = '<img src=x onerror=alert(1)> \"q\"'; render()")
    hover(page, 1)
    assert "<img src=x" in page.inner_text(".lc-tip") and page.locator("#liq-chart img").count() == 0
    page.locator(".lc-leg button").first.click()


def test_reduced_motion_and_mobile(start):
    page = start(width=390, height=844, reduced_motion="reduce")
    page.locator("#liq-chart").scroll_into_view_if_needed()
    page.focus(".lc-plot")
    page.keyboard.press("End")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    tip, fig = page.locator(".lc-tip").bounding_box(), page.locator("#liq-chart").bounding_box()
    assert tip["x"] >= fig["x"] - 1 and tip["x"] + tip["width"] <= fig["x"] + fig["width"] + 1
    page.click("#details-btn")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_no_external_library():
    from analyst_helpers import ROOT
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=", html) and not re.search(r"\son(?:click|mousemove|pointermove|keydown)=", html) and "eval(" not in html


@pytest.mark.parametrize("lang", ["en", "fr"])
@pytest.mark.parametrize("opening", [8_750_000, 10_000_000])
def test_opening_liquidity_display(start, lang, opening):
    from test_liquidity_opening import FILES, SETTINGS

    from cio_agent.server import run_engine

    files = {
        **FILES,
        "portfolio.csv": FILES["portfolio.csv"].replace(
            "Cash,5000000", f"Cash,{opening}"
        ),
        "liquidity.csv": (
            "period,expected_inflows,expected_outflows,notes\n"
            "2027-01-10,3000000,0,inflow\n"
            "2027-01-15,0,4000000,outflow\n"
        ),
    }
    status, body = run_engine(SETTINGS, files)
    assert status == 200, body
    run = body["run"]

    page = start()
    page.evaluate(
        "(run) => { DB = run; goto('overview'); }", run
    )
    page.evaluate("(lang) => setLang(lang)", lang)

    breach_date = (
        "2026-12-31" if opening < 10_000_000 else "2027-01-15"
    )
    expected = page.evaluate(
        "(date) => tr('date.below_from', {date: FMT.day(date)})",
        breach_date,
    )
    assert page.locator('[data-note="below"]').text_content() == expected

    if opening == 10_000_000:
        assert not any(
            e["id"] == "LIQ-OPENING" for e in run["exceptions"]
        )
        return

    assert run["liquidityOpening"]["shortfall"] == 1_250_000

    page.evaluate("goto('exceptions', 'LIQ-OPENING')")

    expected_title = page.evaluate(
        """tr('ui.cash_below_floor_on_date',
              {date: FMT.dayYear('2026-12-31')})"""
    )
    assert page.locator(".dhead h2").text_content() == expected_title

    figures = page.locator(".figs").inner_text()
    for amount in (8_750_000, 10_000_000):
        formatted = page.evaluate("(n) => FMT.money(n)", amount)
        assert formatted in figures

    gap = page.evaluate("FMT.signed(-1250000)")
    assert gap in figures
    assert "NaN" not in figures

    nav(page, "briefing")
    assert expected_title in page.locator("#page").inner_text()
