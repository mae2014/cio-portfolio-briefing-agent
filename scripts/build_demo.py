#!/usr/bin/env python3
"""Build the public demo: dist/demo/index.html, its fonts and their licences, and vercel.json.

    python scripts/build_demo.py [--run-output frontend/frozen/run_output-2.2.0.json] [--out dist/demo] [--readme URL]

A static page that shows CIO Control on one fictitious review, for Vercel or GitHub Pages. It asks nobody for
anything: no server, no file, no Analyst, no font or script from elsewhere; decisions are not recorded. The run
must pass the contract with DATA_QUALITY_CLEARED and come from a synthetic data set (meta.json: dataset_type
synthetic_demo): anything else is refused, so client data cannot end up in a public page.
frontend/index.html, the local tool, is built by scripts/build_frontend.py and is not touched.

Protections. The content policy allows the page's one inline script by its hash, its own fonts and nothing else
(connect-src 'none'). It is written twice: in a meta tag, which GitHub Pages honours (it cannot send headers), and in
vercel.json with frame-ancestors 'none', X-Frame-Options DENY, Referrer-Policy no-referrer and nosniff, the headers of
the local server. A meta tag cannot carry frame-ancestors: on GitHub Pages the page hides itself inside a frame.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_frontend import FONTS, FROZEN, ROOT, assemble, frozen_run, load_validator  # noqa: E402

OUT = ROOT / "dist" / "demo"
README = "https://github.com/mae2014/cio-portfolio-briefing-agent#readme"
META_MARK = '<meta charset="UTF-8">'
# The tab icon, inside the page: without it a browser asks the host for /favicon.ico (a 404). A data: address is
# allowed by img-src and requests nothing. A "C" in white on the interface's accent (--accent, frontend/src/shell.html).
ICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#2313e6"/>'
            '<path d="M22 11.2a7.5 7.5 0 1 0 0 9.6" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round"/></svg>')
ICON = "data:image/svg+xml," + quote(ICON_SVG, safe=" /:=,.\'")


def font_faces() -> str:
    """The same fonts as the local page, served as files next to it (font-src 'self')."""
    return "".join(f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weights};font-display:block;'
                   f'src:url("fonts/{name}.woff2") format("woff2")}}\n' for family, name, weights in FONTS)


def policy(html: str, *, header: bool) -> str:
    """The page's own inline script by hash, its own fonts, no connection. frame-ancestors only in a header."""
    hashes = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(m.group(1).encode("utf-8")).digest()).decode() + "'"
                      for m in re.finditer(r"<script>(.*?)</script>", html, re.S))
    return ("default-src 'none'; "
            f"script-src {hashes}; "
            "style-src 'self' 'unsafe-inline'; "
            "font-src 'self'; "
            "img-src 'self' data: blob:; "
            "connect-src 'none'; "
            "base-uri 'none'; form-action 'none'; object-src 'none'"
            + ("; frame-ancestors 'none'" if header else ""))


def headers(html: str) -> list[dict]:
    """The headers of the local server (cio_agent.server), for every path of the demo."""
    return [{"key": "Content-Security-Policy", "value": policy(html, header=True)},
            {"key": "X-Frame-Options", "value": "DENY"},
            {"key": "Referrer-Policy", "value": "no-referrer"},
            {"key": "X-Content-Type-Options", "value": "nosniff"}]


def build(data: dict, out: Path, readme: str = README) -> Path:
    if not re.fullmatch(r"https://[^\s\"'<>]+", readme):
        raise ValueError(f"The link to the installation guide must be an https address: {readme!r}")
    report = load_validator().validate(data)
    if report["state"] != "DATA_QUALITY_CLEARED":
        raise ValueError(f"Refusing to build the demo: contract state is {report['state']}")
    if data["reporting"].get("datasetType") != "synthetic_demo":
        raise ValueError("Refusing to build the demo: the run does not come from a synthetic data set "
                         f"(datasetType {data['reporting'].get('datasetType')!r}, expected 'synthetic_demo')")
    html = assemble(data, font_faces(), demo={"readme": readme})
    if html.count(META_MARK) != 1:
        raise ValueError("shell.html must hold the charset meta tag exactly once")
    html = html.replace(META_MARK, f'{META_MARK}\n<meta http-equiv="Content-Security-Policy" content="{policy(html, header=False)}">\n'
                                   '<meta name="referrer" content="no-referrer">\n<meta name="robots" content="noindex">\n'
                                   f'<link rel="icon" type="image/svg+xml" href="{ICON}">')
    (out / "fonts").mkdir(parents=True, exist_ok=True)   # only the files below are written; nothing else is removed
    for _, name, _ in FONTS:
        for f in (f"{name}.woff2", f"{name}-OFL.txt"):
            shutil.copyfile(ROOT / "frontend" / "fonts" / f, out / "fonts" / f)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "vercel.json").write_text(json.dumps({"headers": [{"source": "/(.*)", "headers": headers(html)}]}, indent=2) + "\n", encoding="utf-8")
    return out / "index.html"


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-output", type=Path, default=FROZEN)   # until lot 4, the frozen 2.2.0 run only (build_frontend)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--readme", default=README, help="address of the installation guide shown in the demo")
    args = ap.parse_args(argv)
    try:
        data = frozen_run(args.run_output)
    except OSError as exc:
        print(f"Cannot read {args.run_output}: {exc}. Until lot 4 the demo shows the frozen 2.2.0 run, "
              f"frontend/frozen/run_output-2.2.0.json (`make run` now writes 3.0.0, which the page does not show).",
              file=sys.stderr)
        return 2
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    try:
        page = build(data, args.out, args.readme)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Wrote {page.relative_to(ROOT) if page.is_relative_to(ROOT) else page} "
          f"(run {data['reporting']['runId']}, {data['reporting']['institution']}, {len(data['exceptions'])} findings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
