"""The public demo (scripts/build_demo.py): one fictitious review, no request to anybody, the protections of the local server.

The demo is built from a fresh engine run of data/sample into a temporary folder, then served on 127.0.0.1 twice:
as Vercel would serve it (the headers of vercel.json) and as GitHub Pages would (no header: the meta tag alone).
"""

from __future__ import annotations

import base64
import copy
import functools
import hashlib
import http.client
import http.server
import json
import re
import sys
import threading
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

import pytest

from cio_agent.cli import main as engine
from cio_agent.server import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_demo  # noqa: E402
import build_frontend  # noqa: E402

OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"
ROUTES = ("overview", "exceptions", "policy", "briefing", "data")
BAND = {"en": "Demo · fictitious data", "fr": "Démo · données fictives"}
INSTALL = {"en": "For your data, install CIO Control locally.", "fr": "Pour vos données, installez CIO Control en local."}
SERVER_HEADERS = ("Content-Security-Policy", "X-Frame-Options", "Referrer-Policy", "X-Content-Type-Options")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("run")
    assert engine(["--config", str(ROOT / "config/example.yaml"), "--data-dir", str(ROOT / "data/sample"),
                   "--output", str(out / "briefing.md"), "--run-output", str(out / "run_output.json")]) == 0
    return json.loads((out / "run_output.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def demo(run, tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    build_demo.build(run, out)
    return out


def serve(folder: Path, with_headers: bool):
    """A static host on 127.0.0.1: Vercel (headers of vercel.json) or GitHub Pages (none)."""
    sent = json.loads((folder / "vercel.json").read_text(encoding="utf-8"))["headers"][0]["headers"] if with_headers else []

    class Static(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            for h in sent:
                self.send_header(h["key"], h["value"])
            super().end_headers()

        def log_message(self, *args):
            return

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Static, directory=str(folder)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


@pytest.fixture(scope="module", params=["vercel", "pages"])
def host(request, demo):
    srv, url = serve(demo, request.param == "vercel")
    yield request.param, url
    srv.shutdown()
    srv.server_close()


@pytest.fixture(scope="module")
def browser():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=[OFFLINE])
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


def meta_policy(html: str) -> str:
    return re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)


# ---------- the build ----------

def test_the_build_writes_the_page_its_fonts_their_licences_and_vercel_json(demo):
    assert sorted(p.relative_to(demo).as_posix() for p in demo.rglob("*") if p.is_file()) == sorted(
        ["index.html", "vercel.json"] + [f"fonts/{n}{x}" for _, n, _ in build_frontend.FONTS for x in (".woff2", "-OFL.txt")])
    for f in (demo / "fonts").iterdir():
        assert f.read_bytes() == (ROOT / "frontend" / "fonts" / f.name).read_bytes()


def test_the_demo_shows_the_fictitious_review(run, demo):
    html = (demo / "index.html").read_text(encoding="utf-8")
    assert run["reporting"]["datasetType"] == "synthetic_demo" and "(synthetic)" in run["reporting"]["institution"]
    assert json.dumps(run["reporting"]["institution"]) in html and "const DEMO = {" in html


def test_the_local_build_carries_no_demo(run, tmp_path):
    html = build_frontend.assemble(run, build_frontend.font_faces())
    assert "const DEMO = null;" in html
    for mark in ("demo-bar", "demoBar", "is-demo", "data-demo-guide", "Content-Security-Policy"):
        assert mark not in html, mark
    assert "const DEMO = null;" in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("change, message", [
    (lambda d: d["reporting"].update(datasetType="client"), "synthetic data set"),
    (lambda d: d["reporting"].pop("datasetType"), "synthetic data set"),
    (lambda d: d["exceptions"].clear(), "contract state"),
])
def test_a_run_that_is_not_a_cleared_synthetic_one_is_refused(run, tmp_path, change, message):
    data = copy.deepcopy(run)
    change(data)
    with pytest.raises(ValueError, match=message):
        build_demo.build(data, tmp_path / "out")
    assert not (tmp_path / "out" / "index.html").exists()


@pytest.mark.parametrize("readme", ["http://example.org", "javascript:alert(1)", 'https://x.org/" onclick="x', ""])
def test_the_link_to_the_guide_must_be_a_plain_https_address(run, tmp_path, readme):
    with pytest.raises(ValueError, match="https"):
        build_demo.build(run, tmp_path / "out", readme)


def test_the_command_line_refuses_a_missing_run(tmp_path, capsys):
    assert build_demo.main(["--run-output", str(tmp_path / "none.json"), "--out", str(tmp_path / "out")]) == 2
    # Lot 3: the hint was "Run `make run` first"; `make run` now writes 3.0.0, which the page refuses until lot 4,
    # so the hint names the frozen 2.2.0 run instead.
    assert "frontend/frozen/run_output-2.2.0.json" in capsys.readouterr().err


# ---------- protections ----------

def test_the_page_names_no_address_elsewhere(demo):
    html = (demo / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<(?:link|script|img|iframe|source)\b[^>]+(?:href|src)=[\"']?(?:https?:)?//", html)
    assert not re.search(r"url\(\s*[\"']?(?:https?:)?//", html) and "@import" not in html
    assert "fonts.googleapis" not in html and "data:font" not in html
    assert not re.search(r"(?i)googletagmanager|google-analytics|gtag\(|plausible|segment\.|hotjar|sentry|clarity\.ms", html)


def test_the_meta_policy_allows_the_script_by_its_hash_and_no_connection(demo):
    html = (demo / "index.html").read_text(encoding="utf-8")
    policy = meta_policy(html)
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert len(scripts) == 1
    digest = base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest()).decode()
    assert f"script-src 'sha256-{digest}';" in policy
    for directive in ("default-src 'none'", "connect-src 'none'", "font-src 'self'", "base-uri 'none'", "form-action 'none'", "object-src 'none'"):
        assert directive in policy
    assert "frame-ancestors" not in policy and "http" not in policy and "unsafe-eval" not in policy
    assert '<meta name="referrer" content="no-referrer">' in html


def test_the_tab_icon_is_inside_the_page_and_allowed_by_the_policy(demo):
    """Regression: the page declared no icon, so browsers asked the host for /favicon.ico (a 404)."""
    html = (demo / "index.html").read_text(encoding="utf-8")
    icons = re.findall(r'<link rel="icon" type="image/svg\+xml" href="([^"]+)">', html)
    assert icons == [build_demo.ICON] and icons[0].startswith("data:image/svg+xml,")
    assert html.count('rel="icon"') == 1 and "favicon" not in html
    svg = unquote(icons[0].removeprefix("data:image/svg+xml,"))
    assert ElementTree.fromstring(svg).tag == "{http://www.w3.org/2000/svg}svg" and "href" not in svg   # nothing it could load
    assert "img-src 'self' data: blob:" in meta_policy(html)
    assert html.index('rel="icon"') > html.index("Content-Security-Policy")   # the policy is read before the icon


def test_vercel_sends_the_headers_of_the_local_server(demo, tmp_path):
    html = (demo / "index.html").read_text(encoding="utf-8")
    config = json.loads((demo / "vercel.json").read_text(encoding="utf-8"))
    assert [r["source"] for r in config["headers"]] == ["/(.*)"]
    sent = {h["key"]: h["value"] for h in config["headers"][0]["headers"]}
    assert sent == {"Content-Security-Policy": meta_policy(html) + "; frame-ancestors 'none'", "X-Frame-Options": "DENY",
                    "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"}
    srv = make_server(0, tmp_path)                      # the same values as the local server
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", "/", headers={"Host": f"127.0.0.1:{port}"})
    local = c.getresponse()
    assert all(local.getheader(k) for k in SERVER_HEADERS)
    assert {k: local.getheader(k) for k in SERVER_HEADERS[1:]} == {k: sent[k] for k in SERVER_HEADERS[1:]}
    assert "frame-ancestors 'none'" in local.getheader("Content-Security-Policy")
    c.close()
    srv.shutdown()
    srv.server_close()


# ---------- in a browser ----------

def opened(browser, url, lang, width):
    context = browser.new_context(viewport={"width": width, "height": 900 if width > 400 else 780})
    page = context.new_page()
    page.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective));")
    seen = {"requests": [], "errors": [], "files": 0}
    page.on("request", lambda r: seen["requests"].append(r.url))
    page.on("pageerror", lambda e: seen["errors"].append(str(e)))
    page.on("filechooser", lambda _: seen.__setitem__("files", seen["files"] + 1))
    page.goto(f"{url}/?notour")
    page.wait_for_selector(".ws #ws-run:not(:empty)", state="attached")
    page.evaluate("l => setLang(l)", lang)
    return context, page, seen


def no_request_elsewhere(seen, url):
    """Only the page and its three fonts, from the host that serves them: no /api, no other port, no other domain."""
    paths = {u[len(url):] if u.startswith(url + "/") else u for u in seen["requests"]}
    assert paths <= {"/?notour", "/fonts/Urbanist.woff2", "/fonts/Geist.woff2", "/fonts/GeistMono.woff2"}, paths


@pytest.mark.parametrize("width", [360, 1440])
@pytest.mark.parametrize("lang", ["en", "fr"])
def test_every_screen_has_the_band_and_asks_nobody(browser, host, lang, width):
    name, url = host
    context, page, seen = opened(browser, url, lang, width)
    assert page.evaluate("MODE") == "app" and page.evaluate("DB.reporting.datasetType") == "synthetic_demo"
    for route in (*ROUTES, "checks", "runs", "system"):
        page.evaluate("r => goto(r)", route)
        page.wait_for_timeout(120)
        band = page.locator("#demo-bar")
        box = band.bounding_box()
        assert band.is_visible() and box["y"] == 0 and box["width"] >= width - (0 if width < 860 else 264), (route, box)
        assert band.inner_text().startswith(BAND[lang]) and page.locator("#demo-bar a").get_attribute("href") == build_demo.README
        assert page.evaluate("document.querySelector('.ctx').getBoundingClientRect().top") >= box["height"] - 1, route
        assert page.evaluate("document.documentElement.scrollWidth") <= width, route
    for exc in page.evaluate("DB.exceptions.map(e => e.id)"):
        page.evaluate("id => goto('exceptions', id)", exc)
    page.evaluate("palOpen()")
    page.evaluate("overlaysClose(); helpToggle()")
    page.wait_for_timeout(400)
    no_request_elsewhere(seen, url)
    assert seen["errors"] == [] and page.evaluate("window.__csp") == []
    context.close()


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_files_new_review_analyst_and_decisions_are_off_and_say_so(browser, host, lang):
    name, url = host
    context, page, seen = opened(browser, url, lang, 1440)
    page.evaluate("goto('data')")
    note = page.locator("#run-source [data-demo-off]")
    assert INSTALL[lang] in note.inner_text() and page.locator("#run-source [data-load]").is_disabled() and page.locator("#drop").count() == 0
    page.evaluate("id => goto('exceptions', id)", page.evaluate("DB.reviewQueue[0].linked"))
    panel = page.locator("[data-dec-panel]").first
    assert panel.locator("[data-demo-off='ui.demo_decisions_off']").count() == 1 and panel.locator("form, textarea, select").count() == 0
    page.evaluate("goto('overview')")
    assert page.locator("[data-dec-toggle]").count() == 0
    assert page.locator("#analyst [data-demo-off='ui.demo_analyst_off']").count() == 1 and page.locator("#analyst button").count() == 0
    page.click("[data-su-new]")
    assert page.evaluate("MODE") == "app" and INSTALL[lang] in page.inner_text("#toast")
    page.evaluate("palOpen()")
    page.fill("#pal-input", "")
    page.evaluate("PAL.items.find(i => i.t === tr('ui.open_a_saved_review')).act()")
    page.evaluate("loadFile(new File(['{}'], 'review.json'))")
    page.wait_for_timeout(300)
    assert seen["files"] == 0 and page.evaluate("SOURCE.kind") == "bundled"
    no_request_elsewhere(seen, url)
    assert seen["errors"] == [] and page.evaluate("window.__csp") == []
    context.close()


def test_the_tab_icon_draws_under_the_policy_without_a_request(browser, host):
    name, url = host
    context, page, seen = opened(browser, url, "en", 1440)
    href = page.evaluate("document.querySelector('link[rel=icon]').href")
    assert href == build_demo.ICON
    drawn = page.evaluate("""h => new Promise(ok => { const i = new Image(); i.onload = () => ok([i.naturalWidth, i.naturalHeight]);
        i.onerror = () => ok(null); i.src = h; })""", href)
    assert drawn == [32, 32], name
    no_request_elsewhere(seen, url)                              # no /favicon.ico, nothing else
    assert seen["errors"] == [] and page.evaluate("window.__csp") == []
    context.close()


def test_the_policy_blocks_any_call_even_without_headers(browser, demo):
    srv, url = serve(demo, with_headers=False)                 # GitHub Pages: the meta tag alone
    try:
        page = browser.new_page()
        page.goto(f"{url}/?notour")
        page.wait_for_selector(".ws #ws-run:not(:empty)", state="attached")
        assert page.evaluate("fetch('/api/health').then(() => 'sent', () => 'blocked')") == "blocked"
        assert page.evaluate("fetch('http://127.0.0.1:8765/api/health').then(() => 'sent', () => 'blocked')") == "blocked"
        page.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_inside_a_frame_the_page_shows_nothing(browser, demo, tmp_path):
    srv, url = serve(demo, with_headers=False)                 # GitHub Pages: no frame-ancestors, the page hides itself
    (tmp_path / "index.html").write_text(f'<iframe src="{url}/?notour" width="800" height="600"></iframe>', encoding="utf-8")
    other, other_url = serve(tmp_path, with_headers=False)
    try:
        page = browser.new_page()
        page.goto(f"{other_url}/")
        frame = page.frames[1]
        frame.wait_for_selector(".ws #ws-run", state="attached")
        assert frame.evaluate("getComputedStyle(document.body).display") == "none"
        page.close()
    finally:
        for s in (srv, other):
            s.shutdown()
            s.server_close()
