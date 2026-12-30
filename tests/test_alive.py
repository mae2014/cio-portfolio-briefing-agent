"""The interface lives: arrival, bars, chart, three axonometric drawings. Figures never move; nothing loops but two things."""

from __future__ import annotations

import re
import threading
import time

import lot3_page
import pytest
from analyst_helpers import ROOT, FakeProvider, save
from declared_dates import UNDATED_FILES
from test_motion import scroll
from test_plain_ui import BASE, MAIN, browser, hover, nav, start, until  # noqa: F401  (fixtures)

from cio_agent import server as server_module
from cio_agent.server import CSV_FILES, make_server

SHELL = (ROOT / "frontend" / "src" / "shell.html").read_text(encoding="utf-8")
CSS = SHELL[SHELL.index("<style>"):SHELL.index("</style>")]
ALLOWED = {"opacity", "transform", "translate", "scale", "visibility", "none"}
SOURCES = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "src").glob("*.js")))


# ---------- 1. arrival ----------

@pytest.fixture()
def slow(browser, tmp_path, monkeypatch):  # noqa: F811
    opened = []

    def go(reviews=True, delay=1.2, fail=False):
        if reviews:
            save(tmp_path)
        real = server_module.list_reviews

        def late(workspace):
            time.sleep(delay)
            if fail:
                raise RuntimeError("no list")
            return real(workspace)
        monkeypatch.setattr(server_module, "list_reviews", late)
        srv = make_server(0, tmp_path, provider=FakeProvider())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.add_init_script("""window.__seen = []; new MutationObserver(() => { const p = document.querySelector('#page'); if (p) window.__seen.push([!!p.querySelector('.su'), !!p.querySelector('#prep'), !!p.querySelector('.loading')].join()); }).observe(document, {childList: true, subtree: true});""")
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/?notour", wait_until="commit")
        opened.append((srv, page))
        return page
    yield go
    for srv, page in opened:
        page.close()
        srv.shutdown()
        srv.server_close()


def test_reopening_never_shows_the_empty_setup(slow):
    page = slow()
    page.wait_for_selector(".loading")
    # read in one go: three separate reads let the review finish opening between them under load
    role, loading, body, menu = page.evaluate("() => { const l = document.querySelector('.loading'); return [l && l.getAttribute('role'), l && l.innerText, document.body.innerText, document.querySelector('#nav').innerText]; }")
    assert role == "status"
    assert not re.search(r"\d", loading) and "Set up" not in body and "New review" not in menu
    page.wait_for_selector("#prep", timeout=15000)
    assert not any(s.startswith("true") for s in page.evaluate("window.__seen"))


def test_a_new_user_gets_the_setup_after_the_neutral_state(slow):
    page = slow(reviews=False)
    page.wait_for_selector(".loading")
    page.wait_for_selector(".su", timeout=15000)
    assert page.locator(".loading").count() == 0


def test_a_failing_list_does_not_leave_the_loading_state(slow):
    page = slow(fail=True, delay=.2)
    page.wait_for_selector(".su", timeout=15000)


# ---------- 2. overview ----------

def test_figures_come_one_after_another(start):  # noqa: F811
    page = start(height=1400)
    page.evaluate("const s = document.querySelector('#page .stats'); s.classList.remove('rv-in'); void s.offsetWidth; s.classList.add('rv-in')")
    d = page.evaluate("[...document.querySelectorAll('#page .stat')].map(e => e.getAnimations().map(a => a.effect.getComputedTiming().delay)[0])")
    assert [round(b - a) for a, b in zip(d, d[1:])] == [80] * 2


def test_range_bars_fill_and_the_marker_lands_where_it_belongs(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.wait_for_timeout(1500)
    page.evaluate("""() => { window.__left = new Set(); const f = () => { document.querySelectorAll('.rb .cur').forEach((c, i) => window.__left.add(i + ':' + c.style.left + ':' + getComputedStyle(c).left)); if (!window.__stop) requestAnimationFrame(f); }; f();
        document.querySelector('[data-asset]').scrollIntoView({block: 'center', behavior: 'instant'}); }""")
    page.wait_for_timeout(250)
    running = page.evaluate("document.getAnimations().filter(a => a.effect.target?.closest('.rb')).map(a => a.animationName)")
    assert "rbFill" in running and "rbLand" in running
    page.wait_for_timeout(1800)
    page.evaluate("window.__stop = true")
    assert page.evaluate("window.__left.size") == len(BASE["policy"])                # the place never moves
    breach = next(p["asset"] for p in BASE["policy"] if p["status"] == "BREACH")
    crit = page.evaluate("(() => { const d = document.createElement('i'); d.style.color = 'var(--crit)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    assert page.evaluate("a => getComputedStyle(document.querySelector(`[data-asset=\"${a}\"] .cur`)).backgroundColor", breach) == crit


def test_the_alert_has_no_ambient_light(start):  # noqa: F811
    """Clarity: the slow light on the alert was decoration and is gone (docs/CLARITY.md)."""
    page = start()
    assert page.evaluate("document.getAnimations().filter(a => a.animationName === 'alertLight').length") == 0
    assert page.evaluate("getComputedStyle(document.querySelector('.summary.alarm'), '::after').content") in ("none", "normal")
    assert "alertLight" not in CSS


def test_row_rises_and_its_bar_thickens_on_hover(start):  # noqa: F811
    page = start()
    page.locator("[data-asset]").first.scroll_into_view_if_needed()
    page.wait_for_timeout(1800)
    page.hover("[data-asset] >> nth=1")
    page.wait_for_timeout(400)
    assert page.evaluate("new DOMMatrix(getComputedStyle(document.querySelectorAll('[data-asset]')[1]).transform).f") < 0
    assert page.evaluate("new DOMMatrix(getComputedStyle(document.querySelectorAll('[data-asset] .rb')[1]).transform).d") > 1


# ---------- 3. chart ----------

def test_curves_draw_then_the_floor_pulses_once(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.evaluate("document.querySelector('#liq-chart').scrollIntoView({block: 'center', behavior: 'instant'})")
    until(page, "document.getAnimations().some(a => a.animationName === 'lcUnveil')")
    pulse = page.evaluate("(() => { const a = document.getAnimations().find(a => a.animationName === 'lcPulse'); return a && a.effect.getComputedTiming().iterations; })()")
    assert pulse == 1
    page.wait_for_timeout(3200)
    assert page.evaluate("document.getAnimations().filter(a => a.playState === 'running' && a.effect.target?.closest('#liq-chart')).length") == 0


def test_no_pulse_when_no_curve_crosses_the_floor(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.evaluate("DB.liquidity.forEach(l => l.projectedCash = 9e6); DB.liquidityStress.forEach(s => s.path.forEach(p => p.projectedCash = 8e6)); DB.reporting.runId = '20261122T140808Z-00000000000f'; DEC.id = DB.reporting.runId; render()")
    assert page.locator(".lc-pulse").count() == 0


def test_a_line_follows_the_pointer_and_the_reading_stays_on_a_date(start):  # noqa: F811
    page = start()
    hover(page, 1)
    box = page.locator("#liq-chart svg").bounding_box()
    xs, dates = [], []
    for f in (.40, .46, .55):
        page.mouse.move(box["x"] + box["width"] * f, box["y"] + 100)
        page.wait_for_timeout(120)
        xs.append(page.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.lc-guide')).transform).e"))
        dates.append(page.get_attribute(".lc-tip", "data-i"))
    assert xs[0] < xs[1] < xs[2] and dates == ["1"] * 3


# ---------- 4. drawings ----------

@pytest.fixture()
def empty(browser, tmp_path):  # noqa: F811
    opened = []

    def go(**ctx):
        srv = make_server(0, tmp_path, provider=FakeProvider())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        c = browser.new_context(viewport={"width": 1440, "height": 900}, **ctx)
        page = c.new_page()
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.goto(f"http://127.0.0.1:{srv.server_address[1]}/?notour")
        page.wait_for_selector(".su")
        opened.append((srv, c, page))
        return page
    yield go
    for srv, c, page in opened:
        assert page.problems == []
        c.close()
        srv.shutdown()
        srv.server_close()


def add_files(page, dated: bool = False):
    for k, v in (("institution", "Test"), ("liquidity_floor", "5000000"), ("data_cutoff", "2026-11-13T17:00"), ("reporting_period_start", "2026-11-09"), ("reporting_period_end", "2026-11-13"), ("committee_date", "2026-11-17")):
        page.fill(f"[name={k}]", v)
    with page.expect_file_chooser() as fc:
        page.click("#su-drop")
    fc.value.set_files([str(ROOT / "data" / "sample" / f) for f in CSV_FILES])
    if dated:  # C-1: an undated file stops the run, so a run declares each file's date (setup form, as a user would)
        page.locator(".su-file.ok").nth(4).wait_for()
        for name in UNDATED_FILES:
            page.fill(f"[data-su-date='{name}']", "2026-11-13")
            page.dispatch_event(f"[data-su-date='{name}']", "change")


def test_files_fall_into_their_slots(empty):
    page = empty()
    add_files(page)
    until(page, "document.querySelectorAll('.su-art .fall').length === 5")
    d = page.evaluate("[...document.querySelectorAll('.su-art .fall')].map(e => e.getAnimations().map(a => a.effect.getComputedTiming().delay)[0])")
    assert len(set(d)) == 5
    page.wait_for_timeout(2200)
    assert page.evaluate("document.getAnimations().filter(a => a.playState === 'running').length") == 0
    page.fill("[name=institution]", "Other")
    assert page.locator(".su-art .fall").count() == 0                                # typing does not replay it


def test_run_drawing_shows_files_crossing_the_layers(empty, monkeypatch, tmp_path):
    real = server_module.run_engine

    def late(*a, **k):
        time.sleep(1.5)
        return real(*a, **k)
    monkeypatch.setattr(server_module, "run_engine", late)
    page = empty()
    add_files(page, dated=True)
    page.locator(".su-file.ok").nth(4).wait_for()
    before = lot3_page.held(page)
    page.click("#su-run")
    page.wait_for_selector("svg.run-art")
    text = page.inner_text(".run-box")
    for word in ("Files", "Checks", "Engine", "Briefing"):
        assert word in page.evaluate("document.querySelector('svg.run-art').textContent")
    assert not re.search(r"\d|%", text) and page.locator(".run-box [role=status], .run-box[role=status]").count() == 1
    assert page.evaluate("document.querySelectorAll('svg.run-art .run-file').length") == 5
    r = page.locator(".run-box").bounding_box()
    assert 0 <= r["y"] < 900
    # Lot 3 (option A): the run is 3.0.0, saved and not displayed; the drawing ends as it did when the review appeared.
    # Was: page.wait_for_selector("#prep", timeout=20000) (RESTORE_IN_LOT_4).
    lot3_page.run_not_shown(page, tmp_path, [], before)
    assert page.locator("svg.run-art").count() == 0


def test_a_refused_run_ends_the_drawing_and_says_why(empty, monkeypatch):
    monkeypatch.setattr(server_module, "run_engine", lambda *a, **k: (422, {"ok": False, "error": "policy.csv: target weights must add up to 100%"}))
    page = empty()
    add_files(page)
    page.locator(".su-file.ok").nth(4).wait_for()
    state = "({form: JSON.stringify(SETUP.s), disabled: document.querySelector('#su-run')?.disabled, files: Object.keys(SETUP.files).length, running: SETUP.running, error: SETUP.error})"
    try:   # same waits as before; a failure now says in which state the form was (it failed twice in full runs, never alone)
        page.click("#su-run")
        page.wait_for_selector(".su-block", timeout=10000)
    except Exception as exc:
        raise AssertionError(f"setup state: {page.evaluate(state)}") from exc
    assert page.locator("svg.run-art").count() == 0


def record(page):
    page.click('[data-dec-toggle="RE-01"]')
    page.select_option("[data-dec-form='RE-01'] [name=decision]", "REJECT")  # lot 2: REJECT until lot 4 (no 3.0.0 review on the page); back to APPROVE in lot 4
    page.fill("[data-dec-form='RE-01'] [name=author]", "Ada")
    page.fill("[data-dec-form='RE-01'] [name=comment]", "Synthetic comment")
    page.click("[data-dec-form='RE-01'] [type=submit]")
    page.wait_for_selector("[data-dec-seq]")


def test_a_recorded_decision_stacks_a_block_linked_by_a_chain(start):  # noqa: F811
    page = start()
    record(page)
    assert page.locator("svg.dec-art .block-new").count() == 1 and page.locator("svg.dec-art .chain").count() == 1
    assert page.get_attribute("svg.dec-art", "aria-hidden") == "true"
    page.wait_for_timeout(2600)
    assert page.evaluate("document.getAnimations().filter(a => a.playState === 'running' && a.effect.target?.closest('.dec-art')).length") == 0
    page.evaluate("decRefresh()")
    assert page.evaluate("document.getAnimations().filter(a => a.playState === 'running' && a.effect.target?.closest('.dec-art')).length") == 0


def test_no_block_for_a_decision_that_was_not_recorded(start):  # noqa: F811
    page = start()
    page.route("**/decisions", lambda r: r.fulfill(status=409, json={"ok": False, "error": "altered"}) if r.request.method == "POST" else r.continue_())
    page.click('[data-dec-toggle="RE-01"]')
    page.select_option("[data-dec-form='RE-01'] [name=decision]", "APPROVE")
    page.fill("[data-dec-form='RE-01'] [name=author]", "Ada")
    page.click("[data-dec-form='RE-01'] [type=submit]")
    page.wait_for_selector("[data-dec-form='RE-01'] .su-err")
    assert page.locator("svg.dec-art").count() == 0


# ---------- 5. pages ----------

def test_pages_slide_shortly(start):  # noqa: F811
    page = start()
    page.wait_for_timeout(1600)
    page.evaluate("goto('policy')")
    t = page.evaluate("document.querySelector('#page').getAnimations().map(a => a.effect.getComputedTiming().endTime)")
    assert len(t) == 1 and 200 <= t[0] <= 300
    tops = page.evaluate("""() => new Promise(r => { const out = []; const f = () => { out.push(document.querySelector('.title').getBoundingClientRect().top); out.length < 40 ? requestAnimationFrame(f) : r(out); }; f(); })""")
    moves = [b - a for a, b in zip(tops, tops[1:])]
    assert all(m <= .6 for m in moves) or all(m >= -.6 for m in moves)               # one direction, no jump back


# ---------- 6. rules ----------

def test_css_animates_only_transform_and_opacity():
    for value in re.findall(r"[;{]transition:([^;}]*)", CSS):
        for part in value.split(","):
            name = part.replace("!important", "").strip().split()[0]
            assert name in ALLOWED or re.match(r"^[\d.v]", name) or name.startswith("cubic") or name.endswith(")"), value
    for name, body in re.findall(r"@keyframes (\w+)\{((?:[^{}]*\{[^{}]*\})*)", CSS):
        for decl in re.findall(r"\{([^{}]*)\}", body):
            for p in filter(None, (d.split(":")[0].strip() for d in decl.split(";"))):
                assert p in ALLOWED, (name, p)


def test_only_the_run_drawing_loops():
    loops = set(re.findall(r"animation:(\w+)[^;}]*infinite", CSS))
    assert loops == {"runFile"}
    assert "indefinite" not in SOURCES and "clipPath" not in re.sub(r"<clipPath.*?>", "", SOURCES)


@pytest.mark.parametrize("route", (*MAIN, "runs", "checks", "system"))
def test_every_screen_comes_to_rest(start, route):  # noqa: F811
    page = start(width=1280, height=720)
    page.evaluate(f"goto('{route}')")
    for y in range(0, 4000, 500):
        scroll(page, y)
    page.wait_for_timeout(3000 if route != "system" else 15000)
    left = page.evaluate("document.getAnimations().filter(a => a.playState === 'running').map(a => a.animationName || a.transitionProperty)")
    assert set(left) <= {"alertLight"}


def test_figures_never_change_during_the_whole_arrival(start):  # noqa: F811
    page = start(width=1280, height=720)
    page.evaluate("""() => { window.__t = new Set(); window.__n = 0; const read = () => document.querySelector('#page').innerText.match(/[\\d.,]+/g).join('|'); moEnter('first'); const f = () => { window.__t.add(read()); if (++window.__n < 90) requestAnimationFrame(f); }; f(); }""")
    for y in (500, 1300, 2300, 900, 0):
        scroll(page, y)
    until(page, "window.__n >= 90", 20000)
    assert page.evaluate("window.__t.size") == 1


def test_reduced_motion_stops_everything(start, monkeypatch, tmp_path):  # noqa: F811
    real = server_module.run_engine

    def late(*a, **k):
        time.sleep(1)
        return real(*a, **k)
    monkeypatch.setattr(server_module, "run_engine", late)
    # Lot 3: the saved 2.2 review is opened first; opened after the run, it would no longer be the latest review (the
    # 3.0.0 run is), and the page would stay on setup. Same two checks, in the other order, the run started from the
    # same reduced-motion page by "New review" (it started from an empty workspace before).
    page2 = start(reduced_motion="reduce")
    record(page2)
    assert page2.evaluate("document.getAnimations().length") == 0
    page = page2                                           # the same reduced-motion page, its review open
    page.click("[data-su-new]")
    page.wait_for_selector(".su")
    add_files(page, dated=True)
    page.locator(".su-file.ok").nth(4).wait_for()
    assert page.evaluate("document.getAnimations().length") == 0
    listed, before = page.evaluate(lot3_page.IDS), lot3_page.held(page)
    page.click("#su-run")
    page.wait_for_selector(".run-box")
    assert page.evaluate("document.getAnimations().length") == 0
    # Lot 3 (option A): was page.wait_for_selector("#prep", timeout=20000) (RESTORE_IN_LOT_4); the 3.0.0 run is saved
    # and not displayed, and nothing moves on the setup screen that says so.
    lot3_page.run_not_shown(page, tmp_path, listed, before)
    assert page.evaluate("document.getAnimations().length") == 0


# ---------- 7. films ----------

@pytest.mark.parametrize("name", ["overview", "run", "decision"])
def test_films_exist_and_stay_small(name):
    f = ROOT / "docs" / "media" / f"{name}.webm"
    assert f.read_bytes()[:4] == b"\x1aE\xdf\xa3" and 20_000 < f.stat().st_size < 6_000_000


# ---------- seen on the films ----------

def test_a_load_during_the_arrival_does_not_restart_it(start):  # noqa: F811
    page = start()
    r = page.evaluate("""async () => { moEnter('first'); await new Promise(r => setTimeout(r, 500)); const at = () => Math.max(...document.getAnimations().filter(a => a.effect.target?.closest('.prep, .summary, .head')).map(a => a.currentTime === null ? 0 : a.effect.getComputedTiming().localTime - a.effect.getComputedTiming().delay));
        const p = document.querySelector('.head').getAnimations()[0], before = p.effect.getComputedTiming().progress; decRefresh(); const q = document.querySelector('.head').getAnimations()[0], t = q ? q.effect.getComputedTiming() : null; return [before, t ? t.progress : 1]; }""")
    assert r[1] >= r[0] - .05


@pytest.mark.parametrize("width", [390, 768, 1024, 1280, 1440])
def test_run_drawing_is_whole_and_its_text_readable(empty, width):
    page = empty()
    page.set_viewport_size({"width": width, "height": 900})
    page.evaluate("SETUP.running = true; render()")
    out = page.evaluate("""() => { const s = document.querySelector('svg.run-art').getBoundingClientRect(), b = document.querySelector('.run-box').getBoundingClientRect(), p = document.querySelector('.run-box p').getBoundingClientRect();
        return { cut: [...document.querySelectorAll('svg.run-art text')].filter(t => { const r = t.getBoundingClientRect(); return r.right > s.right + 1 || r.left < s.left - 1 || r.top < s.top - 1; }).map(t => t.textContent), text: p.width, box: b.right <= innerWidth, inside: s.right <= b.right + 1 }; }""")
    assert out["cut"] == [] and out["text"] >= 180 and out["box"] and out["inside"]


@pytest.mark.parametrize("width", [1280, 1440])
def test_finding_titles_have_room_and_nothing_is_cut(start, width):  # noqa: F811
    page = start(width=width)
    assert page.evaluate("[...document.querySelectorAll('#page .card.c6 .tbl')].every(t => t.offsetWidth <= t.parentElement.clientWidth && [...t.querySelectorAll('tbody td:first-child')].every(td => td.clientWidth - parseFloat(getComputedStyle(td).paddingLeft) - parseFloat(getComputedStyle(td).paddingRight) >= 110))")


def test_recording_keeps_the_frame_still_and_shows_the_block(start):  # noqa: F811
    page = start(width=1280, height=720)
    item = page.evaluate("DB.reviewQueue[0].id")
    page.evaluate("id => document.querySelector(`[data-dec-toggle='${id}']`).click()", item)
    form = f"[data-dec-form='{item}']"
    page.select_option(f"{form} [name=decision]", "REJECT")  # lot 2: REJECT until lot 4 (no 3.0.0 review on the page); back to APPROVE in lot 4
    page.fill(f"{form} [name=author]", "Chair")
    page.fill(f"{form} [name=comment]", "Synthetic comment")
    page.click(f"{form} [type=submit]")
    page.wait_for_selector("[data-dec-seq='1']")
    page.wait_for_timeout(1500)
    page.locator(form).evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
    assert page.evaluate("[document.documentElement, document.body, document.querySelector('.app')].every(e => e.scrollTop === 0 && e.scrollHeight <= innerHeight + 1)")
    page.evaluate("id => decReveal(id)", item)
    page.wait_for_timeout(1200)
    assert page.evaluate("document.querySelector('svg.dec-art').getBoundingClientRect().bottom <= innerHeight - 60")


def test_the_films_show_no_personal_path():
    """The folder shown in the films is neutral; checked on the script's setting, since a film cannot be searched."""
    assert "cio-demo" in (ROOT / "scripts" / "film.py").read_text(encoding="utf-8")


def test_alert_text_stays_readable_on_its_colour():
    """The alert's text on its colour; no light moves over it any more (docs/CLARITY.md)."""
    css = (ROOT / "frontend" / "src" / "shell.html").read_text(encoding="utf-8")

    def colour(name):
        h = re.search(rf"--{name}:#([0-9a-f]{{6}})", css).group(1)
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]

    def lum(c):
        c = [x / 255 for x in c]
        c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]

    assert "--glow" not in css and ".summary.alarm::after" not in css and ".summary.alarm::before" not in css
    back = colour("accent")
    for name in ("on-accent", "on-accent-2"):
        assert (lum(colour(name)) + .05) / (lum(back) + .05) >= 4.5


# Lot 3, option A: the original assertions that cannot run while the page does not display 3.0.0 reviews. Lot 4 must
# restore each, quoted as it was at f7b9615 (the seven lot 2 REJECT tests are listed in docs/PROJECT_CONTEXT.md).
RESTORE_IN_LOT_4 = {
    "test_run_drawing_shows_files_crossing_the_layers": ['page.wait_for_selector("#prep", timeout=20000)'],
    "test_reduced_motion_stops_everything": ['page.wait_for_selector("#prep", timeout=20000)'],
}
