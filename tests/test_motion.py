"""The screen as a moving thing: what fits on arrival, what happens on scroll, back, selection, opening and closing."""

from __future__ import annotations

import pytest
from test_plain_ui import MAIN, browser, hover, nav, start, until  # noqa: F401  (fixtures)
from test_visual_system import CONTRAST

TOP = "document.querySelector('#main').scrollTop"


def scroll(page, y):
    page.evaluate(f"document.querySelector('#main').scrollTo({{top: {y}, behavior: 'instant'}})")
    page.wait_for_timeout(350)


def rect(page, selector):
    return page.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, height: r.height}; }", selector)


# ---------- arrival ----------

@pytest.mark.parametrize("width, height", [(1920, 1080), (1440, 900), (1280, 720), (1024, 768)])
def test_the_whole_alert_and_its_actions_are_on_the_first_screen(start, width, height):  # noqa: F811
    page = start(width=width, height=height)
    page.wait_for_timeout(1300)
    assert rect(page, ".summary.alarm")["bottom"] <= height


@pytest.mark.parametrize("width, height", [(800, 517), (390, 844), (844, 390), (360, 640)])
def test_the_alert_sentence_is_on_the_first_screen_of_small_windows(start, width, height):  # noqa: F811
    page = start(width=width, height=height)
    page.wait_for_timeout(1300)
    assert rect(page, ".summary .s")["bottom"] <= height


def test_arrival_is_one_short_sequence_and_the_alert_is_never_invisible(start):  # noqa: F811
    page = start()
    page.evaluate("""() => { const p = document.querySelector('#page'); p.className = 'page'; void p.offsetWidth; p.className = 'page first'; }""")
    ends = page.evaluate("document.getAnimations().filter(a => a.effect.target && a.effect.target.closest('#page') && !a.effect.target.closest('svg') && a.animationName !== 'alertLight').map(a => { const t = a.effect.getComputedTiming(); return t.endTime; })")
    assert ends and max(ends) <= 1200
    assert float(page.evaluate("getComputedStyle(document.querySelector('.summary')).opacity")) == 1


def test_a_refresh_does_not_replay_anything(start):  # noqa: F811
    page = start()
    page.wait_for_timeout(2500)
    page.evaluate("decRefresh()")
    page.wait_for_timeout(30)
    running = page.evaluate("document.getAnimations().filter(a => a.playState === 'running' && a.effect.target && a.effect.target.closest('#page') && a.animationName !== 'alertLight').map(a => a.animationName || a.transitionProperty)")
    assert running == []


# ---------- scroll ----------

def test_content_passes_under_a_translucent_header(start):  # noqa: F811
    page = start()
    assert page.evaluate("getComputedStyle(document.querySelector('.ctx')).position") == "absolute"
    assert not page.evaluate("document.body.classList.contains('scrolled')")
    scroll(page, 400)
    assert page.evaluate("document.body.classList.contains('scrolled')")
    assert "blur" in page.evaluate("getComputedStyle(document.querySelector('.ctx'), '::before').backdropFilter")
    scroll(page, 0)
    assert not page.evaluate("document.body.classList.contains('scrolled')")


def test_the_alert_condenses_into_the_header_and_brings_back(start):  # noqa: F811
    page = start()
    assert not page.is_visible("#attn")
    scroll(page, 1400)
    page.wait_for_selector("#attn", state="visible")
    assert "Committee decision required" in page.inner_text("#attn")
    page.click("#attn")
    until(page, f"{TOP} < 5")
    page.wait_for_selector("#attn", state="hidden")
    nav(page, "policy")
    page.wait_for_selector("#attn", state="visible")        # on another page the alert stays in reach
    page.click("#attn")
    until(page, "currentRoute === 'overview'")


def test_on_a_phone_the_alert_pill_is_at_the_thumb_and_clear_of_the_header(start):  # noqa: F811
    page = start(width=390, height=844)
    scroll(page, 1400)
    page.wait_for_selector("#attn", state="visible")
    page.wait_for_timeout(350)
    r = rect(page, "#attn")
    assert r["top"] > 700 and r["bottom"] <= 844 and r["height"] >= 44 and r["right"] < rect(page, "#totop")["left"]


def test_no_alert_pill_when_nothing_requires_review(start):  # noqa: F811
    page = start()
    page.evaluate("DB.policy.forEach(p => { p.status = 'OK'; p.concentrationStatus = 'OK'; }); DB.liquidity.forEach(l => l.status = 'OK'); DB.exceptions = []; DB.reviewQueue = []; render()")
    scroll(page, 1400)
    nav(page, "policy")
    page.wait_for_timeout(400)
    assert not page.is_visible("#attn")


def test_back_to_top(start):  # noqa: F811
    page = start()
    nav(page, "briefing")                                     # the overview fits two screens now: the longest page
    assert not page.is_visible("#totop")
    scroll(page, 2000)
    assert not page.is_visible("#totop")                     # reading down: nothing covers the figures
    scroll(page, 1800)
    page.wait_for_selector("#totop", state="visible")
    page.click("#totop")
    until(page, f"{TOP} < 5")
    page.wait_for_selector("#totop", state="hidden")


def test_anchors_stop_below_the_header(start):  # noqa: F811
    page = start(width=1440)
    nav(page, "briefing")
    for section in ("s2", "s4", "s6"):                        # the two offsets must not add up
        page.click(f'#toc [data-scroll="{section}"]')
        last = None
        for _ in range(60):                                   # until the smooth scroll has stopped
            page.wait_for_timeout(100)
            y = page.evaluate(TOP)
            if y == last:
                break
            last = y
        assert 76 <= rect(page, f"#{section}")["top"] <= 120, section


def test_sticky_columns_stay_below_the_header(start):  # noqa: F811
    page = start(width=1600)
    for route, selector in (("briefing", ".toc"), ("briefing", ".rail"), ("exceptions", ".reg")):
        nav(page, route)
        scroll(page, 600)
        assert rect(page, selector)["top"] >= 70, selector


def test_chart_draws_when_it_is_reached_and_only_once(start):  # noqa: F811
    page = start(width=1280, height=720)
    assert not page.evaluate("document.querySelector('#liq-chart').classList.contains('in')")
    page.evaluate("document.querySelector('#liq-chart').scrollIntoView({block: 'center', behavior: 'instant'})")
    until(page, "document.querySelector('#liq-chart').classList.contains('in')")
    page.wait_for_timeout(3300)
    page.evaluate("decRefresh()")
    assert page.evaluate("document.querySelector('#liq-chart').classList.contains('still')")


# ---------- navigation reflexes ----------

def test_browser_back_and_forward_move_between_pages_and_restore_the_place(start):  # noqa: F811
    page = start()
    scroll(page, 600)
    nav(page, "policy")
    until(page, f"{TOP} < 5")
    nav(page, "briefing")
    page.go_back()
    until(page, "currentRoute === 'policy'")
    page.go_back()
    until(page, "currentRoute === 'overview'")
    until(page, f"Math.abs({TOP} - 600) < 30")
    page.go_forward()
    until(page, "currentRoute === 'policy'")


def test_back_returns_to_the_same_finding(start):  # noqa: F811
    page = start()
    page.evaluate("goto('exceptions', DB.exceptions[2].id)")
    nav(page, "policy")
    page.go_back()
    until(page, "currentRoute === 'exceptions' && EXC_STATE.sel === DB.exceptions[2].id")


def test_on_a_narrow_screen_choosing_a_finding_shows_it_and_the_list_is_one_tap_away(start):  # noqa: F811
    page = start(width=390, height=844)
    page.evaluate("goto('exceptions')")
    page.wait_for_timeout(400)
    page.click(".ri >> nth=3")
    until(page, "document.querySelector('#exc-detail h2').getBoundingClientRect().top < 400 && document.querySelector('#exc-detail h2').getBoundingClientRect().top > 50")
    page.click("[data-to-list]")
    until(page, "document.querySelector('.ri.on').getBoundingClientRect().top > 50 && document.querySelector('.ri.on').getBoundingClientRect().bottom < innerHeight")


def test_on_a_wide_screen_choosing_a_finding_brings_its_title_into_view(start):  # noqa: F811
    page = start()
    nav(page, "exceptions")
    scroll(page, 700)
    page.click(".ri >> nth=2")
    until(page, "document.querySelector('#exc-detail h2').getBoundingClientRect().top > 70")
    assert not page.is_visible("[data-to-list]")


# ---------- opening and closing ----------

def test_overlays_open_and_close_with_motion_and_do_not_trap(start):  # noqa: F811
    page = start()
    page.click("#details-btn")
    assert page.evaluate("document.querySelector('#details').getAnimations().length") >= 1
    page.wait_for_timeout(500)
    assert rect(page, "#details")["right"] <= 1441
    page.keyboard.press("Escape")
    assert page.evaluate("document.querySelector('#details').getAnimations().length") >= 1
    page.click("#help-btn", timeout=1500)                    # the closing veil does not block
    page.wait_for_selector("#details", state="hidden")
    assert page.evaluate("[...document.querySelectorAll('#details button')].every(b => getComputedStyle(b).visibility === 'hidden')")


def test_the_page_behind_does_not_scroll_under_an_overlay(start):  # noqa: F811
    page = start()
    page.click("#details-btn")
    page.wait_for_timeout(350)
    page.mouse.move(200, 500)
    page.mouse.wheel(0, 800)
    page.wait_for_timeout(250)
    assert page.evaluate(TOP) == 0


def test_closed_mobile_menu_is_out_of_the_tab_order(start):  # noqa: F811
    page = start(width=390, height=844)
    assert page.evaluate("getComputedStyle(document.querySelector('.side')).visibility") == "hidden"
    page.click("#menu-btn")
    page.wait_for_timeout(350)
    assert page.evaluate("getComputedStyle(document.querySelector('.side')).visibility") == "visible"


# ---------- nothing sticks out ----------

LONG = "Fondation-internationale-d-investissement-pour-l-education-et-la-sante-de-la-region-des-grands-lacs-et-du-littoral"


@pytest.mark.parametrize("width", [360, 390, 768, 1024, 1440])
def test_very_long_names_never_stick_out(start, width):  # noqa: F811
    page = start(width=width)
    page.evaluate("n => { DB.reporting.institution = n; DB.policy[0].asset = n; DB.exceptions.forEach(e => { e.title = n; e.owner = n; }); DB.liquidityStress[0].name = n; DB.reviewQueue.forEach(r => { r.item = n; r.owner = n; r.authority = n; }); render(); }", LONG)
    for route in MAIN:
        page.evaluate(f"goto('{route}')")
        assert page.evaluate("document.querySelector('#main').scrollWidth <= document.querySelector('#main').clientWidth && document.documentElement.scrollWidth <= innerWidth"), route
        out = page.evaluate("""() => [...document.querySelectorAll('#page .card, #page .summary, #page .stat, #page .prep')].flatMap(c => { const r = c.getBoundingClientRect();
            return [...c.querySelectorAll('*')].filter(e => !e.closest('.scroll-x,svg,.lc-tip,.toc,[aria-hidden=true]') && e.getClientRects().length && e.getBoundingClientRect().right > r.right + 1).map(e => c.className + ' > ' + e.className); }).slice(0, 5)""")
        assert out == [], route


def test_rows_do_not_cross_the_rounded_corners(start):  # noqa: F811
    page = start()
    assert page.evaluate("[...document.querySelectorAll('#page .card')].filter(c => c.querySelector('.scroll-x')).every(c => ['hidden', 'clip'].includes(getComputedStyle(c).overflowX))")


def test_a_wide_table_shows_that_it_continues(start):  # noqa: F811
    page = start(width=390, height=844)
    page.evaluate("goto('data')")
    page.wait_for_timeout(300)
    assert page.evaluate("document.querySelector('.scroll-x').classList.contains('more-r')")
    page.evaluate("document.querySelector('.scroll-x').scrollLeft = 9999")
    until(page, "!document.querySelector('.scroll-x').classList.contains('more-r') && document.querySelector('.scroll-x').classList.contains('more-l')")


def test_readable_while_scrolled(start):  # noqa: F811
    page = start()
    for y in (500, 1400, 2600):
        scroll(page, y)
        assert page.evaluate(CONTRAST) == []


# ---------- reduced motion ----------

def test_reduced_motion_removes_movement_and_keeps_every_function(start):  # noqa: F811
    page = start(reduced_motion="reduce")
    assert page.evaluate("document.getAnimations().length") == 0
    assert page.evaluate("document.querySelector('#liq-chart').classList.contains('in')") or page.evaluate("getComputedStyle(document.querySelector('.lc-d')).opacity") == "1"
    scroll(page, 1400)
    page.click("#attn")
    assert page.evaluate(TOP) < 5
    page.click("#details-btn")
    page.keyboard.press("Escape")
    assert not page.is_visible("#details")


WORDS = """() => { const bad = []; const w = document.createTreeWalker(document.querySelector('#page'), NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode, e = n.parentElement; if (!e.getClientRects().length || e.closest('svg,.mono,[aria-hidden=true]')) continue;
    for (const m of n.textContent.matchAll(/[A-Za-z]{3,14}/g)) { const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); if (new Set([...r.getClientRects()].map(x => Math.round(x.top))).size > 1) bad.push(m[0] + ' in ' + e.className); } }
  return bad.slice(0, 6); }"""


@pytest.mark.parametrize("width", [360, 390, 700, 900, 1010, 1100, 1280, 1440])
def test_no_ordinary_word_is_cut(start, width):  # noqa: F811
    page = start(width=width)
    for route in MAIN:
        page.evaluate(f"goto('{route}')")
        assert page.evaluate(WORDS) == [], route


@pytest.mark.parametrize("width", [861, 1010, 1100, 1101, 1280, 1440])
def test_header_parts_never_overlap_while_the_pill_is_shown(start, width):  # noqa: F811
    page = start(width=width)
    for route in MAIN:
        page.evaluate(f"goto('{route}')")
        scroll(page, 1400)
        page.wait_for_timeout(300)
        boxes = page.evaluate("[...document.querySelectorAll('.crumbs b, #attn, #open-palette, #details-btn, #help-btn')].map(e => e.getBoundingClientRect()).filter(r => r.width).map(r => [r.left, r.right])")
        assert all(a[1] <= b[0] + 1 for a, b in zip(boxes, boxes[1:])), (route, boxes)
        assert page.evaluate("(() => { const c = document.querySelector('.crumbs'); return !c.getClientRects().length || c.scrollWidth <= c.clientWidth + 1; })()"), route
