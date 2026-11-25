#!/usr/bin/env python3
"""Build frontend/index.html: HTML shell + a real engine run output + contract rules + application code, in one file.

    python scripts/build_frontend.py [--run-output output/run_output.json]

The embedded run must pass the contract with DATA_QUALITY_CLEARED; anything else is refused, so the
page can never ship with a rejected or blocked run as its default view. The result is a single
self-contained HTML file that works from disk (file://), GitHub Pages or any static host.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "frontend" / "src"
TARGET = ROOT / "frontend" / "index.html"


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
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = "".join([
        (SRC / "shell.html").read_text(encoding="utf-8").rstrip(),
        "\n/* Bundled run output: a real engine run, embedded by scripts/build_frontend.py. Do not edit by hand. */\n",
        f"const BUNDLED = {payload};\n",
        (SRC / "contract_rules.js").read_text(encoding="utf-8"),
        (SRC / "systemmap.js").read_text(encoding="utf-8"),
        (SRC / "guide.js").read_text(encoding="utf-8"),
        (SRC / "setup.js").read_text(encoding="utf-8"),
        (SRC / "decisions.js").read_text(encoding="utf-8"),
        (SRC / "analyst.js").read_text(encoding="utf-8"),
        (SRC / "liqchart.js").read_text(encoding="utf-8"),
        (SRC / "details.js").read_text(encoding="utf-8"),
        (SRC / "motion.js").read_text(encoding="utf-8"),
        (SRC / "app.js").read_text(encoding="utf-8"),
        "</script>\n</body>\n</html>\n",
    ])
    args.target.write_text(html, encoding="utf-8")
    print(f"Wrote {args.target.relative_to(ROOT) if args.target.is_relative_to(ROOT) else args.target} "
          f"(run {data['reporting']['runId']}, {len(data['exceptions'])} findings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
