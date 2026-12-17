# G01-P01 lot 1 · Portfolio monitoring · Acceptance matrix

Standard: `docs/CLARITY.md` (section *Portfolio monitoring*). Base: `main` 463477c, candidate patch
`P01-frontend-lot1.patch` applied, then reworked to the standard. Synthetic data only. Not merged, not deployed.

Checks: `tests/test_clarity.py`, tests whose name starts with `test_portfolio_`, in English and French at 360 and 1440 px.
Captures: `docs/media/clarity/p01/<screen>-<lang>-<width>[-<state>].png`.

## Rules × screens

| Rule | Allocation | Liquidity outlook | Manager oversight | Compliance register | Check |
|--|--|--|--|--|--|
| One screen, one question | Classes outside or near their range | Cash above the floor, and when not | Open manager findings, owner, due | Open compliance findings, owner, due | one table per screen |
| Each piece of information once | page title not repeated; no figure tiles | chart + one list; tables moved to panel | one list; second card per finding removed | same | `say_each_thing_once` |
| Details in `#panel` | existing *allocation* panel | existing *liquidity* panel | new *finding* panel | new *finding* panel | `detail_opens_in_the_side_panel` |
| Every actionable state with its action | Breach, Watch + *View* | Below cash floor + *View* | Open + rating + *View* | Open + rating + *View* | `keep_every_alert_with_its_action` |
| Alert states never folded | ✓ | ✓ | ✓ | ✓ | same |
| Only compliant states said once (`common()`) | Within range | Above cash floor | Closed / resolved | Closed / resolved | same |
| No overflow, no cut button | ✓ 360/1440 | ✓ 360/1440 | ✓ 360/1440 | ✓ 360/1440 | same |
| No perpetual or decorative animation | ✓ | ✓ | ✓ | ✓ | `change_no_engine_figure_and_never_move_for_decoration` |
| Engine output unchanged | `DB` identical before/after | ✓ | ✓ | ✓ | same; package verifier on the candidate |
| Plain words, EN and FR complete | ✓ | ✓ | ✓ | ✓ | `test_editorial`, `test_plain_ui` |

## States × screens (1440 px, English; 360 px and French in the tests)

| State | Shaped as | Allocation | Liquidity | Managers | Compliance |
|--|--|--|--|--|--|
| Normal | the sample export | `allocation-en-1440.png` | `liquidity-en-1440.png` | `managers-en-1440.png` | `compliance-en-1440.png` |
| Mixed alerts | 3 of 5 rows in alert | `-mixed.png` | `-mixed.png` | `-mixed.png` | `-mixed.png` |
| All in alert | 5 of 5 rows in alert | `-all_alert.png` | `-all_alert.png` | `-all_alert.png` | `-all_alert.png` |
| Empty | no row in the export | `-empty.png` | `-empty.png` | `-empty.png` | `-empty.png` |
| Blocked data | the screen's input file fails its check | `-blocked.png` | `-blocked.png` | `-blocked.png` | `-blocked.png` |
| Panel open | first *View* or *Details* | `-panel.png` | `-panel.png` | `-panel.png` | `-panel.png` |

In every state: alert rows keep badge and button; *Provisional* with *Open data checks* only when blocked; an empty
export says so in one row.

## Unchanged

Committee briefing, financial engine, output contract, decision journal and run journal: no file of theirs is in the
diff (`frontend/src/app.js`, `panel.js`, `shell.html`, the two locale catalogues, `docs/CLARITY.md`, this file,
`tests/test_clarity.py`, the captures and the rebuilt `frontend/index.html`).

## Not covered

- The package's own `verify-monitor.cjs` checks the first candidate's markup (cash-flow table, per-finding cards); those
  were removed by this rework, so it no longer applies as written.
- Screen readers were not run; keyboard reach of *View*, the panel focus and Escape are tested.
