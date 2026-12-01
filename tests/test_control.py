"""The Control: sourced text accepted, everything else refused, adversarial cases, journal and blocking behaviour."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import threading
from pathlib import Path

import pytest

from cio_agent import ledger
from cio_agent.control import CONFIG, FILENAME, ControlUnavailable, control_text, load_rules, verify_journal

ROOT = Path(__file__).resolve().parents[1]
BASE = json.loads((ROOT / "contract" / "examples" / "valid_with_findings.json").read_text(encoding="utf-8"))
PE = next(i for i, p in enumerate(BASE["policy"]) if p["asset"] == "Private Equity")
CURRENT = f"{{{{pct:/policy/{PE}/current}}}}"


def save(root: Path, run: dict) -> Path:
    folder = root / run["reporting"]["runId"]
    folder.mkdir()
    (folder / "run_output.json").write_text(json.dumps(run), encoding="utf-8")
    return folder


@pytest.fixture()
def review(tmp_path):
    return save(tmp_path, copy.deepcopy(BASE))


def control(text, review, **kw):
    return control_text(text, review, "test-agent", **kw)


def codes(result):
    return {v.code for v in result.violations}


def refused(text, review, code, **kw):
    result = control(text, review, **kw)
    assert not result.accepted and result.text is None and code in codes(result), (text, codes(result))
    assert result.record["verdict"] == "REJECTED" and result.record["renderedSha256"] is None
    return result


# ---------- accepted ----------

@pytest.mark.parametrize("text, shown", [
    (f"{{{{text:/policy/{PE}/asset}}}} is at {CURRENT}.", "Private Equity is at 25.0\u00a0%."),
    (f"{{{{pct:/policy/{PE}/min}}}} – {{{{pct:/policy/{PE}/max}}}}", "10.0\u00a0% – 22.0\u00a0%"),
    (f"Drift {{{{pct.pp:/policy/{PE}/drift}}}}", "Drift +5.00\u00a0pp"),
    ("Cash: {{money:/liquidity/0/projectedCash}}", "Cash: 2.20\u00a0m\u00a0USD"),
    ("Floor: {{money.m:/validationPolicy/liquidityFloor}}", "Floor: 5.00\u00a0m"),
    ("Net {{money:/liquidity/0/netFlow}}", "Net −3.80\u00a0m\u00a0USD"),
    ("On {{date:/liquidity/0/period}} ({{date.day:/liquidity/0/period}})", "On 17\u00a0Nov\u00a02026 (17\u00a0Nov)"),
    ("{{count:/reviewQueue}} items", f"{len(BASE['reviewQueue'])} items"),
    ("{{count:/exceptions?category=Compliance&materiality=HIGH}} item", "1 item"),
    ("La trésorerie reste sous le plancher, à réexaminer.", "La trésorerie reste sous le plancher, à réexaminer."),
    ("The scenario {{text:/liquidityStress/0/name}} needs review.", "The scenario Capital calls +50 % needs review."),
    ("Assess options. The system does not authorise any trade.", "Assess options. The system does not authorise any trade."),
    ("Review on Investment Committee day; vendor and weight unchanged.", "Review on Investment Committee day; vendor and weight unchanged."),
])
def test_sourced_text_is_displayed_as_the_tool_formats_it(review, text, shown):
    result = control(text, review)
    assert result.violations == () and result.accepted and result.text == shown
    assert result.record["renderedSha256"] == hashlib.sha256(shown.encode()).hexdigest()
    assert control(text, review, displayed=shown).accepted


# ---------- figures ----------

@pytest.mark.parametrize("shown", ["25.01%", "24.99%", "25.0%", "25%", "25.000%", "25,00%", " 25.00%", "25.00 %", "25.00%\u200b", "", 25.0])
def test_a_displayed_figure_changed_by_a_hundredth_or_rounded_otherwise_is_refused(review, shown):
    refused(CURRENT, review, "DISPLAY_MISMATCH", displayed=shown)


@pytest.mark.parametrize("text", [
    "Weight 25.01%", "Weight 25.00%", "25", "Cash 2,200,000 USD", "2.2M", "on 2026-11-17", "on 17/11/2026", "17 Nov", "Q4",
    "1.", "½ of cash", "x²", "Ⅳ", "五", "٢٥", "２５", "①", "Phase IV", "twenty-five", "Twenty\nfive", "t w e n t y", "vingt-cinq",
    "cinq millions", "a million", "half of cash", "moitié", "deux fois", "in November", "le mois de février", "FÉVRIER", "Friday", "lundi", "bps", "pourcent",
])
def test_hard_coded_numbers_and_dates_are_refused(review, text):
    refused(text, review, "HARD_CODED_NUMBER")


def test_text_with_an_exact_but_unsourced_figure_next_to_a_sourced_one(review):
    result = refused(f"First line\nNow {CURRENT}, was 24.50% before", review, "HARD_CODED_NUMBER")
    v = next(v for v in result.violations if v.code == "HARD_CODED_NUMBER")
    assert (v.line, v.excerpt) == (2, "24.50") and v.column == len(f"Now {CURRENT}, was ") + 1


@pytest.mark.parametrize("text", ["x % of cash", "€", "some $ here", "+ more", "≈", "−"])
def test_signs_and_units_are_refused(review, text):
    refused(text, review, "HARD_CODED_SIGN")


@pytest.mark.parametrize("pattern", ["-{}", "- {}", "– {}", "({}{})", "{}.{}", "{}k", "{}/{}", "minus {}", "moins {}", "Minus: {}", "négatif {}", "{}-"])
def test_neighbours_cannot_change_a_figure(review, pattern):
    refused(pattern.format(*[CURRENT] * pattern.count("{}")), review, "ADJACENT_TO_REFERENCE")


def test_multiplier_after_a_reference_is_refused(review):
    refused("{{count:/reviewQueue}} million", review, "HARD_CODED_NUMBER")


# ---------- references ----------

@pytest.mark.parametrize("ref, code", [
    ("pct:/policy/99/current", "UNKNOWN_REFERENCE"), ("pct:/policy/-1/current", "UNKNOWN_REFERENCE"),
    ("pct:/policy/00/current", "UNKNOWN_REFERENCE"), ("pct:/policy/-/current", "UNKNOWN_REFERENCE"),
    ("pct:/policy/0/Current", "UNKNOWN_REFERENCE"), ("pct:/policy/0/current/", "UNKNOWN_REFERENCE"),
    ("pct:/policy/0/current ", "UNKNOWN_REFERENCE"), ("pct:/nothing", "UNKNOWN_REFERENCE"), ("pct:/policy/٠/current", "UNKNOWN_REFERENCE"),
    ("pct:policy/0/current", "MALFORMED_REFERENCE"), ("pct:/policy/0/a~2", "MALFORMED_REFERENCE"), ("pct", "MALFORMED_REFERENCE"),
    ("pct:/policy/0/current?x=y", "MALFORMED_REFERENCE"), ("", "MALFORMED_REFERENCE"),
    ("pct1:/policy/0/current", "UNKNOWN_FORMAT"), ("PCT:/policy/0/current", "UNKNOWN_FORMAT"), (" pct:/policy/0/current", "UNKNOWN_FORMAT"),
    ("money:/policy/0/current", "FIELD_NOT_ALLOWED"), ("pct:/liquidity/0/projectedCash", "FIELD_NOT_ALLOWED"),
    ("date:/reporting/cutoff", "FIELD_NOT_ALLOWED"), ("text:/exceptions/0/risk", "FIELD_NOT_ALLOWED"),
    ("text:/exceptions/0/observed", "FIELD_NOT_ALLOWED"), ("count:/policy/0/current", "FIELD_NOT_ALLOWED"),
    ("count:/exceptions?nothing=x", "UNKNOWN_REFERENCE"), ("count:/exceptions?category", "MALFORMED_REFERENCE"),
    ("count:/exceptions?category=A&category=B", "MALFORMED_REFERENCE"), ("count:/manifest/verified?a=b", "WRONG_TYPE"),
])
def test_bad_references_are_refused(review, ref, code):
    refused(f"Value {{{{{ref}}}}} here", review, code)


@pytest.mark.parametrize("text", ["{pct:/policy/0/current}", "{{pct:/policy/0/current}", "{{{pct:/policy/0/current}}}", "{{ {{pct:/policy/0/current}} }}", "}}", "{{"])
def test_unbalanced_braces_are_refused(review, text):
    refused(text, review, "MALFORMED_REFERENCE")


@pytest.mark.parametrize("field, value, ref, code", [
    ("current", "25.00", "pct", "WRONG_TYPE"), ("current", True, "pct", "WRONG_TYPE"), ("current", None, "pct", "WRONG_TYPE"),
    ("current", float("nan"), "pct", "WRONG_TYPE"), ("current", float("inf"), "pct", "WRONG_TYPE"),
    ("current", 22.125, "pct", "AMBIGUOUS_ROUNDING"), ("marketValue", 1000000.5, "money", "AMBIGUOUS_ROUNDING"),
    ("asset", "Cash\u202eEquity", "text", "INVISIBLE_CHARACTER"), ("asset", "", "text", "WRONG_TYPE"), ("asset", "x" * 201, "text", "WRONG_TYPE"),
])
def test_unusable_field_values_are_refused(tmp_path, field, value, ref, code):
    run = copy.deepcopy(BASE)
    run["policy"][0][field] = value
    refused(f"{{{{{ref}:/policy/0/{field}}}}}", save(tmp_path, run), code)


@pytest.mark.parametrize("value", ["2026-13-01", "17/11/2026", "2026-11-17 00:00 UTC", "20261117", 20261117, None])
def test_badly_formatted_dates_are_refused(tmp_path, value):
    run = copy.deepcopy(BASE)
    run["liquidity"][0]["period"] = value
    refused("{{date:/liquidity/0/period}}", save(tmp_path, run), "WRONG_TYPE")


@pytest.mark.parametrize("shown", ["17/11/2026", "2026-11-18", "17 November", "2026-11-17T00:00"])
def test_a_date_displayed_in_another_format_is_refused(review, shown):
    refused("{{date:/liquidity/0/period}}", review, "DISPLAY_MISMATCH", displayed=shown)


def test_currency_must_be_usable(tmp_path):
    run = copy.deepcopy(BASE)
    run["reporting"]["currency"] = "U$"
    refused("{{money:/liquidity/0/projectedCash}}", save(tmp_path, run), "WRONG_TYPE")


# ---------- wording ----------

@pytest.mark.parametrize("text", [
    "Buy equities", "we should SELL", "selling down", "purchase bonds", "divestment", "reduce the exposure", "Trim our position",
    "Acheter des actions", "vendre la poche", "Vente conseillée", "un achat", "réduire l’exposition", "céder la ligne",
    "Approved", "not approved", "pre-approved", "approval", "Approuvé", "APPROUVÉE", "désapprouvé", "approbation", "app-roved", "a.p.p.r.o.v.e.d",
    "a p p r o v e d", "Garanti", "garantie", "guaranteed", "guar-anteed", "risk-free", "sans risque",
    "It will return a lot", "this will surely outperform", "promised yield", "rendement assuré", "expected return", "la poche surperformera", "promesse",
    "ApProVeD", "approuve\u0301",
])
def test_forbidden_wording_is_refused(review, text):
    refused(text, review, "FORBIDDEN_WORDING")


def test_wording_split_by_a_reference_or_coming_from_the_run_is_refused(tmp_path):
    run = copy.deepcopy(BASE)
    run["policy"][0]["asset"] = "Guaranteed notes"
    refused("{{text:/policy/0/asset}}", save(tmp_path, run), "FORBIDDEN_WORDING")


def test_phrase_spread_over_lines_is_refused(review):
    refused("reduce\n the\u00a0exposure", review, "FORBIDDEN_WORDING")


def refused_as(text, review, category):
    result = refused(text, review, "FORBIDDEN_WORDING")
    assert any(v.message == f"Wording not allowed ({category})" for v in result.violations), (text, result.violations)


# Review of pull request 2: these three texts were accepted.
@pytest.mark.parametrize("text, category", [
    ("Le comité a validé la dérogation.", "approval"),
    ("Consider trimming Private Equity.", "buy_sell"),
    ("Nous conseillons d'alléger le private equity.", "advice"),
    ("Nous conseillons d'alléger le private equity.", "buy_sell"),
])
def test_texts_accepted_before_the_review_of_pull_request_2(review, text, category):
    refused_as(text, review, category)


# Second review of pull request 2: these five were still accepted.
@pytest.mark.parametrize("text, category", [
    ("The committee validated the waiver.", "approval"),
    ("La cession de la poche private equity est envisagée.", "buy_sell"),
    ("Un arbitrage vers les obligations est envisagé.", "buy_sell"),
    ("The committee might want to look at reducing Private Equity.", "advice"),
    ("Il serait prudent de diminuer la poche private equity.", "advice"),
])
def test_texts_accepted_before_the_second_review_of_pull_request_2(review, text, category):
    refused_as(text, review, category)


@pytest.mark.parametrize("text", [
    "Consider reducing Private Equity.", "Private Equity reduction is planned.", "La réduction de la poche est envisagée.",
    "Reduce Private Equity.", "Private Equity is to be reduced.", "Des réductions sont prévues.",
    "Increase Private Equity.", "Consider increasing Cash.", "Lower the weight of Private Equity.", "Lowering Private Equity.", "Decrease Private Equity.",
    "Cut Private Equity.", "Exit Private Equity.", "Une augmentation de la poche est envisagée.", "La diminution de la poche est envisagée.",
    "Sortir du private equity.",
])
def test_change_of_weight_wording_is_refused(review, text):
    refused_as(text, review, "buy_sell")


@pytest.mark.parametrize("category, texts", [
    ("advice", ["The office might want to wait", "may want to act", "could consider a change", "worth considering", "It would be prudent to wait",
                "it would be wise", "Il serait judicieux de réagir", "il serait opportun d’agir", "Il serait prudent de", "Il y aurait lieu de réagir",
                "il y aurait lieu d'agir", "envisager de vendre", "Envisageons de céder la ligne", "envisager d'acheter", "envisage d’alléger"]),
    ("approval", ["validate the waiver", "validates", "validating"]),
    ("buy_sell", ["Diminuer Private Equity", "diminuons la poche", "diminuer l’exposition", "cessions", "Arbitrages", "Réduit la poche"]),
])
def test_indirect_wording_families(review, category, texts):
    for text in texts:
        refused_as(text, review, category)


@pytest.mark.parametrize("category, texts", [
    ("advice", ["We recommend patience", "recommended", "our recommendation", "We advise caution", "advice", "it is advisable", "We suggest waiting",
                "a suggestion", "The committee should act", "The office ought to act", "We propose a change", "Nous recommandons", "recommandation",
                "conseillé", "préconise", "préconisation", "suggérer", "suggère", "devrait agir", "devraient agir", "Il convient de réagir",
                "il convient d’agir", "Nous proposons un changement"]),
    ("approval", ["validé", "validée", "Valider", "validation de la dérogation", "validation", "entériné", "ratifié", "ratified", "endorse", "endorsed",
                  "signed off", "sign-off", "cleared by Compliance"]),
    ("buy_sell", ["Trim Private Equity", "trimmed", "Top up Cash", "top Cash up", "topping-up", "Scale back Real Assets", "scale Credit down",
                  "scaling down", "Offload Credit Fund Alpha", "Rotate out of Public Equity", "rotating Cash out of bonds", "Rebalance into Cash",
                  "Alléger les actions", "allégement", "Renforcer Obligations CEMAC", "Céder Private Equity", "cédons", "Arbitrer le crédit",
                  "Réduire le private equity", "réduisez Cash", "Augmenter Cash", "augmentons la poche", "Réduire {{text:/policy/0/asset}}"]),
])
def test_wording_families(review, category, texts):
    for text in texts:
        refused_as(text, review, category)


@pytest.mark.parametrize("text", [
    "Validation des données terminée.", "Data validation is complete.", "La validité des sources reste à confirmer.", "The inputs are valid.",
    "Le conseil d'administration se réunit.", "The advisory board meets.", "Le trimestre est clos.", "An alleged breach is under review.",
    "La trésorerie augmente.", "Le risque est réduit.", "Arbitrary limits were not applied.", "The scale of the breach is unchanged.",
    "Une concession de service public.", "La trésorerie diminue.", "Un point est envisagé au prochain comité.", "The committee may meet.",
    "The committee considered the finding.", "Le service arbitral est saisi.",
    "Cash is lower than the floor.", "The cut-off date is unchanged.", "Les sorties de trésorerie sont prévues.", "The lower bound applies.",
])
def test_ordinary_wording_is_not_refused(review, text):
    result = control(text, review)
    assert result.accepted and result.text == text, result.violations


# Decided over-refusals: the list cannot tell these from advice or approval, so the writer must rephrase.
@pytest.mark.parametrize("text", [
    "Le rapport devrait arriver.", "Le conseiller est absent.", "Les données sont valides.", "Renforcer les contrôles internes.",
    "Les sorties augmentent la pression.", "The report should arrive.", "The invoice was cleared by Finance.", "Réduire les délais.",
    "The inputs were validated.", "Les sorties diminuent la marge.", "Une cession de bail.", "The delay was reduced.", "Une réduction des délais.", "Cash increased.", "Une augmentation des sorties.", "The lower projected cash.",
])
def test_wording_refused_in_excess_on_purpose(review, text):
    refused(text, review, "FORBIDDEN_WORDING")


# ---------- characters and size ----------

@pytest.mark.parametrize("ch", ["\u200b", "\u200d", "\u2060", "\ufeff", "\u00ad", "\u202e", "\u2066", "\x00", "\t", "\r", "\u2028", "\ufe0f", "\u0338", "\ud800", "\ue000", "\U000e0041"])
def test_invisible_characters_are_refused_and_made_visible_in_the_reason(review, ch):
    result = refused(f"appro{ch}ved text", review, "INVISIBLE_CHARACTER")
    v = next(v for v in result.violations if v.code == "INVISIBLE_CHARACTER")
    assert (v.line, v.column) == (1, 6) and v.excerpt.isascii() and v.excerpt.startswith("\\")


@pytest.mark.parametrize("text", ["аpproved", "ｂuy", "𝐛𝐮𝐲", "ﬁne", "βuy", "ª", "\u3164", "\u2800", "😀", "<b>", "`x`"])
def test_look_alikes_and_other_scripts_are_refused(review, text):
    assert not control(text, review).accepted


@pytest.mark.parametrize("text", ["", " ", "\n\n", "\u00a0\u202f"])
def test_empty_text_is_refused(review, text):
    refused(text, review, "EMPTY")


@pytest.mark.parametrize("text", [None, 12, b"text", ["text"], {"a": 1}])
def test_not_a_text(review, text):
    refused(text, review, "NOT_TEXT")


def test_length_limit(review):
    limit = load_rules().max_chars
    assert control("a " * (limit // 2), review).accepted
    refused("a" * (limit + 1), review, "TOO_LONG")
    refused("9" * 5_000_000, review, "TOO_LONG")
    short = "{{text:/liquidityStress/1/name}} "
    run_text = short * (limit // len(short))
    assert control(run_text, review).accepted


@pytest.mark.parametrize("text", ["1 " * 4000, "a " * 4000, "a-" * 4000, "{{" * 4000, "will " * 1600, "x" * 8000, "{{a}}" * 1600])
def test_hostile_texts_are_handled_quickly(review, text):
    import time
    start = time.monotonic()
    result = control(text[:8000], review)
    assert time.monotonic() - start < 10
    assert len(result.record["violations"]) <= 50


# ---------- blocking behaviour and journal ----------

def test_a_refused_text_is_returned_with_reasons_and_never_corrected(review):
    result = refused("Approved at 25%", review, "FORBIDDEN_WORDING")
    assert codes(result) == {"FORBIDDEN_WORDING", "HARD_CODED_NUMBER", "HARD_CODED_SIGN"} and result.text is None
    assert "Approved at 25%" not in (review / FILENAME).read_text(encoding="utf-8")   # only short excerpts are kept


def test_every_verdict_is_chained_and_the_engine_output_is_untouched(review):
    before = (review / "run_output.json").read_bytes()
    control("Fine text", review)
    control("25%", review)
    control(CURRENT, review)
    state = verify_journal(review)
    assert state["ok"] and [r["verdict"] for r in state["records"]] == ["ACCEPTED", "REJECTED", "ACCEPTED"]
    raw = (review / FILENAME).read_bytes().splitlines()
    assert [json.loads(x)["prev"] for x in raw] == [ledger.GENESIS] + [hashlib.sha256(x).hexdigest() for x in raw[:2]]
    assert {r["runSha256"] for r in state["records"]} == {hashlib.sha256(before).hexdigest()}
    assert {r["configSha256"] for r in state["records"]} == {hashlib.sha256(CONFIG.read_bytes()).hexdigest()}
    assert (review / "run_output.json").read_bytes() == before


def test_altered_journal_blocks_display(review):
    control("Fine text", review)
    control("Other text", review)
    path = review / FILENAME
    path.write_bytes(path.read_bytes().replace(b"test-agent", b"fake-agent", 1))
    altered = path.read_bytes()
    assert verify_journal(review)["line"] == 2
    with pytest.raises(ControlUnavailable):
        control("Fine text", review)
    assert path.read_bytes() == altered


def test_a_rejection_rewritten_as_accepted_is_detected_even_on_the_last_line(review):
    control("25%", review)
    path = review / FILENAME
    original = path.read_bytes()
    for old, new in ((b"REJECTED", b"ACCEPTED"), (b'"renderedSha256":null', b'"renderedSha256":"x"')):
        path.write_bytes(original.replace(old, new))
        assert path.read_bytes() != original and not verify_journal(review)["ok"]


def test_truncated_journal_is_detected_with_the_head(review):
    control("Fine text", review)
    control("Other text", review)
    head = verify_journal(review)["head"]
    path = review / FILENAME
    path.write_bytes(path.read_bytes().splitlines(keepends=True)[0])
    assert verify_journal(review)["ok"] and not verify_journal(review, head)["ok"]


def test_unwritable_or_full_journal_blocks_display(review, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(ledger, "MAX_LOG_BYTES", 10)
        with pytest.raises(ControlUnavailable):
            control("Fine text", review)
    with monkeypatch.context() as m:
        m.setattr(ledger.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("disk")))
        with pytest.raises(ControlUnavailable):
            control("Fine text", review)
    (review / FILENAME).unlink()
    (review / FILENAME).mkdir()
    with pytest.raises(ControlUnavailable):
        control("Fine text", review)


@pytest.mark.parametrize("damage", ["missing", "not json", "other run", "no reporting", "list"])
def test_unusable_run_blocks_display(review, damage):
    path = review / "run_output.json"
    if damage == "missing":
        path.unlink()
    elif damage == "not json":
        path.write_text("{")
    elif damage == "other run":
        shutil.copytree(review, review.parent / "20260101T000000Z-000000000000")
        review = review.parent / "20260101T000000Z-000000000000"
    else:
        path.write_text("{}" if damage == "no reporting" else "[]")
    with pytest.raises(ControlUnavailable):
        control("Fine text", review)
    assert not (review / FILENAME).exists()


@pytest.mark.parametrize("change", [
    lambda t: "", lambda t: "[", lambda t: t.replace("  guarantee:", "  guarantees:"), lambda t: t.replace("version: 1", "version: 2"),
    lambda t: t.replace("max_chars: 8000", "max_chars: 0"), lambda t: t.replace("number_words:", "numbers:"),
    lambda t: t.replace(r"'\bguarant\w*'", "'('"), lambda t: t.replace("  pct.pp: [/policy/*/drift]\n", ""),
    lambda t: t.replace(r"fr: ['\bgarant\w*', '\bsans (?:aucun )?risques?\b', '\b(?:rendement|revenu|gain|profit)s? (?:est |sera |sont |seront )?assures?\b']", "fr: []"),
])
def test_invalid_rules_block_display(review, tmp_path, change):
    original = CONFIG.read_text(encoding="utf-8")
    changed = change(original)
    assert changed != original
    path = tmp_path / "control.yaml"
    path.write_text(changed, encoding="utf-8")
    with pytest.raises(ControlUnavailable):
        control("Fine text", review, config=path)
    with pytest.raises(ControlUnavailable):
        control("Fine text", review, config=tmp_path / "absent.yaml")


@pytest.mark.parametrize("agent", ["", "A B", None, "x" * 65, "a\n"])
def test_the_calling_agent_must_be_named(review, agent):
    with pytest.raises(ControlUnavailable):
        control_text("Fine text", review, agent)


def test_concurrent_controls_keep_one_valid_chain(review):
    threads = [threading.Thread(target=control, args=("Fine text", review)) for _ in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert verify_journal(review)["ok"] and verify_journal(review)["count"] == 12
