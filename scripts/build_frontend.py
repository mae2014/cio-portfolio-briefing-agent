#!/usr/bin/env python3
"""Build frontend/index.html: HTML shell + a real engine run output + contract rules + application code, in one file.

    python scripts/build_frontend.py [--run-output output/run_output.json]

The embedded run must pass the contract with DATA_QUALITY_CLEARED; anything else is refused, so the
page can never ship with a rejected or blocked run as its default view. The result is a single
self-contained HTML file that works from disk (file://), GitHub Pages or any static host.
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "frontend" / "src"
TARGET = ROOT / "frontend" / "index.html"
FONTS = (("Urbanist", "Urbanist", "300 600"), ("Geist", "Geist", "400 600"), ("Geist Mono", "GeistMono", "400 500"))
FONT_MARK = "/* fonts: embedded by scripts/build_frontend.py */"


def font_faces() -> str:
    """Fonts as data URIs (licences and origin: frontend/fonts): the page asks nobody for them."""
    return "".join(
        f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weights};font-display:block;'
        f'src:url(data:font/woff2;base64,{base64.b64encode((ROOT / "frontend" / "fonts" / f"{name}.woff2").read_bytes()).decode()}) format("woff2")}}\n'
        for family, name, weights in FONTS)


PARTS = ("session.js", "i18n.js", "contract_rules.js", "systemmap.js", "guide.js", "setup.js", "decisions.js", "analyst.js", "art.js",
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
    spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-output", type=Path, default=ROOT / "output" / "run_output.json")
    ap.add_argument("--target", type=Path, default=TARGET)
    args = ap.parse_args(argv)
    try:
        data = json.loads(args.run_output.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"Cannot read {args.run_output}: {exc}. Run `make run` first.", file=sys.stderr)
        return 2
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
