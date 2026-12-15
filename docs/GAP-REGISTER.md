# CIO Control — master gap register (15 Dec 2026)

**Identifiers.** The register keeps the CIO-001B identifiers, GAP-01 to GAP-08, which predate both packages, and
Package B's continuation, GAP-09 to GAP-13. Package A's G-xx and AUD-xxx are mapped in §2, and no identifier is reused
for another issue. New entries from LIQ-001R start at GAP-14.

## 1. Register

| Priority | ID | Gap | Status after LIQ-001R | Evidence |
| --- | --- | --- | --- | --- |
| P0 | GAP-01 | Opening cash below the floor not detected (FIN-002) | **Fixed on `fix/liq-001`, not merged** | 17 audited + 22 A cases + 32 reference + 65 decimal-reference cases: 0 missed |
| P1 | GAP-02 | Floating-point floor comparison: false alerts at an exact floor, breaches concealed (FIN-004) | **Fixed on `fix/liq-001`, not merged** | 0/17 false alerts; sweep 280 + 191 on the floor: 0 false alerts; the same one cent and 0.001 below: 0 missed |
| P1 | GAP-03 | One outflow column: obligation categories cannot be stressed separately (FIN-003) | Open (excluded: Capital Liquidity Engine) | CIO-001B FIN-003 |
| P1 | GAP-04 | Row granularity not declared: an aggregated row hides an intra-period shortfall (FIN-001) | Open (excluded: event-level cash flows) | CIO-001B FIN-001b |
| P2 | GAP-05 | Currency is a free label, with no ISO 4217 check and no minor-unit table. A minor-unit policy (rounding under stress) depends on it | Open. LIQ-001 makes no minor-unit assumption | CIO-001B FIN-005; A G-04, G-11 |
| P2 | GAP-06 | Stale installed metadata: the venv was created with 3.12.8 and runs 3.12.15; package metadata says rc1 against source rc3; no setuptools; the editable install points to the original `src/` | Open. Every review tree ran with `PYTHONPATH=<tree>/src`. A's remediation procedure is kept in PROJECT_CONTEXT | AUD-023; verified 15 Dec |
| P2 | GAP-07 | The note footer shows the fingerprint on the briefing screen (owner requirement) | Open | CIO-001B |
| P2 | GAP-08 | Receipt limits: 48-bit short fingerprint, self-declared author, preservation by a human, consent register not covered | Accepted, documented. Acceptance 15 Dec: a changed last decision passes `verify` without a receipt and fails with it, as documented | CIO-001B; AUD-016, AUD-017, AUD-018 |
| P2 | GAP-09 | Amounts with more than 15 significant digits are approximated by the CSV reader. pandas is not correctly rounded there: 15,332 of 50,000 values with 16 to 18 digits were off | **Fixed on `fix/liq-002` (LIQ-002a), not merged**: every monetary boundary (CSV, YAML floor, `/api/run` floor, browser units) carries the written decimal exactly or refuses it. Native arbitrary precision (LIQ-002b) not started | B measurement; A G-03 |
| — | GAP-10 | A sub-ULP shortfall was rejected by C07 (a false rejection, fail-closed) | **Closed by P7** (exact replay): the breach is accepted with its CONSTRAINT and finding | `test_l2_a_shortfall_lost_in_the_double_is_reported_and_accepted`; ULP case in `test_liq001_reconciled.py` |
| P3 | GAP-11 | Negative cash and reserve breach share `CONSTRAINT`; no overdraft flag | Accepted (CIO-003 decision); readable from `projectedCash < 0` | A G-05 |
| P3 | GAP-12 | The display rounds the binary value half up: 1.005 is shown "1.00", so a sub-cent breach can show two equal figures | Open (presentation; the status decides) | `logs/rounding-conventions.json` |
| P2 | GAP-13 | The loader accepts a floor of 0, which C07 rejects (pre-existing) | Open, unchanged | 4 C07 findings before and after, in 65 decimal-reference cases; A G-12 |
| P3 | GAP-14 (new) | A single constant floor, effective at the cutoff; no floor schedule | Accepted (CIO-003 if the IPS needs it) | A G-06 |
| P3 | GAP-15 (new) | Opening cash assumes no flow between `valuation_asof` and the cutoff | Accepted, documented | A G-07 |
| P3 | GAP-16 (new) | Allocation and concentration thresholds keep a 1e-9 tolerance on percentages | Open (out of FIN-004 scope; CIO-003) | A G-08; B SPEC L3 |
| P3 | GAP-17 (new) | The interface's liquidity tables (panel, liquidity page, text export) list flow rows only. Elsewhere the opening appears: briefing table row, chart start point (now linked to its finding), lowest cash, cash state, findings, review queue | Open (UI design decision) | A G-09; `app.js` 592/658/974, `panel.js` 52; confirmed in acceptance: the on-screen briefing's liquidity table has no opening row, while the Markdown briefing has it |
| P2 | GAP-18 (new) | Re-exporting an old audit record whose data has an opening breach now refuses: the recomputed exceptions differ. Intended, because the old record missed the breach | Accepted. Re-run the affected reviews; do not reconcile them | A G-13 |
| P3 | GAP-19 (new) | 2.0/2.1 files keep the legacy ±0.01 checks, so a sub-cent contradiction in an old file is not detected. These files carry W07 and "opening not checked" | Accepted (their float engine drifts in the last bits; an exact replay would reject genuine old files) | SPEC P7; compatibility matrix |
| P2 | GAP-20 (new) | A fully coherent change of every figure, the cash sleeve included, is a change of input. No consistency check can see it | Accepted: the boundary of a self-contained validator. Covered by provenance: input SHA-256 in `inputs[]`, re-running from saved inputs, rc3 receipts | SPEC P7 |
| P3 | GAP-21 (new) | The browser's exact replay relies on `Number(text)` being correctly rounded beyond 20 digits. ECMAScript allows an approximation there; V8 (tested), JavaScriptCore and SpiderMonkey round correctly | Accepted. An incorrect engine could only cause a false rejection, never an acceptance | `test_python_and_javascript_read_the_same_decimal_from_each_double` |
| P3 | GAP-22 (new) | A non-editable `pip install` serves no interface ("frontend/index.html not built") and finds no Control rules: `server.py` and `control.py` look for `frontend/` and `config/` beside the sources, which a wheel does not carry. The documented install (folder + `pip install -e .`, INSTALL.md) works | Open (packaging; only matters if a wheel is published) | Acceptance 15 Dec |
| **P1** | GAP-23 (new) | When cash is below the floor at the cutoff, the liquidity chart says "Below the floor from <first flow date>" (15 Jan in acceptance) while the banner says, correctly, "from 31 Dec". `liqchart.js:62` skips the start point (`i > 0`) | **Open, blocks the merge of `fix/liq-001`** (a wrong first-breach date on screen) | Acceptance 15 Dec, December review |
| **P1** | GAP-24 (new) | The opening finding's title on screen is "Cash below floor on —" (overview, findings register, on-screen briefing): `app.js:64` titles every liquidity finding with its flow row's date, which the opening has not | **Open, blocks the merge of `fix/liq-001`** | Acceptance 15 Dec |

## 2. Identifier mapping

| Package A | Package B | Master | Note |
| --- | --- | --- | --- |
| FIN-002 | GAP-01 | GAP-01 | — |
| FIN-004 | GAP-02 | GAP-02 | — |
| FIN-001 | GAP-04 | GAP-04 | — |
| FIN-003 | GAP-03 | GAP-03 | — |
| FIN-005, G-11 | GAP-05 | GAP-05 | — |
| G-01 (the original tree was edited during LIQ-001) | Self-reported deviation | Process record (PROJECT_CONTEXT §4) | Same event: a first LIQ-001 draft, saved and fully restored. Not a product gap |
| G-02 (CIO-001B deliverables unavailable) | — | Resolved | Preserved outside the repository with the review package |
| G-03 | GAP-09 | GAP-09 | — |
| G-04 (minor-unit policy) | (SPEC P6) | GAP-05 | Same decision bundle: currency, then minor unit |
| G-05 | GAP-11 | GAP-11 | — |
| G-06 | — | GAP-14 | — |
| G-07 | — | GAP-15 | — |
| G-08 | SPEC L3 | GAP-16 | — |
| G-09 | — | GAP-17 | Briefing part resolved by B; interface tables open |
| G-10 (decision key collision) | — | Resolved | Canonical key `("liquidity","opening")` |
| G-12 | GAP-13 | GAP-13 | — |
| G-13 | — | GAP-18 | Same behaviour on `fix/liq-001` |
| AUD-016, AUD-017, AUD-018 | GAP-08 | GAP-08 | — |
| AUD-020 | "concern not supported" | Resolved | API test now on `fix/liq-001` (2 cases) |
| AUD-021, AUD-022 | Resolved | Resolved | In `95927ef` |
| AUD-023 | GAP-06 | GAP-06 | — |
| — | GAP-10 | GAP-10, closed | Closed by P7 |
| — | GAP-12 | GAP-12 | — |

## 3. Scope kept

Excluded, unchanged:
- new commitment categories;
- event-level cash flows;
- advanced stress;
- currency conversion;
- the Evidence Intelligence Engine and the Decision Challenge Engine;
- P02 and P03;
- LIQ-002 (compared, not implemented).

## 4. Status update - 15 December 2026

- GAP-22: locally remediated and operationally validated on macOS.
  Multiplatform CI and final acceptance remain pending.
- GAP-23: chart opening breach date corrected and tested.
- GAP-24: opening exception title and amounts corrected and tested.
  Opening-versus-projected explanatory wording still requires review.
- GAP-06: installed wheel metadata and import path verified.
  The old developer environment has not been replaced.

See PACKAGING-VALIDATION.md for evidence.
