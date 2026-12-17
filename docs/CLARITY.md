# Clarity

Every screen reads at a glance and loses nothing. This changes the screens only: the committee briefing,
`run_output.json` and the journals are unchanged.

## Principles

- **One screen, one question.** The overview answers "what is to be decided, and by when?".
- **Said once.** A piece of information appears once on a screen; elsewhere it is a link or a panel.
- **Detail in a side panel**, never at the bottom of a long page (`#panel`, opened by *Details*).
- **A state is followed by its action**: "To do · Check the cash floor", "Done · 6 of 6 data checks passed".
- **Only a compliant state is said once above a list** ("Unless stated: Within range", "All: Above cash floor") and
  then shown only on the rows that differ; when every row shares it, the column goes. Compliant: within range, above
  the cash floor, below the cap, passed, closed.
- **An alert state stays on every row, with its button, always**: breach, watch, below the cash floor, open, a rating
  or no rating. Even when every row is in breach, each row shows "Breach" and *View* (the finding, or the panel when
  there is none). `common(list, key, calm)` in `frontend/src/panel.js` only folds a value its `calm` test accepts.
- **Motion serves attention only**: the next step is marked, and what just changed is lit once (`.attend`, 1.1 s).
  The slow light on the alert, the light that followed the pointer and the alert that shrank while scrolling were
  decoration and are gone.

## Overview, top to bottom

| Part | Shows | Moved to |
|---|---|---|
| Alert | The headline sentence; each decision requested with its due date and its action (*Record decision*, or *Open finding* when decisions cannot be recorded). The next one is outlined. | — |
| Figures (3) | Open findings, lowest projected cash, decisions recorded; each with one "state · action" line. | Allocation breaches and data checks no longer have a figure: the allocation card and the checks line say them. |
| Allocation | Asset class with its current weight, position in the range (bar and bounds), state + *View*. | Target and drift: on hover (row title) and in the *Details* panel; concentration in one sentence above the table. |
| Liquidity | The chart, with its lowest point and the first date below the floor written on it. | Dated rows and the stress table: *Details* panel (the stress table no longer cuts its last column). |
| To decide | Findings and decision requests as one list: finding, due date, state + action. | Observed values and quotes: the findings register. |
| Lines | Data checks, managers on the watch list, the Analyst when off: one line each, unfolding on demand. | The briefing card is gone: *Review the briefing* is the main button of the page. |

## Other screens

- **Findings register**: search, and a *Filter* button that opens the filters (it shows how many are on).
- **Policy**: the concentration table appears only when a class is above the cap; otherwise one sentence.
- **New review**: the drawing names only the slot that waits for the next file; the five names along the edges ran
  into one another.

## Portfolio monitoring (G01-P01 lot 1)

This standard is the acceptance standard for these four screens and for every CIO Control screen added after them.
Each answers one question from the governed export and recomputes nothing.

| Screen | Question | On the screen | In the *Details* panel |
|--|--|--|--|
| Allocation | Which classes are outside or near their range? | Class, current weight, drift and market value on one line; range bar; state + *View* for each class in breach or watch. Total market value and concentration said once above the list. | Target, drift and the concentration table (existing *allocation* panel). |
| Liquidity outlook | Does cash stay above the floor, and when does it not? | The existing chart; one list of the projected dates and stress scenarios, each date or scenario below the floor with its state + *View*. | Dated rows with net flow and notes; stress table (existing *liquidity* panel). |
| Manager oversight, Compliance register | Which findings are open, who owns them, by when? | One list: finding, owner and due date; state, rating + *View* on every open finding. | Source quotes, owner, due date and *Open finding* (new *finding* panel). |

A failed input file of the screen shows *Provisional*, what to fix and *Open data checks* above the list; the rows stay.
An empty export says so in one row. Removed from the first candidate: the second card per finding (said twice), the
card title repeating the page title, the cash-flow and stress tables shown under the chart (the same figures as the
chart and the panel), and the figure tiles repeating the badges of the list.

## Checks (tests/test_clarity.py)

In English and French, at 360 and 1440 px:

- overview height ≤ 2 × 900 px at 1440 × 900;
- no table on the overview wider than four columns;
- a finding is named at most twice on the overview, the register and the policy screen (and at least once on the overview);
- every state badge or state word is inside an action or next to one;
- with 100 %, 60 % and 0 % of rows in alert (allocation on the overview and on Policy, liquidity on Policy, register):
  every alert row keeps its badge and its button, and no alert is said once above the list;
- the stress table in the panel cuts no cell; the setup drawing has no overlapping text with 0 to 5 files;
- no animation runs forever on the page; a recorded decision is lit once.
- the four portfolio screens, in the sample state, with mixed alerts, all in alert, empty, and with their input file
  failed: every alert row keeps its badge and its button, no alert is said once above the list, nothing is cut or sticks
  out; one list per screen, no card repeating it, the page title not repeated; *View* opens the side panel (focus on
  *Close*, Escape closes it, *Open finding* reaches the register); no engine figure changes and nothing moves forever.

Captures: `docs/media/clarity/before` and `after`, made with `python scripts/captures.py <folder>`; on the essai
B_tensions (three classes in breach): `docs/media/clarity/b_tensions/before` and `after`, made with
`python scripts/captures.py <folder> --essai essais/B_tensions`.
