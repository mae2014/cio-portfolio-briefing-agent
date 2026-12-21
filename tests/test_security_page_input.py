"""What a run file or a link may do to the page (CodeQL js/xss-through-dom, js/unvalidated-dynamic-method-call).

A run file is untrusted: it can come by e-mail. Opened from disk (file://) the page has no Content-Security-Policy
header, so markup in any field that reached innerHTML unescaped would run. Every text field is tried, not a list.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "frontend" / "index.html"

SWEEP = r"""async () => {
  const run = JSON.parse(JSON.stringify(BUNDLED)), paths = {}, accepted = [], hits = {};
  const walk = (o, p, g) => { if (typeof o === 'string') (paths[g] ??= []).push(p);
    else if (o && typeof o === 'object') for (const k of Object.keys(o)) walk(o[k], [...p, k], g + '.' + (Array.isArray(o) ? '*' : k)); };
  walk(run, [], ''); window.__ran = [];
  const look = (g, where) => { if (document.querySelector('[data-xss]')) (hits[g] ??= []).push(where);
    document.querySelectorAll('[data-xss]').forEach(e => e.remove()); };
  for (const g of Object.keys(paths)) {
    const d = structuredClone(run);
    for (const p of paths[g]) { let o = d; for (const k of p.slice(0, -1)) o = o[k];
      o[p.at(-1)] += `"><img src=x data-xss onerror="window.__ran.push('${g}')">`; }
    revertBundled(); overlaysClose();
    await loadFile(new File([JSON.stringify(d)], 'run.json'));
    look(g, 'import');
    if (SOURCE.kind !== 'imported') continue;
    accepted.push(g);
    for (const r of Object.keys(ROUTES)) {
      goto(r); look(g, r);
      if (r === 'overview') for (let i = 0; i < LC.points.length; i++) { LC.show(i); look(g, 'cash chart'); }
      if (r === 'exceptions') for (const x of DB.exceptions) { goto(r, x.id); look(g, r); }
    }
    renderDetails(); look(g, 'details'); palOpen(); look(g, 'palette'); overlaysClose();
  }
  await new Promise(r => setTimeout(r, 300));
  return { groups: Object.keys(paths).length, accepted, hits, ran: [...new Set(window.__ran)] };
}"""


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture()
def page(browser):
    ctx = browser.new_context()
    p = ctx.new_page()
    p.set_default_timeout(15000)
    p.problems = []
    p.on("pageerror", lambda e: p.problems.append(str(e)))
    yield p
    ctx.close()


def test_no_field_of_a_run_file_becomes_markup(page):
    page.goto(PAGE.as_uri() + "?sample&notour")
    page.wait_for_selector("#prep")
    seen = page.evaluate(SWEEP)
    assert seen["groups"] > 80 and len(seen["accepted"]) > 60 and ".reporting.currency" in seen["accepted"]
    assert seen["hits"] == {} and seen["ran"] == []


@pytest.mark.parametrize("name", ["constructor", "toString", "valueOf", "hasOwnProperty", "__proto__", "nowhere"])
def test_a_link_to_a_name_that_is_not_a_page_opens_the_overview(page, name):
    page.goto(PAGE.as_uri() + f"?sample&notour#{name}")
    page.wait_for_selector("#prep")
    assert page.evaluate("currentRoute") == "overview"
    page.evaluate("n => { location.hash = '#' + n; }", name + "x")
    page.evaluate("n => { location.hash = '#' + n; }", name)
    page.wait_for_timeout(100)
    assert page.evaluate("currentRoute") == "overview" and page.is_visible("#prep") and page.problems == []


def test_a_script_the_policy_does_not_recognise_is_blocked():
    """CodeQL py/bad-tag-filter: the expression picks the page's own script to allow it. It filters nothing: a script
    written another way gets no hash, so the browser refuses it."""
    from cio_agent.server import content_security_policy
    own = content_security_policy(b"<script>a()</script>")
    assert own.count("'sha256-") == 1
    for other in (b"<script >b()</script >", b"<SCRIPT>b()</SCRIPT>", b"<script src=x></script>"):
        policy = content_security_policy(b"<script>a()</script>" + other)
        assert policy == own and "unsafe-inline" not in policy.split("script-src", 1)[1].split(";", 1)[0]


def test_the_shipped_page_is_the_build_of_its_sources():
    """frontend/index.html is generated: a fix in frontend/src that is not in the page protects nobody."""
    spec = importlib.util.spec_from_file_location("build_frontend", ROOT / "scripts" / "build_frontend.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    html = PAGE.read_text(encoding="utf-8")
    line = next(x for x in html.split("\n") if x.startswith("const BUNDLED = "))
    data = json.loads(line.removeprefix("const BUNDLED = ").removesuffix(";").replace("<\\/", "</"))
    assert build.assemble(data, build.font_faces()) == html
