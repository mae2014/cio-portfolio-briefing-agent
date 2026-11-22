# CIO Control — product audit (22 Nov 2026)

Scope: the engine (v0.2.1), the run-output contract (2.1.0) and the interface, reviewed from three seats:
an AI-product reviewer (trust, honesty, safety), a data-platform reviewer (objects, actions, lineage)
and an institutional-investment reviewer (what a CIO and an investment committee actually need).
The question asked: could a first-time user open this cold and be guided to a decision, and what stands
between this and a product a regulated institution would pilot?

## Verdict

**A credible, well-governed decision-support prototype. Not yet an institutional product.**
The trust architecture is the strongest part and is unusual at this stage: it fails closed, never invents
a figure and makes human authority explicit. The gaps are in finance coverage (no performance, no history,
cash-flow stress only) and in closing the loop (the system cannot record a decision). Those, not design,
decide whether an institution pilots it.

## 1. AI-product seat: trust and honesty

| | Finding |
|---|---|
| ✅ | Fails closed: a failed input check yields `BLOCKED_DATA_QUALITY`, no briefing, and the screen says why. |
| ✅ | No fabricated numbers: every figure on every page, including the drawings, is read from the run output; tests check browser/engine parity. |
| ✅ | Three separate guarantees are kept separate: accepted, cleared, authentic. Imported files are labelled unverified. |
| ✅ | Authority is explicit: drafts are watermarked, nothing approves or executes. |
| ⚠️ | The name says "agent", yet there is no model in the loop. Say so plainly, or, if a language model is added for narrative, ground each sentence on contract fields and evaluate it. |
| ⚠️ | Jargon on first screens (SHA-256, contract version, `BUNDLED_SAMPLE`). Correct for an auditor, opaque for a CIO. Partly addressed by the guide (below). |
| ⚠️ | Accessibility: contrast is tested (WCAG AA), with keyboard paths and reduced-motion support; it has not been tested with a real screen reader. |

## 2. Platform seat: objects, actions, lineage

| | Finding |
|---|---|
| ✅ | A clean object model: rule → finding → review item → owner, all linked and navigable. |
| ✅ | Lineage: input hashes, a manifest and an audit record per run. |
| ❌ | **No write-back.** A committee cannot record "approved / rejected / deferred, by whom, when". The loop stops at the draft. This is the single largest product gap. |
| ❌ | No run history in the interface: one snapshot, no week-on-week trend, no "what changed since last committee". |
| ⚠️ | The audit log is local and not tamper-evident (the screen says so). Next step: sign run outputs, or chain the hashes. |
| ⚠️ | No identity, roles or SSO; the deliverable is a single HTML file. Fine for a demo, not for a pilot. |
| ⚠️ | CSV in only; no custodian or administrator feed. |

## 3. Institutional-investment seat: what the committee needs

| | Finding |
|---|---|
| ✅ | Policy bands, watch buffer, concentration cap and cash floor are computed deterministically and reproducibly. |
| ✅ | Breaches now read the way a committee acts on them: distance outside the band first ("3.00 pp above max 22.00%"). |
| ❌ | **No performance** against benchmark, no attribution. A CIO's first question is unanswered (the briefing says so honestly). |
| ❌ | Liquidity covers two forecast dates. A private-markets book needs unfunded commitments and a pacing view over 12–24 months. |
| ⚠️ | Stress is cash-flow only. No market shocks (equity drawdown, rates, spreads), so the stressed allocation and a stressed breach are not shown. |
| ⚠️ | Concentration is by asset class only: no manager, issuer, geography or currency look-through. Single currency, no FX. |
| ⚠️ | Sample data is synthetic and says so. A pilot needs one real (anonymised) book end to end. |

## 4. First-run experience: what changed in this pass

Before: the user landed on a dense overview, pre-filled with a sample, with no orientation and no suggested order.

Now:

0. **The workspace opens empty.** A new user sets up the review, adds five files and runs the engine locally (`cio-control serve`). The sample is one click away but never the default. The guide below appears only once there is a run to explain.

1. **Welcome guide** (first visit only, reopened from "Take the guide" or the command palette).
   Four steps, each with an original animated axonometric drawing driven by the run:
   what this is → where to look first (the actual breach) → why you can rely on it (6/6 hashes, checks) →
   who decides (0 of 4 approved). Keyboard, Escape, focus trap, reduced motion, mobile bottom sheet.
2. **"Prepare the committee" path** on the overview: four steps in reviewer order, ticked as they are
   visited, remembered per run on the device.
3. **Liquidity chart**: forecast, each stress scenario and the floor on one axis, the area below the floor
   shaded, values labelled at the end of each line. It replaces mental arithmetic across three tables.
4. **"How it works" page**: an animated map of the four layers, clickable, with the live exception object.
5. Motion is functional and never alters a figure: lines draw in, figures settle in by CSS only, so a
   screenshot taken mid-animation never shows a wrong number.

## 5. What would make it pitchable to an institution, in order

| # | Item | Why it matters | Size |
|---|---|---|---|
| 1 | Decision write-back: approve / reject / defer, with author, time and comment, written to the audit record | Closes the loop; it turns a report into a system of record | M |
| 2 | Run history and a "since last committee" diff | Committees review change, not snapshots | M |
| 3 | Performance vs benchmark (input-supplied returns first, no modelling) | The first question in every IC | S–M |
| 4 | Market stress on allocation (configurable shocks) next to cash stress | Shows whether a stress creates a breach | M |
| 5 | Commitment pacing for private markets (12–24 months) | The real liquidity risk in this sample | M |
| 6 | Signed run outputs; roles; deployable service | Prerequisites for any regulated pilot | L |

## 6. What this audit did not verify

- Behaviour in Safari and Firefox (rendering verified in Chromium only).
- A real screen reader pass.
- Performance with a large book (hundreds of positions).
- Anything about real data: all runs here are on the synthetic sample.
