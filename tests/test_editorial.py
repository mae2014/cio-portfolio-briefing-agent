"""The editorial standard (docs/EDITORIAL.md, section 8), checked on the screens themselves and in the saved briefing."""

from __future__ import annotations

import json
import re

import pytest
from analyst_helpers import BASE, ROOT, FakeProvider, save
from declared_dates import declared
from test_plain_ui import browser, start  # noqa: F401  (fixtures)

from cio_agent.i18n import catalogue
from cio_agent.server import CSV_FILES, run_engine

ROUTES = ["overview", "exceptions", "policy", "briefing", "data", "checks", "runs", "system"]
MAIN = ["overview", "exceptions", "policy", "briefing", "data"]
EN, FR = catalogue("en"), catalogue("fr")
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")

# Every visible text node and spoken label of the open screen. ``quoted``: client data, technical (.mono, lang=en), icons.
NODES = """() => { const out = [], seen = e => { const s = getComputedStyle(e); return e.getClientRects().length && s.visibility !== 'hidden'; };
  const skip = e => e.closest('.mono, .m, .hash, .code, .facts, [lang=en]:not(html):not([data-lang]), [data-quote], script, style, .name, pre, [data-lang], .kbd, kbd, option[value=USD], select[name=currency], .su-path, [data-copy], .ws, .link-row');
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const e = n.parentElement; if (!n.textContent.trim() || skip(e)) continue; if (e.closest('.sr-only') || seen(e)) out.push(n.textContent.trim()); }
  for (const e of document.querySelectorAll('[aria-label], [placeholder], [title]')) { if (skip(e) || !seen(e)) continue; for (const a of ['aria-label', 'placeholder', 'title']) if (e.getAttribute(a)) out.push(e.getAttribute(a)); }
  return out.filter(t => !/^[0-9a-f]{64}$/.test(t)); }"""


def data_strings(run):
    """Texts that come from the user's files and settings, as the screens may show them."""
    out = {run["reporting"]["institution"], run["reporting"]["currency"], "CIO", "CSV", "JSON", "SHA", "UTC", "briefing.md", "ANTHROPIC", "anthropic"}
    for p in run["policy"]:
        out.add(p["asset"])
    for e in run["exceptions"]:
        out |= {e["owner"], e["id"], e["rule"], str(e["facts"].get("input_rows"))} | ({e["title"], e["risk"], e["observed"], e["permitted"]} if e["category"] in ("Compliance", "Manager Oversight") else set())
    out |= {r["id"] for r in run["reviewQueue"]}
    for i in run["inputs"]:
        out |= {i["file"], i["owner"], i["source"]}
    return out | {item["note"] for item in run["liquidity"]}


def screens(page, *, details=True):
    return list(_screens(page, details))


def _screens(page, details):
    """(name, texts) for every screen, every finding, the decision form, the guide, the search, Help and Details."""
    page.evaluate("document.documentElement.style.setProperty('--t', '0s')")
    for route in ROUTES:
        page.evaluate("r => goto(r)", route)
        page.wait_for_timeout(80)
        yield route, page.evaluate(NODES)
    for e in page.evaluate("DB.exceptions.map(e => e.id)"):
        page.evaluate("id => goto('exceptions', id)", e)
        yield "finding", page.evaluate(NODES)
    page.evaluate("goto('overview'); document.querySelector('[data-dec-toggle]')?.click()")
    yield "decision", page.evaluate(NODES)
    page.evaluate("DEC.stacked = null; tourOpen(0)")
    for i in range(4):
        page.evaluate("i => { TOUR.i = i; tourRender(); }", i)
        yield f"guide {i}", page.evaluate(NODES)
    page.evaluate("tourClose(); palOpen()")
    yield "search", page.evaluate(NODES)
    page.evaluate("overlaysClose(); helpToggle()")
    yield "help", page.evaluate(NODES)
    page.evaluate("helpClose()")
    if details:
        page.evaluate("detailsOpen()")
        page.wait_for_timeout(350)
        yield "details", page.evaluate(NODES)
        page.evaluate("overlaysClose()")


def opened(start, lang, **kw):  # noqa: F811
    page = start(reduced_motion="reduce", **kw)
    page.evaluate("l => setLang(l)", lang)
    return page


# ---------- no text outside the catalogues ----------

def test_catalogues_are_complete_and_equal():
    assert set(EN) == set(FR) and all(v.strip() for d in (EN, FR) for v in d.values())
    for k in EN:
        assert sorted(set(re.findall(r"\{\w+\}", EN[k]))) == sorted(set(re.findall(r"\{\w+\}", FR[k]))), k
        assert EN[k].count("|") == FR[k].count("|"), k


def test_every_key_used_exists_and_every_key_is_used():
    code = "\n".join(p.read_text(encoding="utf-8") for p in [*(ROOT / "frontend" / "src").iterdir(), *(ROOT / "src" / "cio_agent").glob("*.py")])
    used = set(re.findall(r"['\"]((?:ui|head|brief|limits|rule|engine|fmt|md|setup|date)\.[a-z_0-9A-Z]+)['\"]", code))
    used -= {"date.day"}   # a format of the sourced text (sourced.FORMATS), not a key
    assert used <= set(EN), used - set(EN)
    english = {v: k for k, v in EN.items()}
    from_engine = {english[x] for x in re.findall(r'"([^"\n]+)"', code) if x in english}
    unused = {k for k in EN if k not in used and k not in from_engine and not k.startswith(("rule.", "engine.", "limits.", "brief.s"))}
    assert unused == set()


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_no_visible_text_outside_the_catalogue(start, lang):  # noqa: F811
    """Every catalogue text is marked at run time; any other words on a screen are client data or an error."""
    page = opened(start, lang)
    page.evaluate("l => { for (const k in CATALOG[l]) CATALOG[l][k] = CATALOG[l][k].split('|').map(s => '⟦' + s + '⟧').join('|'); applyStatic(); render(); }", lang)
    # names follow the marked catalogue, so a name looked up by its text is compared with the marked one
    data = sorted(data_strings(BASE), key=len, reverse=True)
    bad = {}
    for name, texts in screens(page):
        for text in texts:
            rest = text
            while True:
                cut = re.sub(r"⟦[^⟦⟧]*⟧", " ", rest)
                if cut == rest:
                    break
                rest = cut
            rest = re.sub(r"⟦[^⟦⟧]*…$", " ", rest)   # a label cut short to fit its drawing
            for d in data:
                rest = rest.replace(d, " ")
            rest = re.sub(r"\b(?:bn|tn|Md|pp|pts|MAX|e\.g|[mM])\b", " ", rest)
            rest = re.sub(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|janv|févr|mars|avr|mai|juin|juil|août|sept|oct|nov|déc)\b", " ", rest)
            rest = re.sub(r"\b(?:%s)\b" % "|".join(("No", "One", "Two", "Three", "Four", "Five", "Six", "Aucune?", "Une?", "Deux", "Trois", "Quatre", "Cinq")), " ", rest)
            if re.search(r"[^\W\d_]{2,}", rest):
                bad.setdefault(name, []).append(text)
    assert bad == {}


# ---------- one language per screen ----------

def words(texts):
    return {w.lower() for t in texts for w in WORD.findall(re.sub(r"\{\w+\}", " ", t))}


@pytest.mark.parametrize("lang, other", [("fr", EN), ("en", FR)])
def test_the_other_language_never_appears(start, lang, other):  # noqa: F811
    mine = FR if lang == "fr" else EN
    foreign = {w for w in words(other.values()) - words(mine.values()) if len(w) > 2} - words(data_strings(BASE))
    page = opened(start, lang)
    found = {}
    for name, texts in screens(page):
        hits = words(texts) & foreign
        if hits:
            found[name] = sorted(hits)
    assert found == {}


@pytest.mark.parametrize("lang, other", [("fr", EN), ("en", FR)])
def test_setup_screen_is_in_one_language(browser, tmp_path, lang, other):  # noqa: F811
    import threading

    from cio_agent.server import make_server
    server = make_server(0, tmp_path / "ws", provider=FakeProvider())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(f"http://127.0.0.1:{server.server_address[1]}/?notour")
    page.wait_for_selector(".su")
    page.click(f"[data-lang={lang}]")
    mine = FR if lang == "fr" else EN
    foreign = {w for w in words(other.values()) - words(mine.values()) if len(w) > 2} - {"cash", "usd", "high", "medium", "low"}
    assert words(page.evaluate(NODES)) & foreign == set()
    assert page.evaluate("document.documentElement.lang") == lang
    ctx.close()
    server.shutdown()


# ---------- words never used ----------

NEVER = ["exception", "exceptions", "item", "items", "issue", "issues", "alert", "alerts", "exception register", "review item", "decision proposed", "approval", "violation",
         "warning", "warnings", "ok", "compliant", "rating", "severity", "severity pending", "minimum cash", "stress test", "ic briefing", "ic memo", "not approved", "data quality",
         "evidence", "ai-drafted", "ai summary", "drafted by ai"]
# Texts of the standard itself (sections 2 and 6) that use one of these words.
ALLOWED = [re.compile(x) for x in (r"compliance items? (?:is|are) rated high", r"compliance item, (?:high|medium|low|critical|\{materiality\}) materiality", r"no compliance item rated high", r"approval state")]


def never_used(text):
    t = text.lower()
    for a in ALLOWED:
        t = a.sub(" ", t)
    return [w for w in NEVER if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", t)]


def test_words_never_used_are_in_no_catalogue_text():
    assert {k: never_used(v) for k, v in EN.items() if never_used(v)} == {}


def test_words_never_used_appear_on_no_screen(start):  # noqa: F811
    page = opened(start, "en")
    found = {}
    for name, texts in screens(page):
        for t in texts:
            if never_used(t):
                found.setdefault(name, []).append(t)
            if name in MAIN + ["finding", "decision"] and re.search(r"\bruns?\b", t.lower()):
                found.setdefault(name, []).append(t)
    assert found == {}


@pytest.mark.parametrize("catalog", [EN, FR])
def test_no_mechanical_plural_exclamation_or_commentary(catalog):
    for k, v in catalog.items():
        assert not re.search(r"\w\((?:s|es|e|x)\)", v) and "!" not in v, (k, v)


# ---------- figures ----------

FIGURE = re.compile(r"\d[\d., ]*\s*(?:%|pp\b|pts\b|bn\b|tn\b|Md\b|[mM]\b|USD|XAF)|\d{4}-\d{2}-\d{2}|\b\d{1,2}\s(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|janv|févr|mars|avr|mai|juin|juil|août|sept|oct|nov|déc)\b|\d{2}/\d{2}/\d{4}|\bUTC\b|[+-]\d{2}:\d{2}")


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_every_figure_goes_through_the_formatter(start, lang):  # noqa: F811
    """The formatter's output is marked at run time; any other amount, percentage or date on a main screen is an error."""
    page = opened(start, lang)
    page.evaluate("""() => { for (const k of Object.keys(FMT)) { const f = FMT[k]; FMT[k] = k === 'column' ? (...a) => { const c = f(...a), g = c.cell; return { header: '⟪' + c.header + '⟫', cell: (...b) => '⟪' + g(...b) + '⟫' }; } : (...a) => '⟪' + f(...a) + '⟫'; } render(); }""")
    bad = {}
    for name, texts in screens(page, details=False):
        if name in ("checks", "runs", "system"):   # Details: ISO dates and UTC belong there
            continue
        for text in texts:
            rest = text
            while True:
                cut = re.sub(r"⟪[^⟪⟫]*⟫", " ", rest)
                if cut == rest:
                    break
                rest = cut
            if FIGURE.search(rest) and not re.search(r"5 MB|5 Mo|100 %|\+50 %", rest):
                bad.setdefault(name, []).append(text)
    assert bad == {}


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_iso_dates_utc_and_offsets_are_only_in_details(start, lang):  # noqa: F811
    page = opened(start, lang)
    for name, texts in screens(page, details=False):
        if name not in ("checks", "runs", "system"):
            assert not [t for t in texts if re.search(r"\d{4}-\d{2}-\d{2}|\bUTC\b|[+-]\d{2}:\d{2}", t)], name
    page.evaluate("detailsOpen()")
    page.wait_for_timeout(350)
    assert re.search(r"\d{4}-\d{2}-\d{2}T", page.inner_text("#details"))


def test_minus_sign_is_the_true_one_and_zero_has_no_unit_on_the_chart(start):  # noqa: F811
    page = opened(start, "en")
    texts = page.evaluate("goto('overview'), [...document.querySelectorAll('#page *')].filter(e => !e.children.length && !e.closest('.mono')).map(e => e.textContent.trim())")
    assert any("−" in t for t in texts) and not [t for t in texts if re.match(r"-\d", t)]
    assert "0" in page.evaluate("[...document.querySelectorAll('.lc-ax')].map(e => e.textContent)")


# ---------- client data ----------

@pytest.mark.parametrize("lang, label", [("en", "from file"), ("fr", "d’après le fichier")])
def test_client_texts_are_quoted_in_labelled_fields(start, lang, label):  # noqa: F811
    page = opened(start, lang)
    for e in BASE["exceptions"]:
        if e["category"] not in ("Compliance", "Manager Oversight"):
            continue
        page.evaluate("id => goto('exceptions', id)", e["id"])
        quotes = page.evaluate("[...document.querySelectorAll('#exc-detail .quotes > div')].map(d => [d.querySelector('.k').textContent, d.querySelector('.v').textContent])")
        assert any(e["risk"] in v and v.startswith("“" if lang == "en" else "«") for _, v in quotes) and any(label in k.lower() for k, _ in quotes), quotes
        heading = page.inner_text("#exc-detail h2")
        assert e["risk"] not in heading and e["title"] not in heading
        assert not [t for t in page.evaluate("[...document.querySelectorAll('#exc-detail .prose')].map(p => p.textContent)") if e["risk"] in t]


# ---------- limits said once ----------

@pytest.mark.parametrize("lang, sentence", [("en", "Decision support. Figures come from your files; the system records decisions and executes nothing."),
                                            ("fr", "Aide à la décision. Les chiffres proviennent de vos fichiers ; le système enregistre les décisions et n’exécute rien.")])
def test_the_limits_are_in_the_footer_of_every_screen_and_nowhere_else(start, lang, sentence):  # noqa: F811
    page = opened(start, lang)
    for route in ROUTES:
        page.evaluate("r => goto(r)", route)
        assert page.inner_text(".foot").strip() == sentence
        text = page.inner_text("body")
        assert text.count(sentence) == 1
        assert not re.search(r"not approved|not independently|never executes|nothing here|never sends|no trade|no formal", text, re.I), route
    page.evaluate("goto('briefing')")
    assert page.locator("#limits li").count() >= 7 and page.locator("#doc h2").last.inner_text().endswith(EN["brief.s8"] if lang == "en" else FR["brief.s8"])


def test_sample_data_and_failed_checks_stay_visible(start):  # noqa: F811
    page = opened(start, "fr", query="?sample&notour")
    for route in MAIN:
        page.evaluate("r => goto(r)", route)
        assert "Données d’exemple" in page.inner_text(".ws") and "Données d’exemple" in page.inner_text("#page")
    page.evaluate("DB.inputs[0].sha256Verified = false; render()")
    assert "Contrôles échoués" in page.inner_text(".ws")


# ---------- rewrites of section 6 ----------

REWRITES = {
    "en": ["Position against policy, decisions required, data checks.", "Committee decision required", "Data checks", "Findings register", "Committee briefing", "Use ↑ ↓ to move, / to search.",
           "Validate the forecast and prepare funding options.", "Assign an owner and a remediation plan.", "Recorded decisions cannot be edited; a correction is a new decision.", "Decisions requested: {n}",
           "Policy breaches to review: {names}.", "Allocation: {a}, {b}", "Added by the user", "Analyst summary — off", "Nothing is sent until you enable it.", "Confirm data checks", "{a} of {b} files match their fingerprint.",
           "Cash below floor on {date}", "Drafted from fixed sentences; every figure checked against the review."],
    "fr": ["Position face à la politique, décisions attendues, contrôles des données.", "Décision du comité requise", "Contrôles des données", "Registre des constats", "Note au comité", "↑ ↓ pour naviguer, / pour chercher.",
           "Valider la prévision et préparer des options de financement.", "Désigner un responsable et un plan de correction.", "Une décision enregistrée ne se modifie pas ; une correction est une nouvelle décision.", "Décisions demandées : {n}",
           "Dépassements à examiner : {names}.", "Allocation : {a}, {b}", "Ajouté par l’utilisateur", "Synthèse de l’Analyste — désactivée", "Rien n’est envoyé tant que vous ne l’activez pas.", "Confirmer les contrôles",
           "{a} fichiers sur {b} correspondent à leur empreinte.", "Trésorerie sous le plancher le {date}", "Rédigé à partir de phrases fixes ; chaque chiffre est vérifié dans la revue."]}


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_rewrites_are_in_the_catalogue(lang):
    values = set(catalogue(lang).values())
    assert [x for x in REWRITES[lang] if x not in values] == []


def test_overview_in_the_words_of_the_standard(start):  # noqa: F811
    page = opened(start, "en")
    text = page.inner_text("#page").replace(" ", " ")
    for words_ in ("Cash falls below the 5.00 m USD floor from 17 Nov.", "One compliance item is rated high.", "Decisions expected", "Record 4 decisions", "6 of 6 data checks passed", "Committee · 17 Nov 2026"):
        assert words_ in text, words_


# ---------- selector, review and engine ----------

def test_selector_is_remembered_and_changes_no_figure(start):  # noqa: F811
    page = start()
    figures = page.evaluate("[DB.policy.map(p => p.current), DB.liquidity.map(l => l.projectedCash)]")
    page.click("[data-lang=fr]")
    assert page.evaluate("[document.documentElement.lang, localStorage.getItem('cio.lang')]") == ["fr", '"fr"']
    page.reload()
    page.wait_for_selector("#prep")
    assert "Vue d’ensemble" in page.inner_text("#page") and page.get_attribute("[data-lang=fr]", "aria-pressed") == "true"
    assert page.evaluate("[DB.policy.map(p => p.current), DB.liquidity.map(l => l.projectedCash)]") == figures
    page.click("[data-lang=en]")
    assert "Overview" in page.inner_text("#page")


def test_selector_is_reachable_on_a_phone(start):  # noqa: F811
    page = start(width=390, height=844)
    box = page.locator("[data-lang=fr]").bounding_box()
    assert box and box["x"] + box["width"] <= 390 and page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("[data-lang=fr]")
    assert page.evaluate("LANG") == "fr"


SETTINGS = {"institution": "Fondation", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13", "data_cutoff": "2026-11-13T17:00:00+01:00",
            "committee_date": "2026-11-17", "currency": "XAF", "liquidity_floor": 5_000_000,
            "source_dates": declared("2026-11-13")}


@pytest.mark.parametrize("lang, other", [("en", FR), ("fr", EN)])
def test_engine_briefing_is_in_the_language_of_the_review(tmp_path, lang, other):
    files = {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}
    status, body = run_engine({**SETTINGS, "language": lang, "place": "Douala"}, files, tmp_path / "ws")
    assert status == 200 and body["run"]["reporting"]["language"] == lang and body["run"]["reporting"]["place"] == "Douala"
    text = re.sub(r"“[^”]*”|«[^»]*»|`[^`]*`", " ", body["briefing"])
    mine = FR if lang == "fr" else EN
    foreign = {w for w in words(other.values()) - words(mine.values()) if len(w) > 2} - words(data_strings(body["run"])) - words(["Credit Fund Alpha"])
    assert words([text]) & foreign == set()
    assert not re.search(r"\d{4}-\d{2}-\d{2}|[+-]\d{2}:\d{2}|\bUTC\b|\w\(e?s\)", text) and "17:00 (Douala)" in text
    assert (mine["brief.s8"]) in text and text.count(mine["limits.performance"]) == 1
    if lang == "en":
        assert never_used(text) == []
    saved = (tmp_path / "ws" / "reviews" / body["run"]["reporting"]["runId"] / "briefing.md").read_text(encoding="utf-8")
    assert saved == body["briefing"]


@pytest.mark.parametrize("language", ["de", "EN ", 3])
def test_unknown_language_is_refused(tmp_path, language):
    from cio_agent.server import RequestError
    with pytest.raises(RequestError):
        run_engine({**SETTINGS, "language": language}, {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}, tmp_path)


def test_no_place_is_invented(tmp_path):
    _, body = run_engine(SETTINGS, {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}, tmp_path / "ws")
    assert "17:00\n" in body["briefing"].replace("**", "") and "place" not in body["run"]["reporting"]


def test_a_review_made_before_this_version_still_opens(start):  # noqa: F811
    old = json.loads(json.dumps(BASE))
    for k in ("language", "place"):
        old["reporting"].pop(k, None)
    page = opened(start, "fr")
    page.evaluate("r => { DB = r; resetState(); goto('overview'); }", old)
    assert "Décision du comité requise" in page.inner_text("#page")


# ---------- Control and Analyst in both languages ----------

def test_every_fixed_sentence_passes_the_control_in_both_languages(tmp_path):
    from cio_agent import analyst
    from cio_agent.control import control_text
    from cio_agent.overview_summary import overview_headline
    review = save(tmp_path, json.loads(json.dumps(BASE)))
    config = analyst.load_config()
    for lang in ("en", "fr"):
        p = analyst.payload(BASE, {"kind": "summary"}, config, lang)
        assert p.candidates
        for c in p.candidates:
            r = control_text(c.text, review, "editorial-test", lang=lang)
            assert r.accepted and not (lang == "en" and never_used(re.sub("“[^”]*”", "", r.text))), (c.template, r.violations)
        assert control_text(overview_headline(BASE, lang), review, "editorial-test", lang=lang).accepted
    assert analyst.payload(BASE, {"kind": "summary"}, config, "en").user == analyst.payload(BASE, {"kind": "summary"}, config, "fr").user


@pytest.mark.parametrize("text", ["Trois classes hors fourchette", "Nous recommandons de vendre", "Valider la prévision", "Three classes", "We recommend selling", "The forecast is approved"])
def test_the_control_refuses_the_same_wording_in_both_languages(tmp_path, text):
    from cio_agent.control import control_text
    review = save(tmp_path, json.loads(json.dumps(BASE)))
    assert not any(control_text(text, review, "editorial-test", lang=lang).accepted for lang in ("en", "fr"))


def test_control_refuses_an_unknown_language(tmp_path):
    from cio_agent.control import ControlUnavailable, control_text
    with pytest.raises(ControlUnavailable):
        control_text("Text", save(tmp_path, json.loads(json.dumps(BASE))), "editorial-test", lang="de")


# ---------- seen on a real review: cash floor and committee date ----------

def test_cash_floor_is_typed_with_its_unit_and_an_odd_one_is_confirmed(browser, tmp_path):  # noqa: F811
    """A floor of 9 typed for a portfolio of 30 bn was taken as 9 units: the unit is now chosen, said in full, and checked."""
    import threading

    from cio_agent.server import make_server
    server = make_server(0, tmp_path / "ws", provider=FakeProvider())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
    page.goto(f"http://127.0.0.1:{server.server_address[1]}/?notour")
    page.wait_for_selector(".su")
    portfolio = "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\nCash,3000000000,0,0,2026-11-20\nBonds,27000000000,0,0,2026-11-20\n"
    page.evaluate("t => setupAddFiles([new File([t], 'portfolio.csv')])", portfolio)
    page.fill("[name=institution]", "Fondation")
    page.select_option("[name=currency]", "EUR")
    assert page.input_value("[name=floor_unit]") == "1"   # by default the full amount, as before units existed
    page.fill("[name=liquidity_floor]", "9")
    line = page.inner_text("#su-floor").replace(" ", " ")
    assert "9 EUR" in line and "30.0 bn EUR" in line and "0.1 %" in line and "In EUR" in line and page.locator("[name=floor_ok]").count() == 1
    assert page.evaluate("floorOdd()") and "Confirm the cash floor." in page.inner_text(".su-run")
    page.select_option("[name=floor_unit]", "1000000000")
    assert page.evaluate("[floorOdd(), floorAmount()]") == [False, 9e9] and "9.00 bn EUR" in page.inner_text("#su-floor").replace(" ", " ")
    page.select_option("[name=floor_unit]", "1000000")
    assert page.evaluate("floorAmount()") == 9e6 and page.evaluate("floorOdd()")     # 9 m: below 0.1 % of 30 bn
    page.fill("[name=liquidity_floor]", "29")
    assert page.evaluate("floorOdd()")
    page.fill("[name=liquidity_floor]", "30")
    assert not page.evaluate("floorOdd()")                                            # 30 m: exactly 0.1 %
    page.fill("[name=liquidity_floor]", "9")
    page.select_option("[name=floor_unit]", "1")
    page.check("[name=floor_ok]")
    assert page.evaluate("[SETUP.s.floor_ok, floorOdd()]") == [True, True] and "Confirm the cash floor." not in page.inner_text(".su-run")
    page.fill("[name=liquidity_floor]", "8")
    assert page.evaluate("SETUP.s.floor_ok") is False   # a new amount is confirmed again
    page.context.close()
    server.shutdown()


def test_saved_floor_reopens_with_its_unit(tmp_path):
    files = {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}
    _, body = run_engine({**SETTINGS, "liquidity_floor": 9e9, "floor_unit": 1e9}, files, tmp_path / "ws")
    saved = json.loads((tmp_path / "ws" / "reviews" / body["run"]["reporting"]["runId"] / "settings.json").read_text(encoding="utf-8"))
    assert body["run"]["validationPolicy"]["liquidityFloor"] == 9e9 and saved["floor_unit"] == 1e9


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_committee_date_has_one_source_everywhere(start, tmp_path, lang):  # noqa: F811
    """The committee date is the setting of the review, on every screen and in the briefing; the data cutoff is never shown as it."""
    from cio_agent import formats as f
    files = {n: (ROOT / "data" / "sample" / n).read_text(encoding="utf-8") for n in CSV_FILES}
    settings = {**SETTINGS, "data_cutoff": "2026-11-25T00:00:00+03:00", "reporting_period_start": "2026-11-16", "reporting_period_end": "2026-11-20",
                "committee_date": "2026-11-28", "language": lang, "source_dates": declared("2026-11-20")}
    files = {n: v.replace("2026-11-17", "2026-11-27").replace("2026-11-13", "2026-11-20") for n, v in files.items()}
    status, body = run_engine(settings, files, tmp_path / "ws")
    assert status == 200, body
    run, brief = body["run"], body["briefing"].replace("**", "")
    assert run["reporting"]["committeeDate"] == "2026-11-28"
    committee = (EN if lang == "en" else FR)["ui.committee_of_date"].replace("{date}", f.day_year("2026-11-28", lang))
    assert committee in brief and f.day_year("2026-11-25", lang) not in brief.split("\n## ")[0].replace(
        (EN if lang == "en" else FR)["ui.data_cutoff_date"].replace("{date}", f"{f.day_year('2026-11-25', lang)}, 00:00"), "")
    page = opened(start, lang)
    page.evaluate("r => { DB = r; SOURCE = { kind: 'local', name: 'x' }; resetState(); goto('overview'); }", run)
    said = []
    for route in ("overview", "briefing"):
        page.evaluate("r => goto(r)", route)
        said += page.evaluate("[...document.querySelectorAll('#page *')].filter(e => !e.children.length).map(e => e.textContent)")
    committee_texts = [t.replace(" ", " ") for t in said if re.search(r"Committee ·|Comité ·", t)]
    assert committee_texts and all(committee.replace(" ", " ") in t for t in committee_texts), committee_texts


@pytest.mark.parametrize("unit, typed", [("1", "1500000000"), ("1000000", "1500"), ("1000000000", "1.5")])
@pytest.mark.parametrize("lang, said", [("en", "= 1.50 bn XAF"), ("fr", "= 1,50 Md XAF")])
def test_cash_floor_shows_its_converted_value_for_every_unit(browser, tmp_path, unit, typed, lang, said):  # noqa: F811
    """Full amount by default; whatever the unit, the value sent to the engine is shown in words next to the field."""
    import threading

    from cio_agent.server import make_server
    server = make_server(0, tmp_path / "ws", provider=FakeProvider())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
    page.goto(f"http://127.0.0.1:{server.server_address[1]}/?notour")
    page.wait_for_selector(".su")
    page.click(f"[data-lang={lang}]")
    assert page.input_value("[name=floor_unit]") == "1"
    page.select_option("[name=currency]", "XAF")
    page.select_option("[name=floor_unit]", unit)
    page.fill("[name=liquidity_floor]", typed)
    assert page.inner_text("[data-floor-said]").replace("\u00a0", " ").replace("\u202f", " ") == said
    assert page.evaluate("floorAmount()") == 1_500_000_000
    page.context.close()
    server.shutdown()


@pytest.mark.parametrize("lang, warn", [("en", "more than the whole portfolio"), ("fr", "plus que tout le portefeuille")])
@pytest.mark.parametrize("width", [390, 1280])
def test_a_cash_floor_above_the_portfolio_is_flagged_and_the_unit_comes_first(browser, tmp_path, lang, warn, width):  # noqa: F811
    """1,500,000,000 typed in millions is 1,500 tn: more than the portfolio, so it is said, and must be confirmed."""
    import threading

    from cio_agent.server import make_server
    server = make_server(0, tmp_path / "ws", provider=FakeProvider())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_context(viewport={"width": width, "height": 900}).new_page()
    page.goto(f"http://127.0.0.1:{server.server_address[1]}/?notour")
    page.wait_for_selector(".su")
    page.click(f"[data-lang={lang}]")
    unit, amount = page.locator("[name=floor_unit]").bounding_box(), page.locator("[name=liquidity_floor]").bounding_box()
    assert unit["y"] < amount["y"] - 1 or (abs(unit["y"] - amount["y"]) < 2 and unit["x"] < amount["x"])   # before or beside, never below
    portfolio = "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\nCash,3000000000,0,0,2026-11-20\nBonds,27000000000,0,0,2026-11-20\n"
    page.evaluate("t => setupAddFiles([new File([t], 'portfolio.csv')])", portfolio)
    page.fill("[name=institution]", "Fondation")
    page.select_option("[name=currency]", "XAF")
    page.select_option("[name=floor_unit]", "1000000")
    page.fill("[name=liquidity_floor]", "1500000000")
    said = page.inner_text("#su-floor").replace("\u00a0", " ").replace("\u202f", " ")
    assert warn in said and page.get_attribute("[data-floor-warn]", "data-floor-warn") == "big" and page.locator("[name=floor_ok]").count() == 1
    assert page.evaluate("[floorOdd(), floorAmount()]") == [True, 1.5e15]
    page.fill("[name=liquidity_floor]", "30000")
    assert not page.evaluate("floorOdd()")                     # exactly the portfolio: not above it
    page.fill("[name=liquidity_floor]", "30001")
    assert page.evaluate("floorCase()") == "big"
    page.context.close()
    server.shutdown()
