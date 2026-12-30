#!/usr/bin/env python3
"""Build frontend/index.html: HTML shell + a real engine run output + contract rules + application code, in one file.

    python scripts/build_frontend.py [--run-output output/run_output.json]

The embedded run must pass the contract with DATA_QUALITY_CLEARED; anything else is refused, so the
page can never ship with a rejected or blocked run as its default view. The result is a single
self-contained HTML file that works from disk (file://), GitHub Pages or any static host.

Until lot 4 (contract 3.0, specification section 12) the page's screens display 2.x reviews only, while the engine writes
3.0.0. The bundled run is therefore frozen: the 2.2.0 run bundled on 29 December 2026, byte for byte
(frontend/frozen/run_output-2.2.0.json, SHA-256 pinned below). Any other run is refused, a fresh engine run included.
To undo in lot 4: this pin, the default path, the Makefile target and the demo builder's use of it.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "frontend" / "src"
TARGET = ROOT / "frontend" / "index.html"
FONTS = (("Urbanist", "Urbanist", "300 600"), ("Geist", "Geist", "400 600"), ("Geist Mono", "GeistMono", "400 500"))
FONT_MARK = "/* fonts: embedded by scripts/build_frontend.py */"
FROZEN = ROOT / "frontend" / "frozen" / "run_output-2.2.0.json"
FROZEN_SHA256 = "85fe066b840b7df15e6c4c40c4a685d640081df263230d6c89159ee503fa92fa"


def frozen_run(path: Path) -> dict:
    """The frozen 2.2.0 run, read from ``path`` only if its bytes are exactly the pinned ones (lot 3, until lot 4)."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FROZEN_SHA256:
        raise ValueError(f"Refusing to bundle {path}: until lot 4 the page bundles only the frozen 2.2.0 run "
                         f"({FROZEN.relative_to(ROOT)}, SHA-256 {FROZEN_SHA256[:12]}...)")
    return json.loads(raw.decode("utf-8"))


def font_faces() -> str:
    """Fonts as data URIs (licences and origin: frontend/fonts): the page asks nobody for them."""
    return "".join(
        f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weights};font-display:block;'
        f'src:url(data:font/woff2;base64,{base64.b64encode((ROOT / "frontend" / "fonts" / f"{name}.woff2").read_bytes()).decode()}) format("woff2")}}\n'
        for family, name, weights in FONTS)


PARTS = ("i18n.js", "contract_rules.js", "contract_v3.js", "systemmap.js", "guide.js", "setup.js", "decisions.js", "analyst.js", "art.js",
         "liqchart.js", "details.js", "motion.js", "panel.js", "integrity.js", "app.js")


def assemble(data: dict, fonts: str, demo: dict | None = None) -> str:
    """The page around a run output. ``demo`` (scripts/build_demo.py) adds the demo band and turns off every call;
    without it DEMO is null and the page is the local tool."""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    catalog = json.dumps({lang: json.loads((ROOT / "src" / "cio_agent" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
                          for lang in ("en", "fr")}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    shell = (SRC / "shell.html").read_text(encoding="utf-8").rstrip()
    if shell.count(FONT_MARK) != 1:
        raise ValueError("shell.html must hold the font mark exactly once")
    shell = shell.replace(FONT_MARK, fonts)
    parts = list(PARTS)
    if demo:
        if shell.count("</style>") != 1:
            raise ValueError("shell.html must hold exactly one style block")
        shell = shell.replace("</style>", (SRC / "demo.css").read_text(encoding="utf-8") + "</style>")
        parts.insert(parts.index("app.js"), "demo.js")
    demo_js = json.dumps(demo, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") if demo else "null"
    return "".join([
        shell,
        "\n/* Bundled run output: a real engine run, embedded by scripts/build_frontend.py. Do not edit by hand. */\n",
        f"const BUNDLED = {payload};\n",
        f"const CATALOG = {catalog};\n",
        f"const DEMO = {demo_js};\n",
        *((SRC / name).read_text(encoding="utf-8") for name in parts),
        "</script>\n</body>\n</html>\n",
    ])


def load_validator():
    """The validator of every contract version (2.x files by their own rules): cio_agent.contract_v3."""
    sys.path.insert(0, str(ROOT / "src"))
    from cio_agent import contract_v3
    return contract_v3


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-output", type=Path, default=FROZEN)
    ap.add_argument("--target", type=Path, default=TARGET)
    args = ap.parse_args(argv)
    try:
        data = frozen_run(args.run_output)
    except OSError as exc:
        print(f"Cannot read {args.run_output}: {exc}.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    report = load_validator().validate(data)
    if report["state"] != "DATA_QUALITY_CLEARED":
        print(f"Refusing to bundle {args.run_output}: contract state is {report['state']}", file=sys.stderr)
        return 1
    try:
        html = assemble(data, font_faces())
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    args.target.write_text(html, encoding="utf-8")
    print(f"Wrote {args.target.relative_to(ROOT) if args.target.is_relative_to(ROOT) else args.target} "
          f"(run {data['reporting']['runId']}, {len(data['exceptions'])} findings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
