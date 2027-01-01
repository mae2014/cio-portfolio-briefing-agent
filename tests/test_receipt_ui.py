"""Receipts in a real browser: shown after each recorded decision (EN/FR) with a copy button, printed at the foot of
the committee note, and checked in Data checks, where a rewritten last line is named although every chain holds."""

from __future__ import annotations

import re

import pytest
import test_decisions_ui as journey
from test_decisions_ui import fill, open_overview

from cio_agent import receipt
from cio_agent.decisions import append_decision, parse_request, verify_chain

FOOT = {"en": "Register fingerprint: {fp} at {date} (review {id})", "fr": "Empreinte du registre : {fp} au {date} (revue {id})"}
MISMATCH = {"en": "Lines removed or rewritten after this receipt.", "fr": "Lignes supprimées ou réécrites après ce reçu."}
MATCH = {"en": "The register matches this receipt", "fr": "Le registre correspond à ce reçu"}
browser, page, workspace = journey.browser, journey.page, journey.workspace     # the same fixtures as the decision journey
DATE = re.compile(r"\d{1,2}\u00a0\S+\u00a0\d{4}, \d{2}:\d{2}\u00a0UTC(?:[+-]\d{2}:\d{2})?")


def receipt_of(folder):
    return receipt.of(folder.name, verify_chain(folder))


def set_lang(page, lang):
    page.evaluate("l => setLang(l)", lang)


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_each_recorded_decision_shows_its_receipt_and_the_note_prints_it(page, workspace, lang):
    port, folder, run = workspace
    open_overview(page, port)
    set_lang(page, lang)
    page.click('[data-dec-toggle="RE-01"]')
    panel = '[data-dec-panel="RE-01"]'
    assert page.locator(f"{panel} [data-receipt]").count() == 0                  # nothing recorded, no receipt
    fill(page, "RE-01", "DEFER", "Wait for the valuation")
    page.wait_for_selector(f"{panel} [data-dec-seq='1']")
    first = receipt_of(folder)
    box = page.locator(f"{panel} [data-receipt]")
    assert box.get_attribute("data-receipt") == first["text"] and box.locator("[data-copy]").get_attribute("data-copy") == first["text"]
    assert not box.locator("[data-receipt-line]").is_visible()                     # plain: the characters are one click away
    assert first["fingerprint"] not in box.inner_text()
    box.locator(".dec-receipt-fp summary").click()
    assert box.locator("[data-receipt-line]").is_visible()
    line = box.locator("[data-receipt-line]").inner_text()
    assert box.locator("[data-receipt-time]").inner_text() == DATE.search(line).group(0)
    assert line.startswith(first["fingerprint"] + (" at " if lang == "en" else " au ")) and DATE.search(line), line
    history = page.inner_text(f"{panel} [data-dec-seq='1'] .h .mut3")             # same local time as the history
    assert DATE.search(line).group(0) == f"{history}\u00a0UTC+03:00", (line, history)   # the review's cutoff is at +03:00

    fill(page, "RE-01", "REJECT", "Synthetic comment")                          # every decision gives a new receipt (lot 2: REJECT until lot 4)
    page.wait_for_selector(f"{panel} [data-dec-seq='2']")
    second = receipt_of(folder)
    assert second["fingerprint"] != first["fingerprint"]
    assert page.locator(f"{panel} [data-receipt]").get_attribute("data-receipt") == second["text"]
    date = page.inner_text(f"{panel} [data-receipt-time]")                        # the panel closes the characters again

    page.evaluate("goto('briefing')")
    foot = page.inner_text("#doc [data-reg-foot]")
    assert foot == FOOT[lang].format(fp=second["fingerprint"], date=date, id=folder.name), foot
    assert second["fingerprint"] in page.evaluate("briefingMarkdown()") and folder.name in page.evaluate("briefingMarkdown()")


def test_the_unsaved_sample_prints_no_fingerprint(page, workspace):
    port, folder, run = workspace
    open_overview(page, port)
    page.evaluate("goto('briefing')")
    assert page.locator("[data-reg-foot]").count() == 0                          # nothing recorded yet


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_data_checks_catches_a_rewritten_last_line_that_every_chain_accepts(page, workspace, lang):
    port, folder, run = workspace
    items = {r["id"] for r in run["reviewQueue"]}
    for item in sorted(items)[:2]:
        append_decision(folder, parse_request({"item": item, "decision": "DEFER", "author": "Awa", "comment": "Later"}, items), items)
    kept = receipt_of(folder)["text"]
    path = folder / "decisions.jsonl"
    lines = path.read_bytes().split(b"\n")
    lines[-2] = lines[-2].replace(b'"decision":"DEFER"', b'"decision":"APPROVE"')     # the forgery that was accepted
    path.write_bytes(b"\n".join(lines))
    assert verify_chain(folder)["ok"]

    open_overview(page, port)
    set_lang(page, lang)
    page.evaluate("goto('data')")
    assert page.locator("#integrity-bar").count() == 0                           # the chains hold: the band says nothing

    def check(text):
        page.fill("[data-rcpt-form] [name=receipt]", text)
        page.click("[data-rcpt-form] [type=submit]")
        page.wait_for_selector("#receipt-check [data-rcpt]")
        return page.locator("#receipt-check [data-rcpt]")

    out = check(kept)
    assert out.get_attribute("data-rcpt") == "MISMATCH" and out.get_attribute("role") == "alert"
    assert MISMATCH[lang] in out.inner_text() and kept.split("=")[1] in out.inner_text()
    out = check(receipt_of(folder)["text"])                                       # the receipt of the file as it is now
    assert out.get_attribute("data-rcpt") == "MATCH" and MATCH[lang] in out.inner_text()
    out = check("not a receipt")
    assert out.get_attribute("data-rcpt") == "BAD_FORM"
    out = check("20200101T000000Z-000000000000=0123456789ab")
    assert out.get_attribute("data-rcpt") == "NOT_FOUND"


def test_the_receipt_field_fits_a_phone(page, workspace):
    port, folder, run = workspace
    page.set_viewport_size({"width": 375, "height": 780})
    open_overview(page, port)
    page.evaluate("goto('data')")
    card = page.locator("#receipt-check")
    assert card.is_visible()
    assert page.evaluate("(() => { const c = document.getElementById('receipt-check'); return c.scrollWidth <= c.clientWidth + 1; })()")
    assert page.evaluate("document.documentElement.scrollWidth") <= 375
