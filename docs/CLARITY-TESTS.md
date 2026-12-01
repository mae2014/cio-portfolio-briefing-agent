# Old tests changed by Clarity

No test was deleted or skipped, and no wait or tolerance was widened.
New checks are in `tests/test_clarity.py` (49 tests).

## Texts and formats

| File | Before | After |
|---|---|---|
| `tests/test_decisions_ui.py` | `assert f"0 of {total} recorded" in page.inner_text("#dec-progress")` | `assert recorded(page) == f"0/{total}"` (the figure "0/4"; its line now says what to do) |
| `tests/test_decisions_ui.py` (×2) | `assert f"1 of {total} recorded" in page.inner_text("#dec-progress")` | `assert recorded(page) == f"1/{total}"` |
| `tests/test_plain_ui.py` | `assert "Private Equity: outside range" in page.inner_text("section.summary")` | `assert "Policy breach: Private Equity" in page.inner_text("section.summary")` (the alert names the decision requested) |
| `tests/test_editorial.py` | `"4 decisions requested, none recorded.", "0 of 4 recorded", "6 of 6 passed", "Committee preparation · 0 of 4 done"` | `"Decisions expected", "Record 4 decisions", "6 of 6 data checks passed", "Committee · 17 Nov 2026"` (the two other expected sentences are unchanged) |
| `tests/test_editorial.py` | `assert "Vue d’ensemble du portefeuille" in page.inner_text("#page")` | `assert "Vue d’ensemble" in page.inner_text("#page")` (title = menu name) |
| `tests/test_editorial.py` | `assert "Portfolio overview" in page.inner_text("#page")` | `assert "Overview" in page.inner_text("#page")` |

## Layout (the same check, where the figure now is)

| File | Before | After |
|---|---|---|
| `tests/test_frontend_parity.py` | status of every class read from its row | read from its row when shown; otherwise `Unless stated: <status>` above the table |
| `tests/test_frontend_parity.py` | dated rows and stress table read on the overview | the same assertions after opening the liquidity panel (`#liq [data-panel=liquidity]`) |
| `tests/test_frontend_parity.py` | `stats[1]` = number of allocation breaches; `stats[2]` lowest cash; `stats[4]` decisions | breach badges in the allocation table = number of breaches; `stats[1]` lowest cash; `stats[2]` decisions (three figures instead of five) |
| `tests/test_alive.py` | `== [80] * 4` (five figures, one after another) | `== [80] * 2` (three figures) |
| `tests/test_motion.py` | back to top tested on the overview | tested on the briefing: the overview now fits two screens and never shows the button |
| `tests/test_motion.py` | `scroll(page, 900)` … `Math.abs(top - 900) < 30` | `scroll(page, 600)` … `Math.abs(top - 600) < 30` (the shorter overview cannot scroll to 900 at 1440×900) |

## Behaviour changed on request ("animation serves attention only, never decoration")

| File | Before | After |
|---|---|---|
| `tests/test_alive.py` | `test_alert_light_is_slow_and_faint`: a slow light loops on the alert | `test_the_alert_has_no_ambient_light`: no such animation, no `::after` light, no `alertLight` in the CSS |
| `tests/test_alive.py` | `test_only_two_things_loop`: `{"alertLight", "runFile"}` | `test_only_the_run_drawing_loops`: `{"runFile"}` |
| `tests/test_alive.py` | `test_alert_text_stays_readable_under_the_strongest_light`: contrast under the light | `test_alert_text_stays_readable_on_its_colour`: same 4.5:1 contrast, on the alert colour, and no light rule left |
| `tests/test_motion_plus.py` | `test_light_follows_the_pointer_on_the_alert_and_text_stays_readable` | `test_nothing_follows_the_pointer_on_the_alert_and_text_stays_readable`: nothing follows; same contrast check |
| `tests/test_motion_plus.py` | `test_the_alert_recedes_while_it_leaves_and_comes_back_intact` | `test_the_alert_stays_still_while_the_page_scrolls` |

## Race in a test, seen once under load

| File | Before | After |
|---|---|---|
| `tests/test_alive.py` | `test_reopening_never_shows_the_empty_setup` read the waiting screen, the page and the menu in three calls | the same four facts read in one call, in the same instant; the waiting time (1.2 s) and every assertion are unchanged |

Seen once in a full `make check` (the review had finished opening between the first and the last read); 16 of 16 runs passed alone before the change.
