#!/usr/bin/env python3
"""Screen captures of every main screen, in English and French, at 360 and 1440 px wide (whole page height).

    python scripts/captures.py docs/media/clarity/after
    python scripts/captures.py docs/media/clarity/b_tensions/after --essai essais/B_tensions

Uses the sample files in a temporary workspace (never your own), the local server and a headless Chromium
(CIO_CHROME may point to one). Each image is named <screen>-<lang>-<width>.jpg. With --essai, the real engine runs on
that folder of fictitious files with the settings of essais/LISEZMOI.md, and only the overview, the findings register
and the policy screen are captured.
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

from cio_agent.server import CSV_FILES, make_server, run_engine  # noqa: E402

SCREENS = ["overview", "exceptions", "policy", "briefing", "data", "setup"]
SHOW = {
    "setup": "startOver(); SETUP.files = Object.fromEntries(SETUP_FILES.slice(0, 3).map(x => [x.f, {name: x.f, text: 'x', rows: 3, sha: '0'.repeat(64), missing: [], err: null}])); render()",
}


# The settings of essais/LISEZMOI.md, identical for every essai.
ESSAI_SETTINGS = {"institution": "Fondation Kribi pour l'Éducation (fictive)", "currency": "XAF",
                  "reporting_period_start": "2026-11-16", "reporting_period_end": "2026-11-20",
                  "data_cutoff": "2026-11-20T17:00:00+01:00", "committee_date": "2026-11-24",
                  "liquidity_floor": 1500000000, "max_asset_class_concentration_pct": 45, "language": "en",
                  "source_dates": {n: "2026-11-20" for n in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")}}   # C-1


def main(out: Path, essai: Path | None = None) -> int:
    out.mkdir(parents=True, exist_ok=True)
    screens = ["overview", "exceptions", "policy"] if essai else SCREENS
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        if essai:
            files = {n: (essai / n).read_text(encoding="utf-8") for n in CSV_FILES}
            status, body = run_engine(ESSAI_SETTINGS, files, Path(tmp))
            if not body.get("ok"):
                print(body.get("error"), file=sys.stderr)
                return 1
        else:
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
                for screen in screens:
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
    args = sys.argv[1:]
    essai = Path(args[args.index("--essai") + 1]) if "--essai" in args else None
    rest = [a for i, a in enumerate(args) if a != "--essai" and (i == 0 or args[i - 1] != "--essai")]
    sys.exit(main(Path(rest[0]) if rest else ROOT / "docs" / "media" / "clarity" / "after", essai))
