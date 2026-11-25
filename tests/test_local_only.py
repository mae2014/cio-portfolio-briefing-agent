"""Opening CIO Control contacts nobody: fonts are embedded, licensed and allowed by a closed content policy."""

from __future__ import annotations

import hashlib
import http.client
import re
import threading

import pytest
from analyst_helpers import ROOT
from test_plain_ui import MAIN, browser, start  # noqa: F401  (fixtures)

from cio_agent.server import content_security_policy, make_server

PAGE = ROOT / "frontend" / "index.html"
FONTS = ROOT / "frontend" / "fonts"
NAMES = ("Urbanist", "Geist", "GeistMono")


def test_no_request_leaves_the_computer(start):  # noqa: F811
    page = start()
    hosts = []
    page.on("request", lambda r: hosts.append(r.url))
    page.reload()
    page.wait_for_selector("#prep")
    for route in (*MAIN, "runs", "checks", "system"):
        page.evaluate(f"goto('{route}')")
    page.wait_for_timeout(800)
    assert hosts and [u for u in hosts if not u.startswith(("http://127.0.0.1:", "data:", "blob:"))] == []


@pytest.mark.parametrize("family, weights", [("Urbanist", (300, 400, 500, 600)), ("Geist", (400, 500, 600)), ("Geist Mono", (400, 500))])
def test_the_embedded_fonts_are_the_ones_used_offline(start, family, weights):  # noqa: F811
    page = start()                       # this browser resolves no host but 127.0.0.1
    for w in weights:
        assert page.evaluate("f => document.fonts.load(f, 'Éàçœ 0123 ↗ − ≥ €').then(l => l.length > 0 && l.every(x => x.status === 'loaded'))", f"{w} 20px '{family}'")


def test_accents_and_signs_come_from_the_embedded_fonts(start):  # noqa: F811
    page = start()
    widths = page.evaluate("""() => document.fonts.ready.then(() => ['Urbanist', 'Geist'].map(f => [...'ÀÉÈÊÇŒœéñöß–—…’«»€−≥≤↗↑→'].filter(c => { const m = (font) => { const x = document.createElement('canvas').getContext('2d'); x.font = font; return x.measureText(c).width; };
        return m(`40px '${f}', monospace`) === m('40px monospace') && m(`40px '${f}', serif`) === m('40px serif'); })))""")
    assert widths == [[], []]


def test_the_page_names_no_external_address_to_load():
    html = PAGE.read_text(encoding="utf-8")
    assert "fonts.googleapis" not in html and "fonts.gstatic" not in html
    assert not re.search(r"<(?:link|script|img|iframe|source)\b[^>]+(?:href|src)=[\"']?(?:https?:)?//", html) and not re.search(r"url\(\s*[\"']?(?:https?:)?//", html) and "@import" not in html


def test_content_policy_allows_no_external_host():
    policy = content_security_policy(PAGE.read_bytes())
    assert "http" not in policy.replace("'self'", "") and "font-src data:" in policy and "style-src 'self' 'unsafe-inline'" in policy


def test_policy_is_the_one_sent(tmp_path):
    srv = make_server(0, tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", "/", headers={"Host": f"127.0.0.1:{port}"})
    assert "google" not in c.getresponse().getheader("Content-Security-Policy")
    c.close()
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("name", NAMES)
def test_each_font_has_its_licence_and_a_recorded_fingerprint(name):
    licence = (FONTS / f"{name}-OFL.txt").read_text(encoding="utf-8")
    assert licence.startswith("Copyright") and "SIL OPEN FONT LICENSE Version 1.1" in licence
    raw = (FONTS / f"{name}.woff2").read_bytes()
    assert raw[:4] == b"wOF2" and hashlib.sha256(raw).hexdigest() in (FONTS / "README.md").read_text(encoding="utf-8")


def test_the_page_carries_the_copyright_of_its_fonts():
    html = PAGE.read_text(encoding="utf-8")
    assert "The Urbanist Project Authors" in html and "The Geist Project Authors" in html and "SIL Open Font License" in html


def test_the_page_stays_light():
    assert PAGE.stat().st_size < 600_000
