# CIO Control — project context (15 Dec 2026)

The working context for whoever picks the project up next: decisions in force, state of the branches, open gaps and the
next task. It is not a user guide (README, INSTALL) or a specification (`LIQ-001-SPEC.md`, `LIQ-002-SPEC.md`).

## 1. Product and principles
- **What it is:** CIO Control is open-source decision support for an investment committee. It runs local-first and
  deterministically, and produces exception monitoring, liquidity and stress analysis, a draft committee briefing and a
  verifiable register of human decisions. It never trades and never approves anything.
- **Doctrine:** PERFORM → MAXIMIZE → PRESERVE.
- **Founder decision:** no account, no sign-in, no server that receives data. Systelia keeps nobody's data.
- **Human authority:** the system drafts and records. People decide. A recorded decision is a statement, not a
  signature or an instruction.
- **Public repository (MIT):** client data, keys and private audit material are never committed.

## 2. State of the code
- **`main` = `95927ef` (1.0.0rc3).** This adds receipts that cover the decision register, the Control journal and the
  Analyst call journal (journal anchors). The receipt is folded in the decision panel, so the plain-screens rule holds
  without exception: `tests/test_plain_ui.py` is unchanged, by owner decision of 15 Dec.
- **`fix/liq-001` = `main` + LIQ-001 (canonical LIQ-001R patch).**
  - The opening position is checked against the floor at the data cutoff.
  - Floor comparisons are exact.
  - Run-output contract 2.2.0, with exact replay in both validators.
  - Not merged: merging waits for green CI, operational acceptance and the owner's review.
- **Contract:**
  - 2.2.0 for new outputs;
  - 2.0/2.1 files remain readable, with W07 "opening not checked";
  - no 2.0.0 file was ever produced by this engine (the first export was already 2.1.0); 2.0.0 is an accepted label only.

## 3. Rules in force
- **Liquidity:**
  - The floor applies from the data cutoff.
  - The opening cash (the cash asset class at the cutoff) is the first point of every base and stress trajectory, and
    it is the stress scenarios' starting cash.
  - A later inflow never erases a breach.
  - `cash < floor` is strict and exact: equality is OK; no epsilon, no rounding to cents.
- **Arithmetic:** `Decimal` from the shortest round-trip text of each double, 2,000 digits, rounding trapped (fail
  closed). One conversion to a double per exported figure, after classification.
- **Validators:** they replay 2.2 trajectories exactly (Python `decimal`, browser `BigInt`) with no tolerance.
  - Opening and row floors must equal the policy floor.
  - The opening cash must equal the cash sleeve's market value.
  - 2.0/2.1 files keep the legacy ±0.01 checks.
- **Development:**
  - Tests never write to a real workspace.
  - Old tests are updated only in expected texts and formats: no assertion removed, no test skipped, no tolerance
    widened.
  - Control rules are not loosened without the owner.
- **Branches:**
  - New branches start from `main`.
  - Push through the pre-push hook only (`make check`); never force-push.
  - The owner merges and tags.
  - Deletions are proposed, never done.

## 4. Lessons
- Matching records are not independent corroboration. File integrity is not financial truth. Passing tests do not
  establish maturity.
- Rounding and tolerances are concealment risks: even 0.01 let a coherent falsification hide a 0.005 breach. Prefer exact
  arithmetic and exact replay.
- A sweep, not hand-picked cases, shows false-alert rates, and a sweep needs its mirror: just below the floor must
  breach.
- Check what a parser does before trusting a value. pandas is correctly rounded only up to 15 significant digits.
- Two agents must never work in the same working tree. Deliverables are handed over durably, never in a session's
  temporary folder.
- `git apply` inside a sub-folder of another git repository applies nothing and still succeeds. Check that a change is
  really there.
- Python/JavaScript parity is not correctness. Compare with an independent decimal reference.
- Operational acceptance on the installed product finds what unit tests miss. On 15 Dec it found two screen
  inconsistencies on the opening breach (GAP-23, GAP-24).

## 5. Gaps
See `GAP-REGISTER.md` (GAP-01 to GAP-24, with the mapping of earlier identifiers).

## 6. Next task
1. Owner decision on GAP-23 and GAP-24 (fix on `fix/liq-001` before merge, recommended).
2. Owner review and merge of `fix/liq-001` once CI is green on 3.11 and 3.12.
3. LIQ-002a (`LIQ-002-SPEC.md`) after the merge.

Excluded until decided otherwise:
- the Evidence Intelligence Engine, the Decision Challenge Engine, P02 and P03;
- event-level cash flows, new commitment categories, advanced stress and currency conversion.

## Checkpoint: 15 December 2026 - packaging acceptance

- Latest validated financial baseline: c8aa6f4.
- 1491 tests passed; remote CI passed.
- Opening breach interface corrections validated.
- GAP-22 wheel installation and financial workflow passed on macOS.
- 425 targeted source regression tests passed after packaging changes.
- Permanent installed-product checks added to CI.
- Multiplatform CI and full regression remain required.
- PRODUCT-SPECIFICATION.md is the product scope reference.
- PACKAGING-VALIDATION.md records the acceptance evidence.
- The next financial development package remains LIQ-002,
  after validation and authorized integration of LIQ-001R.

The broader target engines remain subject to implementation,
scope control and independent acceptance.

## Checkpoint: 21 December 2026 - EVI-001C, Economic Exposure Core

Statuses: IMPLEMENTED (code exists), TESTED (checks passed here), REPRODUCED (a supplied reference gave the same results
here), ACCEPTED (owner's decision only).

- Branch `feat/evi-001-economic-exposure`, base `a3798fe`. Work is in the working tree: not committed, not pushed, no CI.
- REPRODUCED: financial oracle (EVI-001A, 4 tests, 6 vectors) and precision laboratory (EVI-001B, 10 vectors).
- IMPLEMENTED and TESTED: `src/cio_agent/exposure.py`, exact upper, lower and concentration exposure from decimal text.
  123 tests, among them 28 altered versions of the code, all caught.
- Full regression: 1,821 passed, 0 failed, 0 skipped (the 1,698 of the baseline and the 123 new), in four parallel parts; ruff and pip-audit clean.
- ACCEPTED: nothing.
- Not connected: no module of the product imports the core. Contract 2.2, the validators, the loader, the rules, the
  export and the screens are unchanged.
- Known: the loader loses the written text of percentages from 16 significant digits, and the exported total is a float
  sum. Neither may be used as an operand (`EVI-001-SPECIFICATION.md`, section 3).
- **End-to-end exactness is not claimed**: reading the operands from a user's files is EVI-001D, not implemented.
- Next task: EVI-001D, after the owner's answers (`EVI-001C-IMPLEMENTATION.md`, section 6). Contract 2.3 is EVI-001F and
  needs separate approval.
- Lessons: `docs/engineering/LESSONS.md`.

## Checkpoint: 21 December 2026 (evening) - EVI-001D, source dates and currency

- Correction to the previous checkpoint: EVI-001C was committed locally as `be44f82` after it was written.
- Owner decisions: exponent notation read exactly; currency mismatches refused, never converted; contract 2.2 unchanged
  until EVI-001D is validated and 2.3 reviewed independently; F1 and F7 before any amount is shown.
- IMPLEMENTED and TESTED: F7 currency refusal, F1 true file dates, exact percentage texts, `exposure_inputs`.
  1,914 passed, 0 failed (`EVI-001D-IMPLEMENTATION.md`, section 4).
- Behaviour change for users: a file in another currency is refused; undated uploads say "date not declared".
- Found: contract 2.2's schema and its validators disagree on `freshnessAppliesTo` (section 3 of that file).
- ACCEPTED: nothing. No amount is shown yet; EVI-001F waits for the contract 2.3 review.
