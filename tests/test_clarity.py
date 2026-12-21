"""Clarity: every screen reads at a glance and loses nothing (docs/CLARITY.md).

The overview answers one question, "what is to be decided, and by when?": at most two screen heights at 1440×900,
no table wider than four columns, a finding named at most twice on a screen, every state followed by its action.
Checked in English and French, at 360 and 1440 px.
"""

from __future__ import annotations

import pytest
from analyst_helpers import BASE
from test_plain_ui import browser, start, until  # noqa: F401  (fixtures)

LANGS = ["en", "fr"]
WIDTHS = [360, 1440]


def opened(start, lang, width, **kw):  # noqa: F811
    page = start(width=width, height=900, reduced_motion="reduce", **kw)
    page.evaluate("l => setLang(l)", lang)
    page.wait_for_timeout(150)
    return page


# ---------- the overview fits two screens ----------

@pytest.mark.parametrize("lang", LANGS)
def test_overview_is_at_most_two_screens_high_at_1440(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    assert page.evaluate("document.querySelector('#main').scrollHeight") <= 2 * 900


@pytest.mark.parametrize("lang", LANGS)
def test_overview_keeps_room_for_text_that_another_system_draws_wider(start, lang):  # noqa: F811
    """Linux draws the same font about 1 % wider than macOS: a line wraps, and the page must still fit. Tested at twice that."""
    page = opened(start, lang, 1440)
    page.evaluate("[...document.querySelectorAll('#page *')].forEach(e => e.style.setProperty('letter-spacing', '.02em', 'important'))")
    page.wait_for_timeout(150)
    assert page.evaluate("document.querySelector('#main').scrollHeight") <= 2 * 900


# ---------- no table wider than four columns ----------

COLUMNS = """() => [...document.querySelectorAll('#page table')].filter(t => t.getClientRects().length).map(t => {
  const rows = [...t.rows].filter(r => r.getClientRects().length && !r.classList.contains('dec-row'));
  return Math.max(0, ...rows.map(r => [...r.cells].reduce((n, c) => n + (c.colSpan || 1), 0))); })"""


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
def test_no_overview_table_has_more_than_four_columns(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    cols = page.evaluate(COLUMNS)
    assert cols and max(cols) <= 4, cols


# ---------- a finding is named at most twice on a screen ----------

# Each name of a finding (its title, its short label, its decision request), longest first: a short label inside a title counts once.
MENTIONS = """() => { const page = document.querySelector('#page').innerText.toLowerCase();
  return DB.exceptions.map(e => { const r = DB.reviewQueue.find(x => x.linked === e.id); let text = page, n = 0;
    const names = [...new Set([excTitle(e), viewLabel(e), r ? itemLabel(r) : null].filter(Boolean).map(s => s.toLowerCase()))].sort((a, b) => b.length - a.length);
    for (const s of names) { const parts = text.split(s); n += parts.length - 1; text = parts.join('\u0000'); }
    return [e.id, n]; }); }"""


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("route", ["overview", "exceptions", "policy"])
def test_a_finding_appears_at_most_twice_on_a_screen(start, lang, width, route):  # noqa: F811
    page = opened(start, lang, width)
    page.evaluate("r => goto(r)", route)
    page.wait_for_timeout(100)
    shown = page.evaluate(MENTIONS)
    assert all(n <= 2 for _, n in shown), shown
    if route == "overview":
        assert all(n >= 1 for _, n in shown), shown          # nothing dropped: every finding is still there


# ---------- every state is followed by its action ----------

STATES = """() => [...document.querySelectorAll('#page .tag, #page .sa-s')].filter(e => e.getClientRects().length && !e.closest('.eyebrow')).map(e => {
  const box = e.closest('.sa, .due'), act = e.closest('button, summary') || (box && box.querySelector('button, summary, a[href]'));
  return [e.textContent.trim(), !!act]; })"""


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
def test_every_state_badge_comes_with_an_action(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    states = page.evaluate(STATES)
    assert states and all(ok for _, ok in states), [s for s, ok in states if not ok]


@pytest.mark.parametrize("lang", LANGS)
def test_each_figure_says_what_to_do(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    stats = page.evaluate("[...document.querySelectorAll('#page .stat')].map(s => [s.querySelector('.sa-s')?.textContent, s.querySelector('.sa-a')?.textContent])")
    assert 1 <= len(stats) <= 4
    words = {"en": {"To do", "In progress", "Done"}, "fr": {"À faire", "En cours", "Terminé"}}[lang]
    assert all(s in words and a for s, a in stats), stats
    decision = page.inner_text("#dec-progress")
    assert decision.startswith({"en": "To do", "fr": "À faire"}[lang])
    assert {"en": "Record 4 decisions", "fr": "Enregistrer 4 décisions"}[lang] in decision
    nxt = page.evaluate("[...document.querySelectorAll('.summary .due.next')].map(li => li.dataset.due)")
    assert nxt == [BASE["reviewQueue"][0]["id"]]                     # the next step is marked where it is


# ---------- the alert: what is to be decided and by when ----------

@pytest.mark.parametrize("lang", LANGS)
def test_the_alert_lists_each_decision_with_its_due_date_and_action(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    items = page.evaluate("[...document.querySelectorAll('.summary .due')].map(li => [li.dataset.due, li.querySelector('.due-d').textContent, !!li.querySelector('button')])")
    assert [i[0] for i in items] == [r["id"] for r in BASE["reviewQueue"]]
    for (_, due, act), r in zip(items, BASE["reviewQueue"]):
        assert act and page.evaluate("d => FMT.day(d)", r["due"]) in due
    page.click(".summary .due button >> nth=0")
    until(page, "!!document.querySelector('[data-dec-panel] select[name=decision]')")
    assert page.evaluate("document.activeElement.name") == "decision"


# ---------- allocation: target and drift leave the view, never the page ----------

@pytest.mark.parametrize("lang", LANGS)
def test_allocation_keeps_target_and_drift_on_hover_and_in_the_panel(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    heads = page.evaluate("[...document.querySelectorAll('#alloc thead th')].map(t => t.textContent)")
    assert len(heads) <= 3 and not any(h in heads for h in ("Target", "Drift", "Cible", "Dérive"))
    p = BASE["policy"][0]
    title = page.get_attribute(f'#alloc tr[data-asset="{p["asset"]}"]', "title")
    assert page.evaluate("v => FMT.pct(v, true)", p["target"]) in title and page.evaluate("v => FMT.points(v)", p["drift"]) in title
    page.click("#alloc [data-panel=allocation] >> nth=0")
    until(page, "document.querySelector('#panel').classList.contains('open')")
    assert page.locator("#panel [data-panel-asset]").count() == len(BASE["policy"])
    page.keyboard.press("Escape")
    until(page, "!document.querySelector('#panel').classList.contains('open')")


@pytest.mark.parametrize("lang", LANGS)
def test_a_state_shared_by_most_classes_is_said_once(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    within = sum(p["status"] == "OK" for p in BASE["policy"])
    assert within * 2 > len(BASE["policy"])
    said = page.inner_text("#alloc .card-s")
    assert {"en": "Unless stated: Within range", "fr": "Sauf mention : Dans la fourchette"}[lang] in said
    assert page.locator("#alloc tbody .tag").count() == len(BASE["policy"]) - within


# ---------- liquidity: the chart alone, the rest in the panel ----------

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
def test_liquidity_shows_the_chart_with_its_notes_and_the_rest_in_the_panel(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    assert page.locator("#page .liq-row, #page tr[data-scenario]").count() == 0
    low = min(BASE["liquidity"], key=lambda r: r["projectedCash"])
    below = next(r for r in BASE["liquidity"] if r["status"] == "CONSTRAINT")
    notes = page.evaluate("Object.fromEntries([...document.querySelectorAll('#liq-chart [data-note]')].map(t => [t.dataset.note, t.textContent]))")
    assert page.evaluate("d => FMT.day(d)", low["period"]) in notes["low"]
    assert page.evaluate("d => FMT.day(d)", below["period"]) in notes["below"]
    page.click("#liq [data-panel=liquidity]")
    until(page, "document.querySelector('#panel').classList.contains('open')")
    assert page.locator("#panel .liq-row").count() == len(BASE["liquidity"])
    assert page.locator("#panel tr[data-scenario]").count() == len(BASE["liquidityStress"])
    cut = page.evaluate("[...document.querySelectorAll('#panel table.stress th, #panel table.stress td')].filter(c => c.scrollWidth > c.clientWidth + 1 || c.getBoundingClientRect().right > document.querySelector('#panel').getBoundingClientRect().right + 1).map(c => c.textContent)")
    assert cut == []


# ---------- one list of what is to be decided ----------

@pytest.mark.parametrize("lang", LANGS)
def test_findings_and_decision_requests_are_one_list(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    rows = page.evaluate("[...document.querySelectorAll('#to-decide tbody tr[data-goto-exc]')].map(r => r.dataset.gotoExc)")
    assert rows == [e["id"] for e in BASE["exceptions"]]
    linked = {r["linked"] for r in BASE["reviewQueue"]}
    toggles = page.evaluate("[...document.querySelectorAll('#to-decide [data-dec-toggle]')].map(b => b.closest('tr').dataset.gotoExc)")
    assert set(toggles) == linked
    assert page.locator("#page section.card", has_text={"en": "Decision requests", "fr": "Demandes de décision"}[lang]).count() == 0


# ---------- quiet things fold into one line ----------

@pytest.mark.parametrize("lang", LANGS)
def test_checks_managers_and_the_analyst_off_are_one_line_each(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    line = page.inner_text("#checks-line summary")
    assert {"en": "Done", "fr": "Terminé"}[lang] in line and {"en": "6 of 6", "fr": "6 contrôles des données réussis sur 6"}[lang] in line
    assert not page.is_visible("#checks-line .rows")
    page.click("#checks-line summary")
    assert page.is_visible("#checks-line .rows")
    assert page.evaluate("document.querySelector('#analyst').matches('.an-line') && !document.querySelector('#analyst.card')")
    assert page.evaluate("document.querySelector('#analyst').getBoundingClientRect().height") < 80


# ---------- register: search, and filters on demand ----------

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
def test_register_shows_filters_on_demand_and_shared_badges_once(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    page.evaluate("goto('exceptions')")
    assert page.is_visible("#exc-search") and not page.is_visible("#f-cat")
    page.click("#f-toggle")
    assert page.is_visible("#f-cat") and page.get_attribute("#f-toggle", "aria-expanded") == "true"
    page.select_option("#f-cat", "Compliance")
    assert page.inner_text("#f-toggle").endswith("1")
    page.click("[data-reset]") if page.locator("[data-reset]").count() else page.select_option("#f-cat", "ALL")
    shared = page.inner_text("#reg-shared")
    assert {"en": "Open", "fr": "Ouvert"}[lang] not in shared        # an open finding is an alert: never said once above
    open_badges = page.evaluate("t => [...document.querySelectorAll('#reg-list .ri .tag')].filter(b => b.textContent.trim() === t).length", {"en": "Open", "fr": "Ouvert"}[lang])
    assert open_badges == len(BASE["exceptions"])
    assert page.locator("#reg-list .ri .tag").count() == 2 * len(BASE["exceptions"])    # its state and its rating, on every row


# ---------- policy: the concentration table only when a class is above the cap ----------

@pytest.mark.parametrize("lang", LANGS)
def test_concentration_is_one_sentence_without_a_breach_and_a_table_with_one(start, lang):  # noqa: F811
    page = opened(start, lang, 1440)
    page.evaluate("goto('policy')")
    assert all(c["status"] != "breach" for c in BASE["concentration"])
    assert page.locator("#conc table").count() == 0
    assert {"en": "Every asset class is below the 45", "fr": "Toutes les classes d’actifs sont sous le plafond de 45"}[lang] in page.inner_text("#conc")
    page.evaluate("DB.concentration[0].status = 'breach'; render()")
    assert page.locator("#conc table tbody tr").count() == len(BASE["concentration"])


# ---------- setup: the names in the drawing never overlap ----------

OVERLAPS = """() => { const r = [...document.querySelectorAll('.su-art text')].filter(t => t.textContent.trim()).map(t => t.getBoundingClientRect());
  let n = 0; for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) { const a = r[i], b = r[j];
    if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) n++; } return [r.length, n]; }"""


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
def test_file_names_in_the_setup_drawing_never_overlap(start, lang, width):  # noqa: F811
    page = opened(start, lang, width)
    page.evaluate("startOver()")
    page.wait_for_selector(".su-art")
    for k in range(6):
        page.evaluate("k => { SETUP.files = Object.fromEntries(SETUP_FILES.slice(0, k).map(x => [x.f, {name: x.f, text: 'x', rows: 1, sha: '0'.repeat(64), missing: [], err: null}])); render(); }", k)
        texts, overlaps = page.evaluate(OVERLAPS)
        assert texts >= 1 and overlaps == 0, (k, texts, overlaps)
        if k < 5:
            assert page.evaluate("k => document.querySelector('.su-next').textContent.trim() === SETUP_FILES[k].t", k)


# ---------- motion only serves attention ----------

def test_nothing_moves_for_decoration_and_a_recorded_decision_is_lit_once(start):  # noqa: F811
    page = start(width=1440, height=900)
    page.wait_for_timeout(1800)
    assert page.evaluate("document.getAnimations().filter(a => a.effect.getComputedTiming().iterations === Infinity && a.effect.target?.closest('#page')).length") == 0
    b = page.locator(".summary").bounding_box()
    page.mouse.move(b["x"] + 100, b["y"] + 60)
    assert page.evaluate("getComputedStyle(document.querySelector('.summary'), '::before').content") in ("none", "normal")
    page.evaluate("document.querySelector('#main').scrollTop = 400")
    page.wait_for_timeout(100)
    assert page.evaluate("getComputedStyle(document.querySelector('.summary')).transform") == "none"
    item = BASE["reviewQueue"][0]["id"]
    page.click(f'[data-dec-toggle="{item}"]')
    page.select_option(f'[data-dec-panel="{item}"] [name=decision]', "APPROVE")
    page.fill(f'[data-dec-panel="{item}"] [name=author]', "Ada")
    page.click(f'[data-dec-panel="{item}"] [type=submit]')
    until(page, f"!!document.querySelector('[data-due=\"{item}\"].attend')")
    assert page.evaluate("!!document.getElementById('dec-progress').closest('.stat').classList.contains('attend')")


# ---------- only a compliant state is said once; an alert stays on every row with its button ----------

# Five rows in each list; the first `n` are in alert, the others compliant (100 %, 60 % and 0 % in alert).
SHAPE = """([n, kind]) => {
  if (kind === 'allocation') DB.policy.forEach((p, i) => { p.status = i < n ? 'BREACH' : 'OK'; });
  if (kind === 'liquidity') { const l0 = DB.liquidity[0];
    DB.liquidity = ['2026-11-17', '2026-12-01', '2026-12-15', '2026-12-29', '2027-01-12'].map((d, i) => ({ ...l0, period: d,
      status: i < n ? 'CONSTRAINT' : 'OK', projectedCash: i < n ? l0.floor * 0.5 : l0.floor * 1.5 })); }
  if (kind === 'register') { DB.exceptions = DB.exceptions.slice(0, 5);
    DB.exceptions.forEach((e, i) => { e.status = i < n ? 'OPEN' : 'CLOSED'; e.severity = i < n ? 'HIGH' : e.severity; }); }
  render(); }"""
# Each row in alert: its badge text, and whether a button stands beside it.
ROWS = {
    "allocation": "() => [...document.querySelectorAll('#alloc tbody tr')].filter(r => DB.policy.find(p => p.asset === r.dataset.asset).status !== 'OK')"
                  ".map(r => [r.querySelector('.tag')?.textContent.trim(), !!r.querySelector('.sa .tag') && !!r.querySelector('.sa button')])",
    "policy": "() => [...document.querySelectorAll('#page table')[0].querySelectorAll('tbody tr')].filter((r, i) => DB.policy[i].status !== 'OK')"
              ".map(r => [r.querySelector('.tag')?.textContent.trim(), !!r.querySelector('.sa button')])",
    "liquidity": "() => [...document.querySelectorAll('#page table')].find(t => t.closest('.card').querySelector('.card-t').textContent === tr('ui.liquidity'))"
                 ".querySelectorAll('tbody tr').length && [...[...document.querySelectorAll('#page table')].find(t => t.closest('.card').querySelector('.card-t').textContent === tr('ui.liquidity'))"
                 ".querySelectorAll('tbody tr')].filter((r, i) => DB.liquidity[i].status !== 'OK').map(r => [r.querySelector('.tag')?.textContent.trim(), !!r.querySelector('.sa button')])",
    "register": "() => [...document.querySelectorAll('#reg-list .ri')].filter(b => DB.exceptions.find(e => e.id === b.dataset.exc).status === 'OPEN')"
                ".map(b => [[...b.querySelectorAll('.tag')].map(t => t.textContent.trim()).join(' + '), b.tagName === 'BUTTON'])",
}
ALERT = {"allocation": {"en": "Breach", "fr": "Dépassement"}, "policy": {"en": "Breach", "fr": "Dépassement"},
         "liquidity": {"en": "Below cash floor", "fr": "Sous le plancher de trésorerie"}, "register": {"en": "Open + High", "fr": "Ouvert + Élevée"}}
CALM_WORD = {"allocation": {"en": "Within range", "fr": "Dans la fourchette"}, "policy": {"en": "Within range", "fr": "Dans la fourchette"},
             "liquidity": {"en": "Above cash floor", "fr": "Au-dessus du plancher de trésorerie"}, "register": {"en": "Closed", "fr": "Clos"}}
SAID = {"allocation": "#alloc .card-s", "policy": "#page", "liquidity": "#page", "register": "#reg-shared"}
ROUTE = {"allocation": "overview", "policy": "policy", "liquidity": "policy", "register": "exceptions"}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("n", [5, 3, 0], ids=["100pc", "60pc", "0pc"])
@pytest.mark.parametrize("kind", ["allocation", "policy", "liquidity", "register"])
def test_an_alert_state_stays_on_every_row_with_its_button(start, lang, n, kind):  # noqa: F811
    page = opened(start, lang, 1440)
    page.evaluate("r => goto(r)", ROUTE[kind])
    page.evaluate(SHAPE, [n, "allocation" if kind == "policy" else kind])
    rows = page.evaluate(ROWS[kind])
    assert len(rows) == n and all(text == ALERT[kind][lang] and act for text, act in rows), rows
    said = page.inner_text(SAID[kind])
    for prefix in ({"en": "Unless stated: ", "fr": "Sauf mention : "}[lang], {"en": "All: ", "fr": "Tous : "}[lang]):
        assert prefix + ALERT[kind][lang].split(" + ")[0] not in said and prefix + {"en": "High", "fr": "Élevée"}[lang] not in said
    if n == 0 and kind == "policy":   # the policy table states every row, compliant or not
        tags = page.evaluate("() => [...document.querySelectorAll('#page table')[0].querySelectorAll('tbody tr .tag')].map(t => t.textContent.trim())")
        assert tags == [CALM_WORD[kind][lang]] * 5
    elif n == 0:   # every row compliant: said once, never on the rows
        assert {"en": "All: ", "fr": "Tous : "}[lang] + CALM_WORD[kind][lang] in said


CUT = """() => [...document.querySelectorAll('#alloc .scroll-x, #to-decide .scroll-x')].flatMap(s => { const box = s.getBoundingClientRect();
  return [...s.querySelectorAll('button')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect())
    .filter(r => r.right > box.right + 1 || r.left < box.left - 1).map(() => s.parentElement.id); })"""


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("n", [5, 3, 0], ids=["100pc", "60pc", "0pc"])
def test_no_button_beside_an_alert_is_cut(start, lang, width, n):  # noqa: F811
    page = opened(start, lang, width)
    # the asset-class names and weights of essais/B_tensions, where the cut was seen
    page.evaluate("""() => ['Private Equity', 'Obligations CEMAC', 'Cash', 'Actions cotées', 'Immobilier']
      .forEach((a, i) => { DB.policy[i].asset = a; DB.policy[i].current = [17.25, 28.25, 4.75, 34.25, 15.5][i]; })""")
    page.evaluate(SHAPE, [n, "allocation"])
    assert page.evaluate(CUT) == []
