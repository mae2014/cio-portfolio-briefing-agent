"""The visual system: readable contrast for every text on every screen, no overflow, one reserved accent, large targets."""

from __future__ import annotations

import pytest
from test_plain_ui import MAIN, browser, hover, nav, start, until  # noqa: F401  (fixtures)

SCREENS = (*MAIN, "runs", "checks", "system")
# Effective contrast of each visible text: the first opaque background among its ancestors. SVG text, disabled controls
# and decoration are left out.
CONTRAST = """() => { const lum = c => { const f = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const rgb = s => { const m = s.match(/[\\d.]+/g).map(Number); return [m[0], m[1], m[2], m.length > 3 ? m[3] : 1]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3]));
  const bg = e => { const stack = []; for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor); if (c[3] > 0) { stack.push(c); if (c[3] === 1) break; } }
    let out = [255, 255, 255]; for (const c of stack.reverse()) out = over(c, out); return out; };
  const bad = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const t = w.currentNode.textContent.trim(), e = w.currentNode.parentElement; if (!t || !e.getClientRects().length || e.closest('svg,script,style,[aria-hidden=true],:disabled,.sr-only,option')) continue;
    const s = getComputedStyle(e); if (s.visibility === 'hidden' || +s.opacity === 0) continue;
    const b = bg(e), c = over(rgb(s.color), b), a = lum(c), d = lum(b), r = (Math.max(a, d) + .05) / (Math.min(a, d) + .05), px = parseFloat(s.fontSize), large = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700);
    if (r < (large ? 3 : 4.5)) bad.push([t.slice(0, 40), r.toFixed(2), e.className]); }
  return bad; }"""


def go(page, route):
    if route in MAIN:
        nav(page, route)
    else:
        page.evaluate(f"goto('{route}')")
    page.wait_for_timeout(700)          # entrance fades are over


@pytest.mark.parametrize("route", SCREENS)
def test_every_text_is_readable(start, route):  # noqa: F811
    page = start()
    go(page, route)
    assert page.evaluate(CONTRAST) == []


def test_overlays_and_states_are_readable(start):  # noqa: F811
    page = start()
    page.click("#details-btn")
    page.wait_for_timeout(300)
    assert page.evaluate(CONTRAST) == []
    page.keyboard.press("Escape")
    page.click("#help-btn")
    assert page.evaluate(CONTRAST) == []
    page.click("#help-menu [data-tour-open]")
    page.wait_for_timeout(700)
    assert page.evaluate(CONTRAST) == []
    page.keyboard.press("Escape")
    page.click('[data-dec-toggle="RE-01"]')
    hover(page, 1)
    assert page.evaluate(CONTRAST) == []
    page.evaluate("DB.inputs[0].asOf = '2026-01-01 00:00 UTC'; render()")
    for route in ("overview", "briefing", "data"):
        go(page, route)
        assert page.evaluate(CONTRAST) == [], route


@pytest.mark.parametrize("width", [390, 768, 1024, 1440, 1920])
def test_no_horizontal_overflow(start, width):  # noqa: F811
    page = start(width=width)
    for route in SCREENS:
        page.evaluate(f"goto('{route}')")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), route
        assert page.evaluate("document.querySelector('#main').scrollWidth <= document.querySelector('#main').clientWidth"), route


def test_light_canvas_and_rounded_cards(start):  # noqa: F811
    page = start()
    r = page.evaluate("""() => { const g = (s, p) => getComputedStyle(document.querySelector(s))[p];
        return { scheme: g('html', 'colorScheme'), card: parseFloat(g('.card', 'borderRadius')), btn: parseFloat(g('.btn.primary', 'borderRadius')), primary: g('.btn.primary', 'backgroundColor'), figure: parseFloat(g('.stat .v', 'fontSize')) }; }""")
    assert r["scheme"] == "light" and r["card"] >= 24 and r["btn"] >= 18 and r["primary"] == "rgb(10, 10, 10)" and r["figure"] >= 48


def test_the_accent_panel_is_reserved_for_what_requires_attention(start):  # noqa: F811
    page = start()
    accent = page.evaluate("(() => { const d = document.createElement('i'); d.style.color = 'var(--accent)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    blue = "c => [...document.querySelectorAll('#page *')].filter(e => getComputedStyle(e).backgroundColor === c && e.getBoundingClientRect().width > 200).map(e => e.className)"
    assert page.evaluate(blue, accent) == ["summary alarm"]
    page.evaluate("DB.policy.forEach(p => { p.status = 'OK'; p.concentrationStatus = 'OK'; }); DB.liquidity.forEach(l => l.status = 'OK'); DB.exceptions = []; DB.reviewQueue = []; render()")
    assert page.evaluate(blue, accent) == []


def test_buttons_fit_their_words(start):  # noqa: F811
    """A small button is never stretched (the map drawing once lent it its own width)."""
    page = start()
    widths = page.evaluate("[...document.querySelectorAll('.card-h .btn.sm')].map(b => [b.offsetWidth, b.textContent.trim().length])")
    assert widths and all(w < 40 + n * 10 for w, n in widths)


def test_chart_tip_leaves_most_of_the_chart_visible(start):  # noqa: F811
    page = start()
    hover(page, 1)
    tip, plot = page.locator(".lc-tip").bounding_box(), page.locator("#liq-chart svg").bounding_box()
    covered = max(0, min(tip["y"] + tip["height"], plot["y"] + plot["height"]) - max(tip["y"], plot["y"])) * tip["width"]
    assert covered <= 0.4 * plot["width"] * plot["height"]


def test_visible_focus(start):  # noqa: F811
    page = start()
    for selector in (".nav-item", "#details-btn", ".btn.primary", ".lc-plot", ".stat"):
        page.keyboard.press("Tab")
        page.focus(selector)
        assert page.evaluate("s => { const e = document.querySelector(s); return getComputedStyle(e).outlineStyle !== 'none' && parseFloat(getComputedStyle(e).outlineWidth) >= 1.5; }", selector), selector
