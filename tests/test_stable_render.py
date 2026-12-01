"""A review is drawn once when it opens (fix/stable-render).

The overview used to be drawn three times within a few milliseconds: once, then again when the decision register
answered, then again when the Analyst state answered. Each redraw replaced every row, so a row a test (or a pointer)
had just taken was no longer in the page ("Element is not attached to the DOM"). Both answers are now read before the
first drawing.
"""

from __future__ import annotations

import copy

import pytest
from analyst_helpers import BASE, save
from test_plain_ui import browser, start, until  # noqa: F401  (fixtures)

# Every replacement of the page's content, with whether the review was complete when it was drawn.
WATCH = """() => { window.__draws = []; new MutationObserver(() => { if (document.querySelector('#page [data-asset]'))
  window.__draws.push({ decisions: !!(DEC.data || DEC.error), analyst: !!(AN.status || AN.error) }); })
  .observe(document.querySelector('#page'), { childList: true }); }"""
COUNT = """() => { const n = [...performance.getEntriesByType('resource')].filter(r => /\\/decisions$|\\/api\\/analyst$/.test(r.name)).length; return n; }"""


def test_the_overview_is_drawn_once_and_complete_when_a_review_opens(start):  # noqa: F811
    page = start()
    # watch from the very first instant of the page, then open the review again
    page.add_init_script(f"addEventListener('DOMContentLoaded', () => ({WATCH})())")
    page.reload()
    page.wait_for_selector("#prep")
    row = page.locator("[data-asset]").first.element_handle()
    page.wait_for_timeout(1200)                     # longer than both answers take
    assert page.evaluate("window.__draws") == [{"decisions": True, "analyst": True}]   # drawn once, already complete
    assert row.evaluate("r => r.isConnected")       # the row taken at once is still the one on the page
    assert page.evaluate(COUNT) == 2                # one read of each


@pytest.mark.parametrize("run", range(5))
def test_a_row_taken_right_after_opening_can_be_scrolled_to_and_hovered(start, run):  # noqa: F811
    """Regression: test_row_rises_and_its_bar_thickens_on_hover failed with "Element is not attached to the DOM"."""
    page = start()
    row = page.locator("[data-asset]").first.element_handle()
    row.scroll_into_view_if_needed(timeout=2000)
    page.hover("[data-asset] >> nth=1", timeout=2000)
    assert row.evaluate("r => r.isConnected")


def test_opening_another_review_draws_it_once(start, tmp_path):  # noqa: F811
    page = start()
    other = copy.deepcopy(BASE)
    other["reporting"]["runId"] = "20261130T090000Z-0123456789ab"
    other["reporting"]["institution"] = "Second review"
    save(tmp_path, other)
    page.evaluate("async () => { await reviewsRefresh(); render(); }")
    page.evaluate(WATCH)
    page.click(f'[data-open-review="{other["reporting"]["runId"]}"]')
    until(page, "DB.reporting.institution === 'Second review'")
    page.wait_for_timeout(1200)
    draws = page.evaluate("window.__draws")
    assert draws == [{"decisions": True, "analyst": True}], draws
    assert page.evaluate("DEC.id") == other["reporting"]["runId"] == page.evaluate("AN.id")
