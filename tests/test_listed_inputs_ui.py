"""A-E1S (R-M10 of the L-3R review), in a real browser: contract 2.2 does not require the six source files to be listed,
so a file listing fewer can be cleared. Its verdict is unchanged, but both data-check screens now say how many of the six
required files are listed, in English and French. A complete file shows no such line."""

from __future__ import annotations

import copy
import json

import pytest

pytest.importorskip("playwright.sync_api")

import test_frontend_parity as parity  # noqa: E402

browser = parity.browser   # shared fixture
BASE = json.loads((parity.EXAMPLES / "valid_with_findings.json").read_text(encoding="utf-8"))
WORDS = {"en": "1 of 6 required files listed: not a complete review",
         "fr": "1 sur 6 fichiers requis listés : revue incomplète"}


def one_input_file(tmp_path):
    d = copy.deepcopy(BASE)
    d["inputs"] = d["inputs"][:1]
    d["manifest"]["inputsHashed"] = d["manifest"]["verified"] = 1
    path = tmp_path / "one_input.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    return path


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_both_data_check_screens_say_how_many_required_files_are_listed(browser, tmp_path, lang):
    page, errors = parity.open_page(browser)
    page.evaluate("l => setLang(l)", lang)
    assert not parity.import_file(page, one_input_file(tmp_path)), page.inner_text("#err-list")
    assert page.evaluate("V.failing.length") == 0                 # verdict unchanged: cleared, a known 2.2 limit
    page.evaluate("goto('data')")
    page.wait_for_selector("#page .tbl")
    assert WORDS[lang] in page.inner_text("#page")
    page.evaluate("goto('checks')")
    page.wait_for_selector("#page .tbl")
    assert WORDS[lang] in page.inner_text("#page")
    assert errors == []
    page.close()


def test_a_complete_file_shows_no_listing_line(browser):
    page, errors = parity.open_page(browser)
    for route in ("data", "checks"):
        page.evaluate(f"goto('{route}')")
        page.wait_for_selector("#page .tbl")
        assert "required files listed" not in page.inner_text("#page")
    assert errors == []
    page.close()
