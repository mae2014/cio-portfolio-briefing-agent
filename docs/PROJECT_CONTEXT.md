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

## Checkpoint: 25 December 2026 - lot A-E1, contract 2.2 security patch (D2, C-1)

- Owner decision of 22 Dec 2026 ("Oui, toutes"): recommendations of the reprise plan accepted, among them OD-2 (fix the
  2.2 fail-open now), C-1 (an undated required input stops the run) and major version 3.0.0 for the next contract.
- IMPLEMENTED and TESTED (`CONTRACT-2.2-SECURITY-PATCH.md`):
  - D2: `freshnessAppliesTo` valid only when absent, `"all"` or a non-empty array of known kinds; otherwise structure
    error `FRESHNESS_SELECTOR_INVALID`, same path, words and code in both validators; schema and `data-contract.md`
    aligned in the same commit.
  - C-1: "date not declared: this review cannot be cleared" stops the run (engine, exporter guard, setup screen EN/FR).
  - No engine-produced file changes verdict (the engine always wrote `"all"`); hand-edited ones are listed as intended
    corrections.
- Bundled sample: unaffected (`make run` → `DATA_QUALITY_CLEARED`); `frontend/index.html` rebuilt, bundled run
  byte-identical.
- Test changes, disclosed: fixtures that uploaded undated files now declare the cutoff day (`tests/declared_dates.py`,
  setup helpers), as do `scripts/check_installed.py`, `film.py` and `captures.py`. No assertion removed or weakened;
  three expectations changed by design (listed in section 5 of the patch document).
- Full suite in four parallel parts, alone on the Mac: 1,944 passed and 1 failed (`test_liq002_ingestion`, which runs
  `scripts/check_installed.py`'s fixture; fixed by declaring its dates, file then 53 passed). Total 1,945 = 1,914 + 31 new.
  `ruff` clean. Push through the pre-push gate (`make check`).
- ACCEPTED: nothing. Next: lot A-E2, the contract 3.0.0 specification (docs only, PROPOSED), then a separate review and
  the owner's decision. No 3.0 code before that.

## Checkpoint: 25 December 2026 - lot A-E2, contract 3.0.0 specification (PROPOSED)

- A-E1 pushed as `1245955` through the pre-push gate: 1,945 passed, `ruff` and `pip-audit` clean.
- `docs/CONTRACT-3.0-SPEC.md` written from §4 of the reprise plan and the contract 2.3 design review: version rule and
  `UNSUPPORTED_VERSION`, dates (`asOfBasis`, `UNKNOWN`, `inputsCleared`), the selector removed, the required exposure
  block (`CALCULATED`, `NOT_CALCULATED`, `WITHHELD`), currency, provenance, validators, history, OD-1 to OD-13, D1/D2/R1
  and the 16 acceptance groups retargeted to 3.0.0.
- Status: **PROPOSED**. Next: a separate read-only review (L-3), then the owner's decision. No 3.0 code before that.

## Checkpoint: 27 December 2026 - lot A-E3, array selector withdrawn (L3-5)

- The L-3 review of the 3.0 specification found that A-E1 (`1245955`) still failed open: `freshnessAppliesTo: ["meta"]`
  cleared five CSV files dated 2020 (REJECTED at `5db99c6`, DATA_QUALITY_CLEARED at `f981086`). Owner decision L3-5
  ("Oui, les deux", 27 Dec): the selector is valid only when absent or `"all"`.
- IMPLEMENTED and TESTED: Python validator, browser rules, schema (`"const": "all"`), `data-contract.md`, patch note §7;
  `frontend/index.html` rebuilt, bundled run byte-identical. Regression for the case above in Python, Node and the schema.
- Changed expectations, disclosed in `CONTRACT-2.2-SECURITY-PATCH.md` §7: the A-E1 cases that accepted arrays now
  expect `REJECTED`. No other test changed.
- Known limit kept in 2.2: a file listing only `portfolio.csv` in `inputs[]` clears; contract 3.0 closes it (B1).
- Full suite in four parallel parts, alone on the Mac: 1,947 passed, 0 failed; `ruff` clean. ACCEPTED: nothing.

## Checkpoint: 27 December 2026 - lot A-E4, contract 3.0.0 specification revision 2 (PROPOSED)

- A-E3 pushed as `6de8866` through the pre-push gate: 1,947 passed, `ruff` and `pip-audit` clean.
- `docs/CONTRACT-3.0-SPEC.md` revision 2 resolves the L-3 review (second edition): B1–B7, M1–M18, minor points; table of
  findings in its §13, departures stated (§6.1 reading of the exact total, §10 expected reports from the A-E3
  validators, §4.2 `absent` names the operand role). Owner decisions L3-1 to L3-4 and the seven approved phrases are
  marked as such. Open owner points (§14): O-1 three further phrases; O-2 whether a 3.0 reader blocks 2.x files with an
  input of status `VALID`.
- Patch note §5 corrected (review A2): five assertions on undated files were replaced by C-1. Not done (code): the
  test rename and a browser test of "date not declared" on an undated `5db99c6` file.
- Status: PROPOSED. Next: a short re-check of the changed sections by a separate reader, then the owner's decision.

## Checkpoint: 27 December 2026 - lots renamed A-E1R and A-E2R (owner conditions)

- The owner set conditions on the two lots after "Oui, les deux" (`ADDENDUM-L3-DECISIONS.md`, second section) and renamed
  them: A-E3 → **A-E1R**, A-E4 → **A-E2R**. Both were already pushed under the old names (`6de8866`, `080146a`); history is
  not rewritten. The conditions are met by two further commits under the new names.
- A-E1R: D2 reproduced before the fix and rejected after it (`A-E1R-D2-EVIDENCE.md`); financial and historical
  compatibility tests unchanged; the incomplete-manifest limit documented in `data-contract.md`, README, `INTEGRATION.md`
  and the validator's report note. Patch note §8.
- A-E1R committed and pushed as `eb0548a` through the pre-push gate: 1,947 passed, `ruff` and `pip-audit` clean.
- A-E2R: `CONTRACT-3.0-SPEC.md` revision 3 (docs only, PROPOSED): the owner's nine requirements (§13) and an exhaustive
  five-column matrix of the L-3 findings (§14: B1–B7, M1–M14, m1–m5, then M15–M18, N3–N6, A1–A2). Requirement 5 is met
  for the fields kept in a `WITHHELD` block; the rest of a file still allows an exposure to be rebuilt, which is stated
  and left as open owner point O-3. Open owner points: O-1 (three phrases), O-2 (2.x `VALID` inputs), O-3. Next: the
  targeted independent review L-3R, then the owner's decision.

## Checkpoint: 27 December 2026 - lot A-E1S, contract 2.2 small fixes after L-3R

- A-E2R pushed as `44433eb`. The independent review L-3R found D2 closed, the incomplete-manifest limit partly met, and
  the 3.0 spec revision 3 in need of revision (19 findings). Owner: "Oui, les deux" (A-E1S, A-E2S).
- A-E1S (contract 2.2.0): `completeness` read alike in both validators (blocking reading kept; five Python verdicts
  change, listed); "n of 6 required files listed" with the verdict on the command line and on both data-check screens
  (EN/FR); two stale texts corrected. Evidence before/after: `A-E1S-EVIDENCE.md`; patch note §9. Known limits left in 2.2:
  market value against weight, and the very small breach that the engine exports and its validator rejects.

## Checkpoint: 27 December 2026 - 3.0.0 specification revision 4 (PROPOSED)

- `docs/CONTRACT-3.0-SPEC.md` revision 4 (`6c821bd`, `b0c3ba8`, `511dd2a`) answers the 19 findings of L-3R. The owner
  asked the L-3R session to write it ("Oui, corriger"), so that session is no longer independent of the text: revision 4
  has **not** been re-checked by another reader yet.
- Owner decision O-2 ("Oui, refuser", 27 Dec): no approval of any 2.x review under a 3.0 reader. Open owner points:
  O-1 (wording), O-3 (WITHHELD and the whole file), O-4 (very small breach, exact weight), O-5 (approvals already
  recorded on 2.x reviews).
- A-E1S (`21130b4`) was committed after revision 4 and does not change the spec. Known difference to settle in the
  re-check: revision 4 words a 2.x file without the six inputs "incomplete input list"; the 2.2 screens of A-E1S say
  "n of 6 required files listed: not a complete review".
- Status: PROPOSED. No 3.0 code, merge, tag or release.

## Checkpoint: 28 December 2026 - lot A-E3S, 3.0.0 specification revision 5 (PROPOSED)

- The independent check L-3R2 of revision 4 (`edcd0a4`) was BLOCKED on three text corrections: N-B1 (owner decisions
  missing, §9 contradicting O-2), N-B2 (old approvals made genuine signed registers fail), N-B3 (order of checks
  contradicting the tests). The owner confirmed the reading of the decisions, O-4 and O-5 ("Oui, je confirme").
- Revision 5 (docs only) writes in N-B1 to N-B3; O-1 to O-5 as decided, with dates, and the known O-2 limit (earlier
  builds wrote `VERIFIED` on undated files; not recognisable); O-4 (exact weight in C10 and C12, thresholds and margin
  unchanged; the one-way breach warning removed); O-5 (earlier approvals kept
  without effect; phrase replaced by directive C, see the next checkpoint); the text rows N-m4, N-m6, N-m8, N-m9 and N-M1; the other L-3R2 notes listed for their lots; the
  implementation sequence with gates G1 to G4 (§12). No owner point is open.
- Status: PROPOSED. The confirmation of the decisions is not acceptance (gate G1). Next: L-3R2 checks this exact commit.
  No 3.0 code, merge, tag or release.

## Checkpoint: 28 December 2026 - revision 5 completed under the owner's directives C and D

- Directives C and D (`ADDENDUM-L3-DECISIONS.md`, last two sections) amend revision 5; a second documentation commit on
  top of `420e66b` applies them, history not rewritten.
- O-5 phrase, owner-approved in both languages: « Approbation enregistrée sous le contrat 2.x — sans effet sous le
  contrat 3.0. » / "Approval recorded under contract 2.x — without effect under contract 3.0.", with the review's
  verdict beside it; the earlier phrase removed everywhere.
- O-5 now has three separate results (integrity, eligibility, effect); no global result may hide an ineligible approval
  (group 20 (c)). O-2: an old `VERIFIED` status is not proof of a date's origin; no new approval on any 2.x review. O-4:
  named exception to requirement 3; engine and validators in one lot; independent threshold and mutation tests (group 20
  (a)); a 2.2 correction is a separate lot. N-B3: one normative order with stage 8 split (N-M1). L-3R2 points N-m1, N-m2,
  N-m3, N-m5, N-m7 and N-m10 settled in the text; N-M2 left as a note with its reason.
- Status: PROPOSED. Next: an independent check of the exact final commit, then the owner's final acceptance. No 3.0
  code, merge, tag or release.

## Checkpoint: 29 December 2026 - gate G1 accepted, contract 3.0.0 lot 1

- **Gate G1, owner, 29 December 2026:** the specification is accepted at `32b8c01e7977b780bdda3acdbf3f333427d9b677`; lots 2.2
  A-E1, A-E1R and A-E1S are accepted as a working base for the Professional Evaluation Release, with their documented
  limits. Not a merge authorisation, not permission to use confidential client data.
- **Lot 1** (`docs/CONTRACT-3.0-LOT1-EVIDENCE.md`): v3 schema, `cio_agent.contract_v3`, `frontend/src/contract_v3.js`, shared
  cases in `contract/cases`, validator in the installed package. IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED.
  The 2.2 validators are unchanged; the engine still writes 2.2.0; C10 and C12 keep the 2.2 comparison until lot 3.
- **Owner decisions given with G1, for later lots:**
  - Lot 2: only 2.0.0, 2.1.0 and 2.2.0 are recognised as supported historical versions.
  - Lot 4: a display is never rounded in a way that hides a breach.
  - Lot 6: test the quorum rules that apply to signatures, and the refusal of unsigned approvals once the signed register
    is active.
  - Security, before G3: deal with approvals disputed after a key compromise. A compromised approval must never help to
    reach a valid quorum. Document the limits of the proof of time.
- **Waiting for the owner:** the readings and gaps of sections 4 and 5 of the evidence document.
- **Next action:** independent check of lot 1. Lot 2 has not started and needs an explicit instruction. No merge, tag or
  release.

## Checkpoint: 29 December 2026 - lot 1, directive F

- **Owner, directive F:** the counter-review of `3d5ee07` found lot 1 BLOCKED on one point. The owner kept `3d5ee07`
  and asked for one corrective commit on top of it. No merge, no lot 2.
- **Done in that commit** (`docs/CONTRACT-3.0-LOT1-EVIDENCE.md`, sections 1, 3, 4, 5 and 7): point 1 fixed (no exception on a 2.x
  input file name that is an object or a list); points 3 and 4 applied (canonical market-value text; the values the
  schema refuses give `STRUCTURE`); points 2 to 4 recorded as amendment A1 of the specification (section 16), the
  accepted text left visible; point 6 documented, not fixed. IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED.
- **The other lot 1 implementation** (`5e4f600`) is kept as a git bundle outside the repository and on a local branch. It
  was never pushed. Its cases that fit this version were imported with their hand-written expectations.
- **Open for the owner** (evidence section 7): a file that starts with a byte order mark (accepted here; the text does not
  settle it), and W04 on an `UNDATED` input (given here; section 2.3 reads as replacing it). Nothing was changed for
  either.
- **Owner, 29 December 2026:** the stress scenario gap affects 2.0.0 and 2.1.0 files when `inflows`, `outflows` or
  `netFlow` is missing from `path[]`; 2.2.0 and 3.0.0 are not affected. Its correction is a small separate lot, before
  G4. The owner will accept amendment A1 in writing after the counter-review. Nothing is pushed without the owner's
  agreement.
- **Owner, directive G (29 December 2026):** lot 1 ACCEPTED at `a8adf6de`, amendment A1 accepted at SHA-256
  `29fc3dff…fad1d4`. Amendment A2 (spec section 17) records the two readings: one leading byte order mark accepted, two
  refused; W04 still emitted on an undated 3.0.0 input that declares a status other than `UNDATED`. For 2.x files, no
  W04 on a `VALID` input made undated by O-2, as today (the coordinating session's reading, not owner-decided). No
  validator changed; shared cases pin both. Lots 2 and 3 are authorised, in two commits; no merge, tag, release or lot 4.
- **Lot 2, approval gate (spec section 3.4):** `cio_agent.approval`, called by every unsigned writer under the
  register's lock; the three results (integrity, eligibility, effect) are reported by `verify`, start-up, `backup`,
  `restore`, `/api/integrity` and the decisions route. IMPLEMENTED and TESTED, not ACCEPTED. Proposed codes for the
  owner: `RUN_FILE_UNREADABLE`, `VERDICT_NOT_COMPUTED`. Known limit until lot 4: the page still shows an old APPROVE on
  a 2.x review as "in force". Hand-over: `test_engine_output_is_never_modified` returns to APPROVE 201 in lot 3; seven
  page tests return to APPROVE in lot 4 (listed below).
- **Owner (30 December 2026):** lot 2 accepted at `f7b9615` on condition that every CI job of that commit is green.
  Met: in the push run (52719821999) the macOS installed-package job got no runner and was cancelled once, then re-run
  with the owner's authorisation (attempt 2, 5 of 5); the pull-request run (52719829081) is 5 of 5. **Lot 2 is ACCEPTED
  at `f7b9615045edf31e29d0c180de3fd63df30af21a`** (recorded in the lot 3 corrective commit). The
  specification is accepted with A2 (SHA-256 `557042fc…0061bae`); the 2.x W04 reading becomes the owner's; the register
  codes `RUN_FILE_UNREADABLE` and `VERDICT_NOT_COMPUTED` are accepted. Amendment A3 (spec section 18) records the three.
- **Lot 3, engine (spec section 12, row 3):** the engine writes 3.0.0 and its own validators accept every file it
  writes (group 8: 10,000 seeded reports, zero disagreement). Date basis per input; an undated input gives a review
  `BLOCKED_DATA_QUALITY`, block `WITHHELD`, and the briefing mark with no exposure amount; exact total (section 6.1);
  C10 and C12 on the exact weight in the engine and both validators (O-4); pointers; exact bytes of the inputs saved and
  re-read by `python -m cio_agent.contract_v3 FILE --data FOLDER` (`sourceCheck`). APPROVE on a cleared engine review
  gives 201 again. IMPLEMENTED and TESTED, not ACCEPTED.
- **Page until lot 4 (option A):** the page bundles only `frontend/frozen/run_output-2.2.0.json` (SHA-256 pinned) and
  refuses to display a 3.0.0 review on import, new run and reopen, with the lot 1 English sentence on all three paths;
  the review on screen, its source and its decisions stay as they were. The French of that sentence is a wording for
  the owner to approve in lot 4. A new run giving 3.0.0 is saved and listed, not displayed; after a reload whose latest
  review is 3.0.0, the page stays on setup with the sentence.
- **Known limits recorded with lot 3 (no code changed for them):**
  - an unsigned decision register is not bound to the bytes of the run file: replaced after an approval by a 2.2 file,
    the approval reads `APPROVED_UNDER_2X` and `verify` exits 0; replaced by another cleared 3.0.0 file with the same
    items, nothing is reported (pinned by `test_known_limit_an_unsigned_register_is_not_bound_to_the_run_file`). The
    binding (`CONTENT`) belongs to the signed register, lot 6;
  - for a new run and a reopen, the page's guard reads the run as the server parsed it and serialises it again, so the
    state in its sentence is not computed on the saved bytes (duplicate keys and number spelling are lost). As a version
    guard this holds; the server does not send the saved bytes' verdict today;
  - after a refused display, "Start review" stays active: a second click makes a second saved run.
- **Lot 4 must undo:** the frozen pin and default path in `scripts/build_frontend.py`, the default of
  `scripts/build_demo.py`, the `frontend` target of the `Makefile`, the page guard in `frontend/src/app.js` and
  `frontend/src/setup.js` (it stays for versions the page cannot display), and the page tests moved to the frozen run.
  Seven page tests set to REJECT in lot 2 return to APPROVE: `test_alive` ×2, `test_clarity`, `test_plain_ui` ×2,
  `test_receipt_ui`, `test_decisions_ui` (the DEFER→REJECT correction). The screen assertions on a new run that lot 3
  could not keep are quoted, as they were at `f7b9615`, in `RESTORE_IN_LOT_4` of `tests/test_workspace_ui.py` (×2),
  `tests/test_alive.py` (×2) and `tests/test_evi001d_ui.py` (×2); the demo's hint in `scripts/build_demo.py`.
- **Exit condition of lot 3, kept for every run:** `conftest.py` reads every run file the engine writes during the
  tests with the 3.0 validator and fails on REJECTED or UNREADABLE (10,201 outputs on 30 December 2026, none refused).
  That count covered only the inputs the suite gave: the counter-review found three it did not (a floor of 0, one byte
  order mark on portfolio.csv or policy.csv, a total beyond the largest double).
- **Lot 3 corrective commit (owner, 31 December 2026, « Oui, corrige-le »; spec section 18.4):** the loader refuses a
  floor of 0 and a total or cash path beyond the largest double, the setup page no longer offers a floor of 0, and the
  source re-read reads one leading byte order mark as absent. `tests/test_lot3_corrective.py`. IMPLEMENTED and TESTED.
- **Owner (1 January 2027):** lot 3 ACCEPTED at `5f590da1d83a8f0b2004b0411e55348d2ded18ec` (« Oui, j'accepte »; spec
  section 18.5), with the specification at SHA-256 `dd9196a2…afa470ab8838`. Known at acceptance: the pull-request run
  52965283994 ended in failure, its macOS job cancelled with no step run and not re-run (green in the push run).
- **Tests and documentation commit (owner, « Oui, reprends »):** the stressed paths of `check_double_range`
  (`tests/test_lot3_corrective.py`) and the input hashes of the source re-read (`tests/test_source_hashes.py`: one
  value changed in a saved `liquidity.csv`, `managers.csv`, `compliance.csv` or `meta.json` gives `SOURCE_MISMATCH`),
  each shown to fail under its mutation. No product change.
- **Next action:** lot 4 (spec section 12, row 4), authorised by the owner (« Oui, démarre »), in its own commit; no
  merge, tag, release or lot 5.
