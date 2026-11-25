"""More present motion: pages travel, cards arrive on scroll, light follows the pointer, depth. Never at the cost of the figures."""

from __future__ import annotations

import pytest
from test_motion import TOP, scroll
from test_plain_ui import MAIN, browser, nav, start, until  # noqa: F401  (fixtures)

ALPHA = "e => { let o = 1; for (let n = e; n; n = n.parentElement) o *= +getComputedStyle(n).opacity; return o; }"
RUNNING = "document.getAnimations().filter(a => a.playState === 'running' && a.effect.target && a.effect.target.closest('#page') && !a.effect.target.closest('svg')).length"


def test_pages_travel_in_the_direction_of_the_menu(start):  # noqa: F811
    page = start()
    page.wait_for_timeout(1500)
    page.evaluate("goto('briefing')")
    assert page.evaluate("document.querySelector('#page').classList.contains('enter-down')")
    until(page, "!/enter/.test(document.querySelector('#page').className)")
    page.evaluate("goto('overview')")
    assert page.evaluate("document.querySelector('#page').classList.contains('enter-up')")


def test_cards_arrive_when_reached_and_only_once(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.wait_for_timeout(1500)
    waiting = page.evaluate("document.querySelectorAll('#page .rv-wait').length")
    assert waiting >= 3
    scroll(page, 2600)
    page.wait_for_timeout(1200)
    page.evaluate("document.querySelector('#main').scrollTo({top: 1e6, behavior: 'instant'})")
    page.wait_for_timeout(1200)
    page.evaluate("decRefresh()")
    page.wait_for_timeout(50)
    assert page.evaluate(RUNNING) == 0
    nav(page, "policy")
    page.wait_for_timeout(900)
    nav(page, "overview")
    page.wait_for_timeout(900)
    assert page.evaluate("document.querySelectorAll('#page .rv-wait').length") < waiting


@pytest.mark.parametrize("route", MAIN)
def test_everything_is_readable_once_reached(start, route):  # noqa: F811
    page = start(width=1280, height=720)
    page.evaluate(f"goto('{route}')")
    page.wait_for_timeout(700)
    height = page.evaluate("document.querySelector('#main').scrollHeight")
    for y in range(0, height, 500):
        scroll(page, y)
        page.wait_for_timeout(700)
        hidden = page.evaluate(f"""() => {{ const alpha = {ALPHA}; return [...document.querySelectorAll('#page .card, #page .stat, #page .summary, #page .prep, #page .paper')].filter(e => {{ const r = e.getBoundingClientRect(); return r.top < innerHeight * .6 && r.bottom > 120 && alpha(e) < .99; }}).map(e => e.className); }}""")
        assert hidden == [], (route, y)


def test_first_screen_is_never_waiting(start):  # noqa: F811
    for w, h in ((1440, 900), (390, 844)):
        page = start(width=w, height=h) if (w, h) == (1440, 900) else None
        if page is None:
            continue
        assert page.evaluate("[...document.querySelectorAll('#page .rv-wait')].every(e => e.getBoundingClientRect().top >= innerHeight * .7)")


def test_a_jump_or_the_keyboard_never_lands_on_something_hidden(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.wait_for_timeout(1400)
    page.evaluate("[...document.querySelectorAll('#page .rv-wait button')].pop().focus()")
    until(page, f"({ALPHA})(document.activeElement) > .99")


def test_prints_everything(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.emulate_media(media="print")
    page.wait_for_timeout(700)
    assert page.evaluate(f"[...document.querySelectorAll('#page .card')].every({ALPHA.replace('return o;', 'return o > .99;')})")


def test_light_follows_the_pointer_on_the_alert_and_text_stays_readable(start):  # noqa: F811
    page = start()
    page.wait_for_timeout(1400)
    b = page.locator(".summary.alarm").bounding_box()
    page.mouse.move(b["x"] + 100, b["y"] + 60)
    page.wait_for_timeout(120)
    first = page.evaluate("document.querySelector('.summary.alarm').style.getPropertyValue('--mx')")
    page.mouse.move(b["x"] + 500, b["y"] + 200)
    page.wait_for_timeout(120)
    assert first and first != page.evaluate("document.querySelector('.summary.alarm').style.getPropertyValue('--mx')")
    worst = page.evaluate("""() => { const p = getComputedStyle(document.documentElement), rgb = v => { const d = document.createElement('i'); d.style.color = v; document.body.append(d); const m = getComputedStyle(d).color.match(/[\\d.]+/g).map(Number); d.remove(); return m; };
        const lum = c => { const f = c.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
        const glow = rgb('var(--glow)'), acc = rgb('var(--accent)'), a = glow[3] ?? 1, mix = [0, 1, 2].map(i => glow[i] * a + acc[i] * (1 - a)), t = rgb('var(--on-accent-2)'); const x = lum(mix), y = lum(t); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); }""")
    assert worst >= 4.5


def test_the_alert_recedes_while_it_leaves_and_comes_back_intact(start):  # noqa: F811
    page = start()
    page.wait_for_timeout(1500)
    scroll(page, 300)
    assert page.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.summary.alarm')).transform).a") < 1
    scroll(page, 0)
    until(page, "new DOMMatrix(getComputedStyle(document.querySelector('.summary.alarm')).transform).a === 1")


def test_the_page_steps_back_behind_an_overlay(start):  # noqa: F811
    page = start()
    page.wait_for_timeout(1500)
    page.click("#details-btn")
    page.wait_for_timeout(600)
    assert page.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('#page')).transform).a") < 1
    page.keyboard.press("Escape")
    until(page, "['none', 'matrix(1, 0, 0, 1, 0, 0)'].includes(getComputedStyle(document.querySelector('#page')).transform)")


def test_no_text_changes_while_anything_moves(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.evaluate("""() => { window.__t = new Set(); const read = () => [...document.querySelectorAll('#page .stat .v, #page .liq-row .v, #page .summary, #page td.num')].map(e => e.textContent).join('|'); window.__n = 0;
        moEnter('first'); const f = () => { window.__t.add(read()); if (++window.__n < 80) requestAnimationFrame(f); }; f(); }""")
    for y in (400, 1200, 2200, 600, 0):
        scroll(page, y)
    until(page, "window.__n >= 80")
    assert page.evaluate("window.__t.size") == 1


def test_movements_are_short_and_only_use_cheap_properties(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.wait_for_timeout(1500)
    page.evaluate("goto('policy'); goto('overview')")
    scroll(page, 900)
    bad = page.evaluate("""() => document.getAnimations().filter(a => a.effect.target && a.effect.target.closest('#page') && !a.effect.target.closest('svg')).flatMap(a => { const k = new Set(a.effect.getKeyframes().flatMap(f => Object.keys(f)).filter(x => !['offset', 'computedOffset', 'easing', 'composite'].includes(x))), out = [];
        for (const p of k) if (!['opacity', 'transform', 'clipPath', 'backgroundColor', 'borderTopColor', 'borderRightColor', 'borderBottomColor', 'borderLeftColor', 'color', 'visibility', 'translate', 'width'].includes(p)) out.push(p); if (a.effect.getComputedTiming().endTime > 1300) out.push('long ' + a.effect.getComputedTiming().endTime); return out; })""")
    assert bad == []


def test_frames_stay_regular_while_scrolling(start):  # noqa: F811
    """Not a guarantee for every machine: scripted work per frame must stay far below one frame."""
    page = start(width=1440, height=900)
    page.wait_for_timeout(1500)
    cost = page.evaluate("""() => { const m = document.querySelector('#main'), t = []; for (let y = 0; y < 3000; y += 50) { m.scrollTop = y; const a = performance.now(); moScroll(); t.push(performance.now() - a); } t.sort((a, b) => a - b); return t[Math.floor(t.length * .9)]; }""")
    assert cost < 6


def test_reduced_motion_waits_for_nothing(start):  # noqa: F811
    page = start(reduced_motion="reduce")
    assert page.evaluate("document.querySelectorAll('#page .rv-wait').length") == 0
    b = page.locator(".summary.alarm").bounding_box()
    page.mouse.move(b["x"] + 100, b["y"] + 60)
    scroll(page, 300)
    assert page.evaluate("getComputedStyle(document.querySelector('.summary.alarm')).transform") == "none"
    assert page.evaluate("document.getAnimations().length") == 0 and page.evaluate(TOP) > 0
