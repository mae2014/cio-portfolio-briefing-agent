#!/usr/bin/env python3
"""Record the short films of docs/media with Playwright, on the synthetic sample only.

    CIO_CHROME=/path/to/chromium python scripts/film.py [overview] [run] [decision]

The workspace is a neutral folder (no personal path appears on screen) and is removed afterwards. No network.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from analyst_helpers import FakeProvider  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from cio_agent.server import CSV_FILES, make_server, run_engine  # noqa: E402

OUT = ROOT / "docs" / "media"
DEMO = Path("/tmp/cio-demo")
SAMPLE = ROOT / "data" / "sample"
SETTINGS = {"institution": "Illustrative Office (synthetic)", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13",
            "data_cutoff": "2026-11-13T17:00:00+03:00", "committee_date": "2026-11-17", "currency": "USD", "liquidity_floor": 5000000,
            "source_dates": {n: "2026-11-13" for n in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")}}   # C-1: an undated file stops the run
POINTER = """addEventListener('DOMContentLoaded', () => { const c = document.createElement('div'); c.style.cssText = 'position:fixed;left:0;top:0;width:20px;height:20px;border-radius:50%;background:rgba(10,10,10,.35);border:2px solid #fff;z-index:9999;pointer-events:none;transform:translate(-100px,-100px)';
  document.documentElement.append(c); addEventListener('pointermove', e => { c.style.transform = `translate(${e.clientX - 10}px,${e.clientY - 10}px)`; }, true); });"""


def smooth(page, y, ms=1400):
    page.evaluate("""([y, ms]) => new Promise(r => { const m = document.querySelector('#main'), a = m.scrollTop, t0 = performance.now(); const f = t => { const k = Math.min(1, (t - t0) / ms), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        m.scrollTop = a + (y - a) * e; k < 1 ? requestAnimationFrame(f) : r(); }; requestAnimationFrame(f); })""", [y, ms])


def place(page, selector, margin):
    return page.evaluate("([s, m]) => document.querySelector(s).getBoundingClientRect().top + document.querySelector('#main').scrollTop - m", [selector, margin])


def film_overview(page):
    page.wait_for_selector("#prep")
    page.wait_for_timeout(1900)
    for x in range(340, 1000, 22):
        page.mouse.move(x, 260 + abs(x - 640) // 6)
        page.wait_for_timeout(16)
    page.mouse.move(640, 30)
    smooth(page, place(page, ".stats", 160))
    page.wait_for_timeout(1300)
    smooth(page, place(page, "[data-asset]", 260))
    page.wait_for_timeout(1700)
    for i in range(4):
        b = page.locator("[data-asset]").nth(i).bounding_box()
        page.mouse.move(b["x"] + 320, b["y"] + b["height"] / 2)
        page.wait_for_timeout(380)
    page.mouse.move(640, 30)
    smooth(page, place(page, "#liq-chart", 150), 1200)
    page.wait_for_timeout(2300)
    b = page.locator("#liq-chart svg").bounding_box()
    for i in range(50):
        page.mouse.move(b["x"] + b["width"] * (.15 + .7 * i / 50), b["y"] + 120)
        page.wait_for_timeout(22)
    page.wait_for_timeout(700)
    page.mouse.move(640, 30)
    smooth(page, 0, 900)
    page.wait_for_timeout(500)
    for route in ("exceptions", "briefing", "overview"):
        page.click(f'[data-nav="{route}"]')
        page.wait_for_timeout(850)


def film_run(page):
    page.wait_for_selector(".su")
    page.wait_for_timeout(1300)
    for k, v in (("institution", SETTINGS["institution"]), ("liquidity_floor", "5000000"), ("data_cutoff", "2026-11-13T17:00"),
                 ("reporting_period_start", "2026-11-09"), ("reporting_period_end", "2026-11-13"), ("committee_date", "2026-11-17")):
        page.fill(f"[name={k}]", v)
    with page.expect_file_chooser() as chooser:
        page.evaluate("setupPick(null)")
    chooser.value.set_files([str(SAMPLE / f) for f in CSV_FILES])
    page.wait_for_timeout(2200)
    for name, day in SETTINGS["source_dates"].items():   # C-1: each file's date is declared, as a user would
        page.fill(f"[data-su-date='{name}']", day)
        page.dispatch_event(f"[data-su-date='{name}']", "change")
    smooth(page, page.evaluate("document.querySelector('#main').scrollHeight"), 1500)
    page.wait_for_timeout(400)
    page.click("#su-run")
    page.wait_for_selector(".run-box")
    page.wait_for_selector("#prep", timeout=20000)
    page.mouse.move(640, 30)
    page.wait_for_timeout(2400)


def film_decision(page):
    page.wait_for_selector("#prep")
    page.wait_for_timeout(1500)
    smooth(page, place(page, '[data-dec-toggle="RE-01"]', 200), 1300)
    page.wait_for_timeout(1000)
    page.click('[data-dec-toggle="RE-01"]')
    form = '[data-dec-form="RE-01"]'
    for i, (decision, comment) in enumerate((("DEFER", "Wait for the audited valuation."), ("APPROVE", ""))):
        page.wait_for_timeout(500)
        page.select_option(f"{form} [name=decision]", decision)
        page.fill(f"{form} [name=author]", "Committee chair (demo)")
        if comment:
            page.locator(f"{form} [name=comment]").press_sequentially(comment, delay=18)
        page.wait_for_timeout(300)
        page.evaluate("document.querySelector('[data-dec-form=\"RE-01\"]').scrollIntoView({block: 'center', behavior: 'instant'})")
        page.click(f"{form} [type=submit]")
        page.wait_for_selector(f"[data-dec-seq='{i + 1}']")
        page.wait_for_timeout(2200)


FILMS = {"overview": film_overview, "run": film_run, "decision": film_decision}


def main(names: list[str]) -> int:
    if DEMO.exists():
        print(f"{DEMO} already exists: remove it first", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p, tempfile.TemporaryDirectory() as rec:
        exe = os.environ.get("CIO_CHROME")
        browser = p.chromium.launch(args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"], **({"executable_path": exe} if exe else {}))
        for name in names:
            DEMO.mkdir()
            try:
                if name != "run":
                    run_engine(SETTINGS, {n: (SAMPLE / n).read_text(encoding="utf-8") for n in CSV_FILES}, DEMO)
                server = make_server(0, DEMO, provider=FakeProvider())
                threading.Thread(target=server.serve_forever, daemon=True).start()
                context = browser.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=rec, record_video_size={"width": 1280, "height": 720})
                context.add_init_script(POINTER)
                page = context.new_page()
                page.goto(f"http://127.0.0.1:{server.server_address[1]}/?notour")
                FILMS[name](page)
                video = page.video
                context.close()
                video.save_as(str(OUT / f"{name}.webm"))
                server.shutdown()
                print(name, (OUT / f"{name}.webm").stat().st_size)
            finally:
                shutil.rmtree(DEMO)
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or list(FILMS)))
