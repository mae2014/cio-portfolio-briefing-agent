"""Reference patterns adapted to CIO Control (G01-P03 visual references): status tabs in the register, counters by
status on the runs page, a status row by domain on the Overview, where a finding comes from, a data-checks summary and
a decision log. Each appears only when it adds something (docs/CLARITY.md, "Said once"). Every figure is the engine's
own, or a count of the review's own rows; nothing financial is computed in the browser.
"""

from __future__ import annotations

import pytest
from analyst_helpers import BASE
from test_plain_ui import browser, start  # noqa: F401  (fixtures)

LANGS = ["en", "fr"]
OPEN = {"en": "Open", "fr": "Ouvert"}
CLOSED = {"en": "Closed", "fr": "Clos"}


def opened(start, lang, width=1440):  # noqa: F811
    page = start(width=width, height=900, reduced_motion="reduce")
    page.evaluate("l => setLang(l)", lang)
    page.wait_for_timeout(150)
    return page


def tabs(page):
    return page.evaluate("() => [...document.querySelectorAll('.st-tabs [data-fst]')].map(b => [b.dataset.fst, b.querySelector('.n').textContent, b.getAttribute('aria-pressed')])")


@pytest.mark.parametrize("lang", LANGS)
def test_one_status_shows_no_tabs(start, lang):  # noqa: F811
    page = opened(start, lang)
    page.evaluate("goto('exceptions')")
    assert len({e["status"] for e in BASE["exceptions"]}) == 1
    assert page.locator(".st-tabs").count() == 0
    assert page.locator("#f-st").count() == 0          # the status filter is the tabs, said once


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [360, 1440])
def test_status_tabs_count_and_filter_the_register(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    n = len(BASE["exceptions"])
    page.evaluate("DB.exceptions.slice(0, 2).forEach(e => { e.status = 'CLOSED'; }); goto('exceptions')")
    assert tabs(page) == [["ALL", str(n), "true"], ["OPEN", str(n - 2), "false"], ["CLOSED", "2", "false"]]
    assert OPEN[lang] in page.inner_text(".st-tabs")
    assert CLOSED[lang] in page.inner_text(".st-tabs")
    page.click(".st-tabs [data-fst=CLOSED]")
    assert page.locator("#reg-list .ri").count() == 2
    assert tabs(page)[2][2] == "true"
    page.click(".st-tabs [data-fst=OPEN]")
    assert page.locator("#reg-list .ri").count() == n - 2
    # An open finding is an alert: every row keeps its badge, even when the tab already says "Open".
    badges = page.evaluate("t => [...document.querySelectorAll('#reg-list .ri .tag')].filter(b => b.textContent.trim() === t).length", OPEN[lang])
    assert badges == n - 2
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


@pytest.mark.parametrize("lang", LANGS)
def test_run_counters_appear_only_when_statuses_differ(start, lang):  # noqa: F811
    page = opened(start, lang)
    page.evaluate("goto('runs')")
    assert len({r["status"] for r in BASE["runs"]}) == 1
    assert page.locator(".run-counts").count() == 0
    # A second audit record, blocked by data checks: the two statuses are now counted, one each.
    page.evaluate("DB.runs.push({...DB.runs[0], id: 'other-run', status: 'BLOCKED_DATA_QUALITY'}); render()")
    counts = page.evaluate("() => [...document.querySelectorAll('.run-counts > span')].map(s => s.querySelector('.n').textContent)")
    assert sorted(int(c) for c in counts) == [len(BASE["runs"]), 1]


# ---------- by domain on the Overview (a close dashboard's status row) ----------
DOM_STATE = {
    "en": {"clear": "Nothing to report", "review": "To review"},
    "fr": {"clear": "Rien à signaler", "review": "À examiner"},
}


def db(page):
    return page.evaluate("() => JSON.parse(JSON.stringify(DB))")


def dom_text(page, key):
    return " ".join(page.inner_text(f".doms [data-dom={key}]").split())


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [360, 1440])
def test_overview_shows_the_domains_without_a_card_with_the_engine_counts(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    d = db(page)
    keys = page.evaluate("() => [...document.querySelectorAll('.doms [data-dom]')].map(b => b.dataset.dom)")
    # Allocation and liquidity have their own card on the Overview: said once, they get no tile.
    assert keys == ["stress", "compliance", "managers"]
    hit = sum(any(x["status"] == "CONSTRAINT" for x in s["path"]) for s in d["liquidityStress"])
    scen = "{} of {} scenarios" if lang == "en" else "{} scénarios sur {}"
    assert scen.format(hit, len(d["liquidityStress"])) in dom_text(page, "stress")
    comp = sum(e["category"] == "Compliance" for e in d["exceptions"])
    assert (f"Findings: {comp}" if lang == "en" else f"Constats : {comp}") in dom_text(page, "compliance")
    assert DOM_STATE[lang]["review"] in dom_text(page, "compliance")
    assert page.locator("#managers-line").count() == 0  # the managers tile replaces the managers line
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


@pytest.mark.parametrize("lang", LANGS)
def test_a_domain_opens_its_own_findings(start, lang):  # noqa: F811
    page = opened(start, lang)
    d = db(page)
    page.click(".doms [data-dom=compliance]")
    page.wait_for_timeout(150)
    assert page.evaluate("currentRoute") == "exceptions"
    assert page.locator("#reg-list .ri").count() == sum(e["category"] == "Compliance" for e in d["exceptions"])
    assert page.evaluate("EXC_STATE.cat") == "Compliance"


def test_a_calm_domain_says_so(start):  # noqa: F811
    page = opened(start, "en")
    page.evaluate("DB.exceptions = DB.exceptions.filter(e => e.category !== 'Manager Oversight'); render()")
    assert DOM_STATE["en"]["clear"] in dom_text(page, "managers")
    assert "Findings: 0" in dom_text(page, "managers")


# ---------- where a finding comes from (lineage) ----------
@pytest.mark.parametrize("lang", LANGS)
def test_finding_lists_its_source_files_and_details_carry_their_fingerprint(start, lang):  # noqa: F811
    page = opened(start, lang)
    d = db(page)
    page.evaluate("goto('exceptions')")
    for e in d["exceptions"]:
        page.evaluate("id => { EXC_STATE.sel = id; refreshExceptions(); }", e["id"])
        files = [f.strip() for f in e["source"].split("/") if f.strip()]
        shown = page.evaluate("() => [...document.querySelectorAll('#exc-detail .lin-list .mono')].map(s => s.textContent)")
        assert shown == files, e["id"]
    # No fingerprint on the main screen: it is a technical identifier, kept in Details.
    assert "SHA-256" not in page.inner_text("#exc-detail")
    page.click("#exc-detail [data-open-details]")
    page.wait_for_timeout(150)
    last = d["exceptions"][-1]
    sha = next(i["sha256"] for i in d["inputs"] if i["file"] == last["source"].split("/")[0].strip())
    assert sha[:8] in page.inner_text("#details-body")


# ---------- data checks summary ----------
@pytest.mark.parametrize("lang", LANGS)
def test_data_checks_summary_counts_the_rows_below(start, lang):  # noqa: F811
    page = opened(start, lang)
    page.evaluate("goto('data')")
    d = db(page)
    n = len(d["inputs"])
    of = "{} of {}" if lang == "en" else "{} sur {}"
    assert of.format(n, n) in page.inner_text(".doms [data-dq=files]")
    assert of.format(d["manifest"]["verified"], d["manifest"]["inputsHashed"]) in page.inner_text(".doms [data-dq=fingerprints]")
    # One file too old: the summary says it, from the same check as the table.
    page.evaluate("DB.inputs[0].asOf = '2020-01-01 00:00 UTC'; validate(); render()")
    assert of.format(n - 1, n) in page.inner_text(".doms [data-dq=files]")
    assert page.locator(".doms [data-dq=files] .tag.crit").count() == 1


# ---------- decision log (an audit log) ----------
LOG = [
    {"seq": 1, "item": "RE-01", "decision": "DEFER", "author": "A. Martin", "authorStatus": "SELF_DECLARED", "recordedAt": "2026-11-14T09:00:00+00:00", "comment": "Wait for the call", "supersedes": None, "prev": "x"},
    {"seq": 2, "item": "RE-01", "decision": "APPROVE", "author": "B. Diallo", "authorStatus": "SELF_DECLARED", "recordedAt": "2026-11-15T10:30:00+00:00", "comment": "", "supersedes": 1, "prev": "y"},
]


def with_log(page):
    page.evaluate(
        """log => { MODE = 'app'; SOURCE = { kind: 'local', name: 'r', folder: 'reviews/r' };
        Object.assign(DEC, { id: DB.reporting.runId, error: null,
          data: { ok: true, decisions: log, current: { 'RE-01': 2 }, decided: 1, total: DB.reviewQueue.length, chain: { ok: true, count: 2, head: 'h' } } });
        RUN_STATE.sel = DB.reporting.runId; goto('runs'); }""",
        LOG,
    )


@pytest.mark.parametrize("lang", LANGS)
def test_decision_log_lists_every_line_newest_first_and_searches(start, lang):  # noqa: F811
    page = opened(start, lang)
    with_log(page)
    seqs = page.evaluate("() => [...document.querySelectorAll('.dec-log li')].map(l => l.dataset.logSeq)")
    assert seqs == ["2", "1"]
    page.fill("#log-q", "martin")
    assert page.evaluate("() => [...document.querySelectorAll('.dec-log li')].map(l => l.dataset.logSeq)") == ["1"]
    assert page.evaluate("document.activeElement.id") == "log-q"
    page.fill("#log-q", "nobody")
    assert page.locator(".dec-log li").count() == 0


def test_no_decision_log_without_a_saved_review(start):  # noqa: F811
    page = opened(start, "en")
    page.evaluate("goto('runs')")
    assert page.locator("#dec-journal").count() == 0
