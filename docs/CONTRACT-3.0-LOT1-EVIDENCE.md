# Contract 3.0.0, lot 1: validators, schema and shared cases

29 December 2026. Branch `feat/evi-001-economic-exposure`, on top of `32b8c01`. Synthetic data only.

**Owner's decision.** Gate G1 accepted on 29 December 2026: the specification at
`32b8c01e7977b780bdda3acdbf3f333427d9b677`, and lots 2.2 A-E1, A-E1R and A-E1S as a working base, with their documented
limits. Lot 1 only is authorised. This is neither a merge authorisation nor permission to use confidential client data.
The text of `CONTRACT-3.0-SPEC.md` is left exactly as accepted; its header still reads PROPOSED.

Status of this lot: IMPLEMENTED and TESTED. Not REPRODUCED by another reader, not ACCEPTED.

**Directive F (owner, 29 December 2026).** The counter-review of `3d5ee07` found it BLOCKED on one point. The owner kept
`3d5ee07` and asked for one corrective commit on top of it, with no merge and no lot 2. That commit fixes point 1
(section 5.0), applies points 3 and 4, and records points 2 to 4 as amendment A1 of the specification (section 16 of
`CONTRACT-3.0-SPEC.md`). The text accepted at gate G1 stays visible and unchanged, with short pointers to section 16.
Point 6 is documented in section 5, not fixed. Sections 1, 3, 4, 5 and 7 below are updated to match. Status after this commit:
IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED.

## 1. What is delivered

| Item | File |
| --- | --- |
| Schema, closed at every level | `contract/run_output.v3.schema.json` |
| Python validator | `src/cio_agent/contract_v3.py` (`python -m cio_agent.contract_v3 FILE`) |
| JavaScript validator of the page | `frontend/src/contract_v3.js`, in `frontend/index.html` |
| Shared cases and mutations | `contract/cases/v3/` (577 cases), `contract/cases/history/` (8 earlier files and 11 2.x cases) |
| Installed package | the module, the 2.x rules and both schemas; checked by `scripts/check_installed.py` |
| Mutation check of the two validators | `scripts/mutate_contract_v3.py` |
| Pinned currency list | `contract/iso4217.json` (176 codes; List One of 17 September 2026) |

Unchanged, byte for byte since `21130b4`: `contract/validate_contract.py` and `frontend/src/contract_rules.js`. The 3.0 reader
calls them for 2.x files. No existing test was modified. The engine still writes 2.2.0.

Directive F added 243 cases: 23 written for points 3 and 4, and 220 taken from the case library of the other lot 1
implementation (`5e4f600`, kept as a git bundle outside this repository). The 220 keep their hand-written expectations
and fit this version's readings. 209 are 3.0.0 cases in `contract/cases/v3/cases.json`, on that library's base
(`base_5e4f600.json`); 11 are 2.x cases in `contract/cases/history/cases_2x.json`. Twelve of its cases were left out:
- 5 contradict this version's readings: a byte order mark, readings 2 and 7, and W04 on UNDATED twice (section 7);
- 2 are the 2.x differences of section 5;
- 3 depend on O-4 or the exact weight, which belong to lot 3;
- 2 duplicate an existing test (a top-level text or array).

The JSON schema's timestamp and SHA-256 patterns now end in `(?![\s\S])` instead of `$`. In Python's `re`, `$` also
matches before a final newline, so python-jsonschema accepted `"…UTC\n"`; the browser does not. The other `$` patterns
of the schema (decimal text, day, currency code, completeness) keep that Python quirk. Both validators already refuse
those values, so only a reader that uses the schema alone would differ.

## 2. Acceptance groups of the lot

| Group | Where | Result |
| --- | --- | --- |
| 2 selector, 3 versions and reading, 5 missing block, 9 mutations, 10 key order and reasons, 11 cross-checks | `cases.json`, `test_contract_v3.py` | pass, same whole list of codes in both validators |
| 4, reader part | `test_contract_v3_history.py` | pass: reports identical to the 2.2 ones, but for the listed differences of section 9 |
| 16 | `test_contract_v3.py`: one set of keys in the schema and both validators; `index.html` rebuilt | pass |
| 17 | 26 rejected cases of `test_rules_js_parity.py`, relabelled, with a hand-written list each | pass |
| Beyond the lot: inputs of 1, states of 6, pointers of 13 | `cases.json`, `test_contract_v3.py` | pass, for what a file alone can show |

Left to lot 3 by the accepted order: C10 and C12 on the exact weight and the cases that depend on it (group 20 (a)), the
re-read of the source files (`SOURCE_MISMATCH`), and everything the engine writes. C10 and C12 make the 2.2 comparison here.

## 3. Checks made once, outside the suite

- 12,000 accepted files, each altered at random in one to three places (seed 20261229): no disagreement in state, stage,
  codes, warnings, failing inputs or fault paths.
- 3,000 random coherent books of 2 to 12 classes, block written by `cio_agent.exposure`: all accepted by both. This is not
  group 8 (10,000 engine reports, 20,000 totals), which belongs to lot 3.
- Every document that the existing 2.2 tests submit and 2.2 rejects (70 with their inputs), relabelled 3.0.0: all rejected
  by both; those that a numbered rule rejects in 2.2 are rejected by that rule or by C08, which now runs first.
- 169 mutations of the two validators: all detected; both unmutated controls survive. The first run left seven survivors,
  on four conditions; four shared cases were added for them.

Directive F, on the corrective commit:
- Mutation check, extended to the new rules: 200 mutations of the two validators and the schema, all detected; the
  three unmutated controls survive. It now also reads the 11 2.x cases, and seven schema mutations are judged by the
  schema tests. One earlier line now targets the new market-value check, since the condition it removed was replaced.
- Fuzz with a fixed seed (20261229): 20,000 files altered at random in one to three places. They start from the 3.0.0
  bases and the 2.x history files: 4,967 of version 3.0.0, 8,429 of 2.2.0, 4,946 of 2.1.0 and 1,611 of 2.0.0. No Python
  exception. No disagreement on any 3.0.0 file. 147 disagreements on 2.x files, all read by the unchanged 2.2 rules:
  - 70 have the same verdict, codes and warnings on both sides and differ only in error paths or notes;
  - 77 differ in verdict or codes, all in the classes of section 5 (5.1).
- Cross-check of `evidence/lot-1/cross-check/`, run again on this tree:
  - this version's 577 cases: no mismatch with their expectations and no difference between Python and the browser;
  - the other implementation's 243 cases: Python and the browser differ only on the two 2.x stress-path cases of
    section 5. The Python crash on an `inputs[].file` that is an object is gone.

A finite set of tests does not prove the absence of a fault.

## 4. Readings of the text, decided

The specification fixes no code for these situations. The choice made is the refusing one, the same in both validators.
The owner accepted all seven by directive F (point 2), recorded in section 16.1 of the specification.

| Situation | Choice |
| --- | --- |
| A limit text above 100 whose double is 100 (`100.000000000000001`), given as `text` instead of `INVALID` | `CROSS_CHECK` |
| `manifest.configSha256` absent with a `config:` pointer, or present without one | `STRUCTURE`, or `UNKNOWN_KEY` |
| An omitted lexeme with another cause than `TOO_LONG` | `REFUSAL_UNJUSTIFIED` |
| An empty `inputs[]` | `INPUT_SET` |
| JSON nested beyond 500 levels, or not UTF-8 | `UNREADABLE` |
| An undated input whose hash also fails | status `UNDATED`; both clearance codes |
| `reporting.currencyList.published` not `YYYY-MM-DD` | `TEXT_RULE` |

## 5. Gaps found

### 5.0 Closed by directive F
1. **Point 1, an input file name that is an object or a list (2.x files).** The 3.0 reader counted the listed files
   with the 2.2 helper, which stops on such a value, so Python raised an exception. The browser gave REJECTED
   `STRUCTURE`. Python now counts as the browser does: REJECTED, stage 3, `["STRUCTURE"]` on both sides, in 2.0.0, 2.1.0
   and 2.2.0 (`{}`, `[]`, an object, a list). `contract/validate_contract.py` is unchanged.
2. **Point 3, a hidden decimal in a displayed market value (3.0.0).** The `text` of `marketValue` must now be the exact
   canonical writing of the number, otherwise `CROSS_CHECK` (stage 8b). `30000000.000000001` for 30,000,000 is refused,
   and so is `30000001`. Correct large and fractional values pass (25000000000000.125, 4503599627370495.5, 1e20 and
   others). A file whose own number is written `30000000.000000001` or `3e7` holds the double 30,000,000 and passes with
   the text `30000000`.
3. **Point 4, values the schema refuses (3.0.0).** `exceptions[].category`, `materiality` and `detected`,
   `reviewQueue[].state` (only `PROPOSED`), `artifacts.briefingSha256` and `inputs[].schema` (other than `VALID` or
   `INVALID`) now give `STRUCTURE` at stage 3. Each has at least one case. No rule C01 to C15 covers them: C08 reads the
   cutoff, `inputs[].asOf`, `manifest.generated` and `runs[].started`; C09 the severities and statuses; C13 the manifest
   and input hashes. One test checks that the schema, Python and the browser accept exactly the same values, value by
   value for the patterns. `inputs[].schema: INVALID` stays a clearance matter (`INPUT_SCHEMA_INVALID`, blocked).
   `exceptions[].detected` is checked for form only, as the schema does: a time with 75 seconds there passes.

### 5.1 Known 2.x differences between the two sides, not fixed (point 6)
2.x files are read by the 2.2 rules of `21130b4`, unchanged on both sides (their hashes are pinned by a test). These
differences therefore existed at `21130b4`, in the versions shown. `test_documented_2x_differences_between_the_two_sides`
pins each one and fails if one disappears.

| Case | Versions | Python | Browser | Named in directive F |
| --- | --- | --- | --- | --- |
| A time with seconds above 59 (`14:00:75`) | 2.0.0 to 2.2.0 | `C08` | accepted | yes |
| An exception severity named `toString` or `__proto__` | 2.0.0 to 2.2.0 | `C09` | accepted | yes |
| `false` in place of a 0 figure of a stress path | 2.2.0 (exact replay) | read as 0, accepted | `C14` | yes |
| A stress scenario figure (`inflows`, `outflows` or `netFlow`) missing from `path[]` | 2.0.0 and 2.1.0 only | `C14` | accepted | no |
| A time ending in a newline (`"…UTC\n"`) | 2.0.0 to 2.2.0 | accepted (`$` before a final newline) | `C08` | no |

**Stress scenario gap, owner's decision (29 December 2026).** It affects 2.0.0 and 2.1.0 files, when `inflows`,
`outflows` or `netFlow` is missing from `path[]`. 2.2.0 and 3.0.0 files are not affected: a missing figure gives `C14`
on both sides in 2.2.0 and `STRUCTURE` on both sides in 3.0.0. Its correction will be a small separate lot, before G4.
The same 2.0.0 and 2.1.0 path also differs when the figure is present but is a text that the browser's arithmetic turns
into `NaN` (a word) or into the expected value (`"200000.0"`); the test pins one such case, and the separate lot covers
it with the rest.

**W04 on an undated 2.x input, owner's decision (30 December 2026; specification §18.2).** Not a difference between
the two sides: Python and the browser agree. It is a difference between 2.x and 3.0.0 files, listed here with the other
2.x entries as the owner asked. In a 2.x file an input declared `VALID` that O-2 makes undated gets no W04, on both
sides, as at `21130b4`; a 3.0.0 file gives W04 there (§17.3). The owner's words: « La lecture W04 pour les fichiers 2.x
(§17.3) devient ma décision. » Nothing changes: the file is already `BLOCKED_DATA_QUALITY`, with that input in `failing_inputs`, so the verdict
is right. Pinned by `a2-2.2-o2-undated-valid-inputs-no-w04` and `a2-2.1-o2-undated-valid-inputs-no-w04`.

In 2.0.0 and 2.1.0, `false` in place of a non-zero figure gives `C14` on both sides. The last two rows came from question
(a) and from the directive F fuzz; they are listed here as the directive asks for the others, without a fix.

### 5.2 Still open
1. **ISO list.** SIX's site is not reachable from the build machine: the codes come from a verbatim public snapshot and
   were compared with a second one. Amendment 180 is the latest shown by SIX on 29 December 2026; the list file itself
   states only its date.
2. **Free-text declared status (remark, open; not changed).** In a 3.0.0 file the declared `status` of an input is a
   free string (the schema has no enumeration). A status such as `"X"` is accepted, with W04 when the computed status
   differs. Nothing was changed. The coordinating session will raise it with the owner.

## 6. The page

It checks a file of any version before opening it. A 3.0.0 file is checked and its verdict given, but it is not displayed:
the approved wording and the `WITHHELD` screens belong to lot 4. A 2.x file with an input of status `VALID` opens as
blocked (O-2). No catalogue text was added.

## 7. Three questions asked with directive F (answered; nothing changed for them)

**(a) A 2.1.0 stress path without `inflows`.** Python gives REJECTED `C14`, the browser accepts the file. It exists at
`21130b4`, because the 2.2 rules are unchanged since then. It affects 2.0.0 and 2.1.0 files when `inflows`, `outflows`
or `netFlow` is missing from `path[]`; 2.2.0 and 3.0.0 files are not affected. Section 5.1 records it as not named in
directive F, and the owner's decision: a small separate lot before G4.

**(b) A file that starts with a byte order mark.** The specification does not settle it. Section 2.5 says both
validators refuse "non-standard JSON" as `UNREADABLE`, and names non-finite numbers, overlong integers, deep nesting
(reading 5) and bytes that are not UTF-8. It never names a byte order mark. RFC 8259, section 8.1, says a writer MUST
NOT add one and a reader MAY ignore it. So refusing it and accepting it both fit the text. Here, both validators accept
one leading mark (`utf-8-sig` in Python, `TextDecoder` in the browser) and refuse two. The other implementation refused
it as `UNREADABLE`. The case was not imported. A decision would settle it. **Settled by amendment A2 (§17.2 of the specification):** one
leading mark accepted, two refused.

**(c) W04 on a 3.0.0 input whose status is `UNDATED`.** Section 2.3 says a 3.0.0 file obeys every 2.2 rule "except
those this document replaces: C08 and W03 for `asOf: null`, W04 for the `UNDATED` status (section 3.4)". Section 3.4
defines `UNDATED` as a computed status, and says nothing of W04. The plainest reading of section 2.3 is that W04, "declared
status differs from computed", no longer applies to an `UNDATED` entry. This version still gives W04 there when the
declared status is not `UNDATED`: an input with `asOf: null` declared `VERIFIED` gets W04 ("declared VERIFIED, computed
UNDATED") as well as `INPUT_DATE_UNKNOWN`. An entry declared `UNDATED` gets no W04. The other implementation gave no
W04 for an `UNDATED` entry, which follows section 2.3 more closely. Directive F does not name it, so nothing was changed. Two cases of the other
library differ only by this warning and were not imported. A decision would settle it. **Settled by amendment A2 (§17.3
of the specification):** W04 stays emitted; no code changed.
