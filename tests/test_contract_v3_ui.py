"""Contract 3.0, lot 1, in a real browser: the page checks a file of any version with contract_v3.js before it opens it.

A 3.0.0 file is checked and never displayed (its screens belong to lot 4). An undated 2.2.0 file of 5db99c6 opens as
blocked, not as checked (O-2). Skipped without Playwright or a Chromium browser, like tests/test_frontend_parity.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
import test_frontend_parity as parity  # noqa: E402

browser = parity.browser
ROOT = Path(__file__).resolve().parents[1]
V3, HISTORY = ROOT / "contract" / "cases" / "v3", ROOT / "contract" / "cases" / "history"


def refused_text(browser, path):
    page, errors = parity.open_page(browser)
    before = page.inner_text(".ws #ws-run")
    assert parity.import_file(page, path)
    text = page.inner_text("#err-list")
    assert page.inner_text(".ws #ws-run") == before and errors == []      # the review on screen has not changed
    page.close()
    return text


def test_an_accepted_3_0_file_is_checked_but_not_displayed(browser):
    text = refused_text(browser, V3 / "findings.json")
    assert "DATA_QUALITY_CLEARED" in text and "does not display 3.0 reviews yet" in text and "3600000" not in text


@pytest.mark.parametrize("change, code", [
    (lambda d: d["economicExposure"]["assets"][0]["upper"].update(amount="3600001"), "EXPOSURE_AMOUNT"),
    (lambda d: d.pop("economicExposure"), "EXPOSURE_MISSING"),
    (lambda d: d.update(contractVersion="3.0.1"), "UNSUPPORTED_VERSION"),
    (lambda d: d.update(contractVersion="2.2.0"), "EXPOSURE_SHAPE"),
])
def test_a_refused_file_names_its_code(browser, tmp_path, change, code):
    d = json.loads((V3 / "findings.json").read_text(encoding="utf-8"))
    change(d)
    path = tmp_path / "run_output.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    assert code in refused_text(browser, path)


def test_an_undated_file_of_an_earlier_build_opens_as_blocked(browser):
    page, errors = parity.open_page(browser)
    assert not parity.import_file(page, HISTORY / "server-5db99c6-undated.json"), page.inner_text("#err-list")
    assert parity.details(page, "#sys .vstate .a") == "BLOCKED_DATA_QUALITY"
    page.close()
    page, _ = parity.open_page(browser)
    assert not parity.import_file(page, HISTORY / "server-5db99c6-dated.json"), page.inner_text("#err-list")
    assert parity.details(page, "#sys .vstate .a") == "IMPORTED_UNVERIFIED"
    page.close()
    assert errors == []
