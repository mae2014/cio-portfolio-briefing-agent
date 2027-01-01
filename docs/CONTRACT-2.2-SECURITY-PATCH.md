# Contract 2.2 security patch (lots A-E1, A-E1R): fail-closed date selector (D2) and undated inputs (C-1)

> **Correction of 27 December 2026 (lot A-E1R, decision L3-5; the fix was first committed as `6de8866` under the earlier
> lot name A-E3, history not rewritten).** A-E1 (`1245955`) accepted, besides `"all"`, a non-empty
> array of known kinds, which age-checked the listed kinds and exempted the others. That was still fail-open:
> `["meta"]` with the five CSV files dated 2020-01-01 is `REJECTED` at `5db99c6` but `DATA_QUALITY_CLEARED` at `1245955`
> and `f981086` (reproduced in both validators). **The array form is withdrawn.** `freshnessAppliesTo` is now valid only
> when absent or `"all"`; every array is `FRESHNESS_SELECTOR_INVALID`. The rows and tests below that describe arrays as
> accepted are superseded by section 7.

22–25 December 2026. Branch `feat/evi-001-economic-exposure` (PR 7), after `5db99c6`. Owner decision of 22 December 2026
("Oui, toutes"): the recommendations of the reprise plan, among them OD-2 (fix the 2.2 fail-open now) and C-1 (an undated
required input stops the run). Sources: `CONTRACT-2.3-DESIGN-REVIEW.md` §1 (D1, D2) and §9 test 2; reprise plan §4.1.
**Status: IMPLEMENTED and TESTED. Not accepted (owner only).** The contract version stays `2.2.0`.

## 1. What changed

| Finding | Before | After | Files |
| --- | --- | --- | --- |
| D2, `validationPolicy.freshnessAppliesTo` | Both validators typed it as any text. Any text other than `"all"` made every input `EXEMPT` from the age check (review run B: 2020 data, `DATA_QUALITY_CLEARED`). An array, allowed by the schema, was a structure error | Valid only when absent (= `"all"`) or the text `"all"` (A-E1 also accepted a non-empty array of known kinds; withdrawn by A-E1R, section 7). Anything else is the structure error `FRESHNESS_SELECTOR_INVALID` at `validationPolicy.freshnessAppliesTo`, with the same words in Python and the browser; the schema agrees | `contract/validate_contract.py`, `frontend/src/contract_rules.js`, `contract/run_output.schema.json`, `docs/data-contract.md` |
| D1 under 2.2, decision C-1 | A file whose date nobody declared (`as_of_basis: NOT_DECLARED`) was exported with `asOf` = the cutoff, `freshness` `0h` and status `VALID`; both validators then said PASS | The run stops: "`<file>`: date not declared: this review cannot be cleared". Nothing is exported or saved. The setup screen says the date is required and shows the refusal in English or French. The exporter also refuses such a record if one ever reaches it | `src/cio_agent/validation.py`, `export.py`, `schemas.py`, `server.py`, `frontend/src/setup.js`, `locales/*.json` |

The engine writes `freshnessAppliesTo: "all"` as before. `frontend/index.html` was rebuilt for the new browser rules and
words; its bundled run is byte-identical (15,295 bytes). The bundled sample (`data/sample`) declares its dates in its
manifest: `make run` still ends `DATA_QUALITY_CLEARED`.

## 2. Behaviour that changes for users
- In the local application, every file other than `portfolio.csv` needs its "accurate as of" date. Leaving one empty
  refuses the run with the message above; before, the review was produced and marked "date not declared".
- A run file with an invalid `freshnessAppliesTo` is now `REJECTED` by both validators.
- Saved reviews are never rewritten. A review saved from `5db99c6` (unreleased, PR 7 draft) with an undated file keeps
  its status `VALID` and reopens as before; the validators were not changed for that status.

## 3. Historical files whose verdict changes (intended security corrections, OD-10)

Every engine version that exported a run file (`669f7ec` contract 2.1, tags `v0.2.0`, `v0.2.1`, `v0.2.2`, and this branch)
writes the literal `"all"`, checked with `git grep` at each of them. So **no file produced by this engine changes verdict**.
Only a file written or edited by hand, or by another producer, can:

| File of contract 2.0, 2.1 or 2.2 with `freshnessAppliesTo` = | Verdict before | Verdict now | Why it is a correction |
| --- | --- | --- | --- |
| absent or `"all"` | unchanged | unchanged | — |
| any other text (`"none"`, `""`, `"ALL"`, `" all"`, ...) | every input `EXEMPT`; could be `DATA_QUALITY_CLEARED` with inputs of any age | `REJECTED` (`FRESHNESS_SELECTOR_INVALID`) | it silently switched off the age check |
| `null`, a number, a boolean, an object | `REJECTED` (wrong type) | `REJECTED` (`FRESHNESS_SELECTOR_INVALID`) | same verdict, stated reason |
| `[]`, or an array with an unknown kind or a non-text item | `REJECTED` (wrong type) | `REJECTED` (`FRESHNESS_SELECTOR_INVALID`) | same verdict, stated reason |
| a non-empty array of known kinds | `REJECTED` (wrong type), although the schema accepted it | A-E1: accepted, others `EXEMPT` (fail-open, see section 7); since A-E1R: `REJECTED` (`FRESHNESS_SELECTOR_INVALID`), the schema agreeing | same verdict as before the patch; the schema no longer allows it |

No frozen genuine 2.0/2.1/2.2 file exists in the repository (review H4); the contract 3.0 work is to add them.

## 4. Verification

macOS arm64, Python 3.12.8 (`~/.venvs/cio-evi-001`), Node, Chromium; API credentials removed from the environment.

| Check | Result |
| --- | --- |
| `contract/tests/test_freshness_selector.py` (new) | review §9 test 2 in Python, the browser rules (Node) and the JSON schema: 15 invalid values (`"none"`, `""`, `[]`, `["unknown"]`, `null`, ...) each a structure error with the same path, words and code; 4 valid forms accepted alike; run B now `REJECTED`; `["portfolio"]` exempts the others; a listed stale kind blocks |
| `tests/test_evi001d.py`, `tests/test_evi001d_ui.py` | C-1: all undated, each one undated by name (nothing saved), blank date, `NOT_DECLARED` in a command-line manifest, exporter guard, setup screen in EN and FR |
| Full suite and `ruff` | see `docs/PROJECT_CONTEXT.md`, checkpoint of 25 December 2026 |

## 5. Test changes, disclosed

C-1 makes every undated upload a refusal, and many existing tests uploaded the sample files without declaring their
dates. Their **inputs** now declare the cutoff day for the four files (`tests/declared_dates.py`; setup-screen helpers
`fill_and_add` and `add_files(dated=True)` fill the four date fields). Declaring the cutoff day keeps the exported `asOf`
at the cutoff, as before. No test was skipped and no tolerance widened. **Correction (27 December 2026, L-3 review A2):**
five assertions about undated files were replaced, because C-1 stops those runs; the earlier sentence "No assertion was
removed" was inaccurate. The screen code that shows "date not declared" for older files (`app.js`) has no test left; a
browser test on an undated `5db99c6` file, and renaming `..._and_the_undated_files_say_so`, are listed as follow-ups in
`CONTRACT-3.0-SPEC.md` (§11, group 15; §14, row A2). Expected outcomes that change by design: `test_undeclared_files_are_not_presented_as_recent` (undated: 200 then, 422 now; dated files are `VERIFIED`),
`test_the_contract_validators_clear_the_dated_files` (was `..._read_the_undated_files_as_exempt`; undated files no longer
reach the validators), and `test_a_declared_date_reaches_the_review_and_the_undated_files_say_so` (no undated file
remains in a review). The setup hint changed from "Without this date, the file's age is not checked." to "Required:
without this date the review cannot be cleared." (FR alike).

## 6. Not in this lot (A-E1)
Contract 3.0.0 (explicit unknown date, `asOfBasis`, removal of the selector): specified separately as PROPOSED
(lot A-E2), no code before the owner accepts it.

## 7. Lot A-E1R (committed as A-E3, `6de8866`), 27 December 2026: arrays withdrawn (L3-5)

Source: the separate review of the 3.0 specification (`L3-SPEC-REVIEW.md`, probe P2) and the owner's decision L3-5
("Oui, les deux", recorded in `ADDENDUM-L3-DECISIONS.md`). Contract version unchanged: `2.2.0`.

| | A-E1 (`1245955`) | A-E1R |
| --- | --- | --- |
| absent, `"all"` | accepted, every input age-checked | unchanged |
| non-empty array of known kinds | accepted; unlisted kinds `EXEMPT` | `FRESHNESS_SELECTOR_INVALID`, in Python, the browser rules and the schema (`"const": "all"`) |
| any other value | `FRESHNESS_SELECTOR_INVALID` | unchanged; message now "must be absent or \"all\"" |

Reproduced with the Python validators of each commit on `contract/examples/valid_with_findings.json`:

| Case | `5db99c6` | `f981086` | A-E1R |
| --- | --- | --- | --- |
| `["meta"]`, five CSV files dated 2020-01-01 | `REJECTED` | `DATA_QUALITY_CLEARED` | `REJECTED` |
| array of all six kinds | `REJECTED` | `DATA_QUALITY_CLEARED` | `REJECTED` |
| `"all"`, only `portfolio.csv` listed in `inputs[]` | `DATA_QUALITY_CLEARED` | `DATA_QUALITY_CLEARED` | `DATA_QUALITY_CLEARED` (known limit) |

**Known limit, not changed in 2.2.** The 2.2 validators do not require the six inputs to be listed, so a file whose
`inputs[]` holds only `portfolio.csv` clears at every commit. Contract 3.0 is to require the full input set (finding B1
of the review). No file produced by the engine is affected: it always lists the six inputs and writes `"all"`.

**Changed expectations (`contract/tests/test_freshness_selector.py`), disclosed.**
- `test_a_valid_selector_is_accepted_everywhere[one kind]` and `[every kind]` (A-E1: accepted, `DATA_QUALITY_CLEARED`)
  are removed from the valid set; the same values are now cases of `test_an_invalid_selector_is_a_structure_error_everywhere`
  (`[one kind]`, `[every kind]`, plus the new `[only meta]`), expecting `REJECTED` with `FRESHNESS_SELECTOR_INVALID` in
  Python, Node and the schema.
- `test_a_listed_kind_is_age_checked_and_the_others_are_exempt` (A-E1: `["policy"]` with a stale `policy.csv` →
  `BLOCKED_DATA_QUALITY`; `["portfolio"]` → `policy.csv` `EXEMPT`) is replaced by
  `test_an_array_of_kinds_is_refused_and_exempts_nothing`: the same two files, and the L3-5 case, now `REJECTED`.
- The expected message text changed from "must be absent, \"all\" or a non-empty array of known input kinds (...)" to
  "must be absent or \"all\"".
- New: the L3-5 regression above, and `test_without_a_selector_every_input_is_age_checked` (absent or `"all"` with five
  CSV files from 2020: `BLOCKED_DATA_QUALITY`, five `FAIL`, no `EXEMPT`).
- No other test changed. `frontend/index.html` rebuilt for the new browser rules; its bundled run is byte-identical.

## 8. Lot A-E1R, owner conditions of 27 December 2026

The owner's directive (recorded verbatim in `ADDENDUM-L3-DECISIONS.md`, outside this repository) set four conditions.

| Condition | Where it is met |
| --- | --- |
| Close the D2 regression in the schema and both validators | `6de8866` (section 7): absent or `"all"` only, in Python, the browser rules and the schema |
| Reproduce the defect before the fix, show its rejection after | `A-E1R-D2-EVIDENCE.md`: script and verbatim output for `f981086` (cleared), the current head (rejected) and `5db99c6` (reference) |
| Keep the existing financial checks and the historical compatibility tests | No financial rule changed. Since `5db99c6`, the liquidity, stress, floor and contract test files changed only in their fixture inputs (declared dates, C-1); `contract/tests/test_contract.py` and `tests/test_rules_js_parity.py`, which hold the 2.0 and 2.1 compatibility cases (no stress block, W07 without opening), are unchanged and pass |
| Document the historical limit on incomplete manifests; never present their structural validation as proof of a complete review | `data-contract.md` ("Historical limit: incomplete manifests"), README validation outcomes, `INTEGRATION.md` trust table, and the validator's own report note and docstring: a cleared 2.2 file proves only that the **listed** inputs passed |

The validator's report `note` now reads: "Structural and consistency validation only; provenance is not verified by
this check. Contract 2.2 does not require every source file to be listed in inputs[], so a cleared state is not proof
of a complete review." No verdict, code or exit status changed in A-E1R beyond section 7.

## 9. Lot A-E1S, 27 December 2026: completeness parity, incomplete-manifest notice, stale texts

Source: the independent review L-3R (findings R-m2, parity part; R-M10; R-m6), owner's "Oui, les deux" of 27 December
2026 (`ADDENDUM-L3-DECISIONS.md`, last section). Contract version unchanged: `2.2.0`. Evidence, before and after,
verbatim: `A-E1S-EVIDENCE.md`.

| Change | Before | After |
| --- | --- | --- |
| `completeness` text | Python `float()`, browser `parseFloat()`: 8 of 36 shared texts gave different verdicts (`"100abc"` blocked in Python, cleared in the browser) | both read it both ways and keep the lower value; the 36 texts give the same verdict |
| Incomplete `inputs[]` (fewer than the six files) | cleared with nothing said on the command line or on screen | same verdict; the command line prints "n of 6 required files listed: this result is not proof of a complete review"; both data-check screens say "n of 6 required files listed: not a complete review" (FR: "n sur 6 fichiers requis listés : revue incomplète"); `INTEGRATION.md` diagram no longer shows a bare `DATA_QUALITY_CLEARED` |
| Stale texts (R-m6) | `export.py` comment still allowed "a non-empty list of known kinds"; this note cited "§13, A2" | corrected ("absent or `"all"`"; "§14, row A2") |

**Python verdicts that change (listed, as required):** a `completeness` of `"1_00"`, `"inf"`, `"+inf"`, `"infinity"` or
`"١٠٠"` (Arabic-Indic digits) was cleared by Python and blocked by the browser; it is now blocked by both. No other
Python verdict changes. In the validation report, `completeness_pct` of an unreadable text is now -1 instead of `NaN`.

**Changed expectations:** none. No existing test changed. New: `contract/tests/test_completeness_and_listing.py` (shared
vectors, 3,000-string reading parity, CLI output, counts) and `tests/test_listed_inputs_ui.py` (Chromium, EN and FR);
on the code of `44433eb` they give 13 failures, on this lot none.

**Known limits, deliberately not changed in 2.2 (owner's instruction):**
- *Market value against weight.* No 2.2 rule ties `policy[].current` (from which C12 derives the allocation status) to
  `policy[].marketValue`, and none checks `policy[].concentrationStatus` (C10 reads only `concentration[]`). An edited
  file can therefore triple a market value, or keep `concentrationStatus: OK` above the cap, and still be cleared
  (review probes Q4, Q5). Files written by the engine are consistent. The proposed 3.0 adds the cross-check (R-B2).
- *Very small breach.* Between about 1e-9 and 5e-7 percentage point above a limit, the engine classifies a BREACH on the
  unrounded weight but exports the weight rounded to six decimals, so its own validator rejects the file (C10, C12;
  review probe Q7, e.g. 54,000,000.10 of 120,000,000 against 45 %). This fails closed: no review is shown as cleared.
  How 3.0 treats it is in `CONTRACT-3.0-SPEC.md`.
