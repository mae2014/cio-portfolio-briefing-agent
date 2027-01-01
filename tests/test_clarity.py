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
    page.select_option(f'[data-dec-panel="{item}"] [name=decision]', "REJECT")  # lot 2: REJECT until lot 4 (no 3.0.0 review on the page); back to APPROVE in lot 4
    page.fill(f'[data-dec-panel="{item}"] [name=author]', "Ada")
    page.fill(f'[data-dec-panel="{item}"] [name=comment]', "Synthetic comment")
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


# ---------- the four portfolio screens (G01-P01 lot 1) under the same standard ----------
# Each screen answers one question; a piece of information is shown once; the detail opens in the side panel; an alert
# keeps its badge and its button on its row; only a compliant state is said once above the list. Checked in five
# states: the sample as it is, mixed alerts, all in alert, nothing to list, and a failed input file.

MONITORS = ["allocation", "liquidity", "managers", "compliance"]
MON_STATES = ["normal", "mixed", "all_alert", "empty", "blocked"]
CATEGORY = {"managers": "Manager Oversight", "compliance": "Compliance"}
SOURCE = {"allocation": "portfolio.csv", "liquidity": "liquidity.csv", "managers": "managers.csv", "compliance": "compliance.csv"}

# Five rows, the first n in alert; `empty` leaves no row; `blocked` fails the screen's own input file.
MON_SHAPE = """([route, state, cat, file]) => {
  const n = state === 'all_alert' ? 5 : state === 'mixed' ? 3 : null;
  if (state === 'blocked') { DB.inputs.find(i => i.file === file).sha256Verified = false; validate(); }
  if (route === 'allocation') {
    if (state === 'empty') DB.policy = [];
    if (n !== null) DB.policy.forEach((p, i) => { p.status = i < n ? 'BREACH' : 'OK'; });
  }
  if (route === 'liquidity') {
    if (state === 'empty') { DB.liquidity = []; DB.liquidityStress = []; }
    if (n !== null) { const l0 = DB.liquidity[0];
      DB.liquidity = ['2026-11-17', '2026-12-01', '2026-12-15', '2026-12-29', '2027-01-12'].map((d, i) => ({ ...l0, period: d,
        status: i < n ? 'CONSTRAINT' : 'OK', projectedCash: i < n ? l0.floor * 0.5 : l0.floor * 1.5 }));
      DB.liquidityStress = []; }
  }
  if (cat) {
    const one = DB.exceptions.find(e => e.category === cat), rest = DB.exceptions.filter(e => e.category !== cat);
    if (state === 'empty') DB.exceptions = rest;
    if (n !== null) DB.exceptions = rest.concat([0, 1, 2, 3, 4].map(i => ({ ...structuredClone(one), id: one.id + '-' + i,
      status: i < n ? 'OPEN' : 'CLOSED' })));
  }
  goto(route); render(); }"""

# Every row of the screen: [is it in alert, its badge texts, has a button beside the badge].
MON_ROWS = """route => [...document.querySelectorAll('#page tr[data-monitor-asset], #page tr[data-monitor-period], #page tr[data-monitor-scenario], #page tr[data-monitor-finding]')].map(r => {
  let alert;
  if (r.dataset.monitorAsset !== undefined) alert = DB.policy.find(p => p.asset === r.dataset.monitorAsset).status !== 'OK';
  else if (r.dataset.monitorPeriod !== undefined) alert = DB.liquidity.find(l => l.period === r.dataset.monitorPeriod).status === 'CONSTRAINT';
  else if (r.dataset.monitorScenario !== undefined) alert = !!facts().stress.find(s => s.name === r.dataset.monitorScenario).firstBreach;
  else alert = OPEN_STATES.includes(DB.exceptions.find(e => e.id === r.dataset.monitorFinding).status);
  return [alert, [...r.querySelectorAll('.tag')].map(t => t.textContent.trim()), !!r.querySelector('.sa .tag') && !!r.querySelector('.sa button')]; })"""

ALERT_WORDS = {"en": ["Breach", "Watch", "Below cash floor", "Open", "Investigating", "High", "Medium", "Low"],
               "fr": ["Dépassement", "Vigilance", "Sous le plancher de trésorerie", "Ouvert", "En cours d’analyse", "Élevée", "Moyenne", "Faible"]}
SHARED = {"en": ("Unless stated: ", "All: "), "fr": ("Sauf mention : ", "Tous : ")}

# Buttons cut by a scrolling table, and anything that sticks out of its card.
MON_CUT = """() => [...document.querySelectorAll('#page .scroll-x')].flatMap(s => { const box = s.getBoundingClientRect();
  return [...s.querySelectorAll('button')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect())
    .filter(r => r.right > box.right + 1 || r.left < box.left - 1).map(() => 'cut'); })"""
MON_OUT = """() => [...document.querySelectorAll('#page .card')].flatMap(c => { const r = c.getBoundingClientRect();
  return [...c.querySelectorAll('*')].filter(e => !e.closest('svg,.lc-tip,[aria-hidden=true]') && e.getClientRects().length
    && e.getBoundingClientRect().right > r.right + 1).map(e => e.tagName + '.' + e.className); }).slice(0, 5)"""


def monitor(start, lang, width, route, state):  # noqa: F811
    page = opened(start, lang, width)
    page.evaluate(MON_SHAPE, [route, state, CATEGORY.get(route), SOURCE[route]])
    page.wait_for_timeout(80)
    return page


@pytest.mark.parametrize("state", MON_STATES)
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("route", MONITORS)
def test_portfolio_screens_keep_every_alert_with_its_action(start, route, lang, width, state):  # noqa: F811
    page = monitor(start, lang, width, route, state)
    rows = page.evaluate(MON_ROWS, route)
    alerts = [r for r in rows if r[0]]
    # an alert keeps its own badge and its button on its row
    assert all(tags and act for _, tags, act in alerts), alerts
    # an alert is never said once above the list
    said = page.inner_text("#page .card-h") if page.query_selector("#page .card-h") else ""
    for prefix in SHARED[lang]:
        assert not any(prefix + w in said for w in ALERT_WORDS[lang]), said
    # a compliant row never repeats the state said above the list
    for alert, tags, _ in rows:
        if not alert and any(p in said for p in SHARED[lang]):
            assert not any(t and (p + t) in said for t in tags for p in SHARED[lang]), (tags, said)
    if state == "all_alert":
        assert len(alerts) == 5
    if state == "mixed":
        assert len(alerts) == 3 and len(rows) == 5
    if state == "empty":
        assert rows == [] and page.query_selector("#page [data-monitor-empty]")
    if state == "blocked":
        box = page.query_selector('#page [role="alert"]')
        assert box and box.query_selector('[data-goto="data"]') and SOURCE[route] in box.inner_text()
    else:
        assert not page.query_selector('#page [role="alert"]')
    # nothing cut, nothing sticks out, no sideways scroll of the page
    assert page.evaluate(MON_CUT) == []
    assert page.evaluate(MON_OUT) == []
    assert page.evaluate("document.querySelector('#main').scrollWidth <= document.querySelector('#main').clientWidth")


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("route", MONITORS)
def test_portfolio_screens_say_each_thing_once(start, route, lang, width):  # noqa: F811
    page = monitor(start, lang, width, route, "normal")
    text = page.inner_text("#page")
    title = page.inner_text("#page h1.title")
    assert title not in page.evaluate("() => [...document.querySelectorAll('#page .card-t')].map(t => t.textContent)")
    assert "ui." not in text
    # no second card repeating the rows: one list per screen; a row is named at most twice (its row, and one fact said
    # once above the list such as the highest concentration), as on the other screens
    names = page.evaluate("""() => [...document.querySelectorAll('#page tr[data-monitor-asset] td:first-child, #page tr[data-monitor-finding] td:first-child, #page tr[data-monitor-period] td:first-child')]
      .map(td => td.childNodes[0].textContent.trim())""")
    assert names and all(text.count(n) <= 2 for n in names), [(n, text.count(n)) for n in names]
    assert len(page.query_selector_all("#page table")) == 1
    # no figure, fingerprint or identifier repeated below the list
    assert page.evaluate("document.querySelectorAll('#page .card').length === document.querySelectorAll('#page .grid > .card').length")
    assert not page.query_selector("#page .kv.quotes")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("route", MONITORS)
def test_portfolio_detail_opens_in_the_side_panel(start, route, lang):  # noqa: F811
    page = monitor(start, lang, 1440, route, "normal")
    button = page.query_selector("#page tr .sa button[data-panel]") or page.query_selector("#page [data-panel]")
    topic = button.get_attribute("data-panel")
    button.click()
    until(page, "document.querySelector('#panel').classList.contains('open')")
    assert page.evaluate("document.activeElement.id") == "panel-close"
    assert page.inner_text("#panel-t").strip()
    if topic == "finding":
        at = button.get_attribute("data-panel-at")
        assert page.query_selector(f'#panel [data-panel-finding="{at}"]')
        page.click(f'#panel [data-goto-exc="{at}"]')
        until(page, "currentRoute === 'exceptions'")
        assert page.evaluate("EXC_STATE.sel") == at
        assert not page.evaluate("document.querySelector('#panel').classList.contains('open')")
    else:
        page.keyboard.press("Escape")
        until(page, "!document.querySelector('#panel').classList.contains('open')")
        assert page.evaluate("currentRoute") == route


@pytest.mark.parametrize("route", MONITORS)
def test_portfolio_screens_change_no_engine_figure_and_never_move_for_decoration(start, route):  # noqa: F811
    page = opened(start, "en", 1440)
    before = page.evaluate("JSON.stringify(DB)")
    page.evaluate("r => goto(r)", route)
    page.wait_for_timeout(1500)
    assert page.evaluate("JSON.stringify(DB)") == before
    assert page.evaluate("document.getAnimations().filter(a => a.effect?.getComputedTiming().iterations === Infinity).length") == 0
