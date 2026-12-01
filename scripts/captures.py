#!/usr/bin/env python3
"""Screen captures of every main screen, in English and French, at 360 and 1440 px wide (whole page height).

    python scripts/captures.py docs/media/clarity/after

Uses the sample files in a temporary workspace (never your own), the local server and a headless Chromium
(CIO_CHROME may point to one). Each image is named <screen>-<lang>-<width>.jpg.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from analyst_helpers import FakeProvider, good_summary, save  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from cio_agent.server import make_server  # noqa: E402

SCREENS = ["overview", "exceptions", "policy", "briefing", "data", "setup"]
SHOW = {
    "setup": "startOver(); SETUP.files = Object.fromEntries(SETUP_FILES.slice(0, 3).map(x => [x.f, {name: x.f, text: 'x', rows: 3, sha: '0'.repeat(64), missing: [], err: null}])); render()",
}


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        save(Path(tmp))
        srv = make_server(0, Path(tmp), provider=FakeProvider(good_summary()))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        exe = os.environ.get("CIO_CHROME")
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        for lang in ("en", "fr"):
            for width in (360, 1440):
                ctx = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
                page = ctx.new_page()
                page.goto(f"http://127.0.0.1:{srv.server_address[1]}/?notour")
                page.wait_for_selector("#prep, .su", timeout=20000)
                page.evaluate("l => setLang(l)", lang)
                for screen in SCREENS:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.evaluate(SHOW[screen]) if screen in SHOW else page.evaluate("r => goto(r)", screen)
                    page.wait_for_timeout(400)
                    h = page.evaluate("Math.max(900, document.querySelector('#main').scrollHeight + (document.querySelector('#main').getBoundingClientRect().top || 0))")
                    page.set_viewport_size({"width": width, "height": int(min(h, 12000))})
                    page.wait_for_timeout(250)
                    page.screenshot(path=str(out / f"{screen}-{lang}-{width}.jpg"), type="jpeg", quality=78)
                ctx.close()
        browser.close()
        srv.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "media" / "clarity" / "after"))
