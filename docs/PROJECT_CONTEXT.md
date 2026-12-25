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

## Checkpoint: 21 December 2026 (evening) - SEC-B2 activation and SEC-C stage 1

- Branch `sec/b2-c1`, from `sec/integration` (8aa5324). Not merged, not released.
- Owner decisions applied: B-D1 to B-D6 as recommended, signed envelopes included; SEC-C stage 1 only. Stage 2 is not
  active. Evaluation stays synthetic-only.
- IMPLEMENTED and TESTED: signed envelopes (expiry, nonce, binding to the line, review and register state); enrolment
  with proof of key possession; shared OS accounts refused; keychain-only key store; opt-in encrypted backups with no
  plaintext fallback; recovery drill, rotation, new code, adoption on a new computer.
- Release conditions not met: independent cryptographic review; recovery tests on every platform.
- Six CodeQL dismissals recorded for owner review in `docs/security/SAST-TRIAGE.md`. None dismissed.
- Record: `docs/security/SEC-B2-C1-IMPLEMENTATION.md`.

## Checkpoint: 22 December 2026 - reprise, lot A-S1

- Owner accepted all recommendations of the reprise plan (`cio-security-review/REPRISE-2026-12-22/REPRISE-PLAN-AND-DESIGN.md`,
  outside the repository): G-1, C-1, S-1 to S-5, L-1 to L-3.
- IMPLEMENTED and TESTED on `sec/b2-c1`: F-04 (signed decisions bind the exact saved review and item), F-07
  (`DECLARED_SEPARATE`), F-09 (key store accepted by class identity). Record: `docs/security/SEC-B2-C1-IMPLEMENTATION.md`
  §4.1.
- Next: lot A-S2 (F-05, F-06, F-03). EVI lots A-E1/A-E2 run in `cio-control-evi`, a separate tree.
- ACCEPTED: nothing. Not merged, not released.

## Checkpoint: 25 December 2026 - lot A-S2

- IMPLEMENTED and TESTED on `sec/b2-c1`: F-05 (signed-state anchor in `workspace.json` and keychain `state:<id>`, GENESIS
  seal), F-06 (marker guard, `encryption repair-marker`, security state kept across restore), F-03 (revocation seal).
  Limits and attack replay: `docs/security/SEC-B2-C1-IMPLEMENTATION.md` §4.1.
- Still open: LOW findings other than F-09; attacks A7 and C4. ACCEPTED: nothing. Not merged, not released.
