# Contract 3.0.0, lot 1: validators, schema and shared cases

29 December 2026. Branch `feat/evi-001-economic-exposure`, on top of `32b8c01`. Synthetic data only.

**Owner's decision.** Gate G1 accepted on 29 December 2026: the specification at
`32b8c01e7977b780bdda3acdbf3f333427d9b677`, and lots 2.2 A-E1, A-E1R and A-E1S as a working base, with their documented
limits. Lot 1 only is authorised. This is neither a merge authorisation nor permission to use confidential client data.
The text of `CONTRACT-3.0-SPEC.md` is left exactly as accepted; its header still reads PROPOSED.

Status of this lot: IMPLEMENTED and TESTED. Not REPRODUCED by another reader, not ACCEPTED.

## 1. What is delivered

| Item | File |
| --- | --- |
| Schema, closed at every level | `contract/run_output.v3.schema.json` |
| Python validator | `src/cio_agent/contract_v3.py` (`python -m cio_agent.contract_v3 FILE`) |
| JavaScript validator of the page | `frontend/src/contract_v3.js`, in `frontend/index.html` |
| Shared cases and mutations | `contract/cases/v3/` (334 cases), `contract/cases/history/` (8 earlier files) |
| Installed package | the module, the 2.x rules and both schemas; checked by `scripts/check_installed.py` |
| Mutation check of the two validators | `scripts/mutate_contract_v3.py` |
| Pinned currency list | `contract/iso4217.json` (176 codes; List One of 17 September 2026) |

Unchanged, byte for byte since `21130b4`: `contract/validate_contract.py` and `frontend/src/contract_rules.js`. The 3.0 reader
calls them for 2.x files. No existing test was modified. The engine still writes 2.2.0.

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

A finite set of tests does not prove the absence of a fault.

## 4. Readings of the text to confirm

The specification fixes no code for these situations. The choice made is the refusing one, the same in both validators.

| Situation | Choice |
| --- | --- |
| A limit text above 100 whose double is 100 (`100.000000000000001`), given as `text` instead of `INVALID` | `CROSS_CHECK` |
| `manifest.configSha256` absent with a `config:` pointer, or present without one | `STRUCTURE`, or `UNKNOWN_KEY` |
| An omitted lexeme with another cause than `TOO_LONG` | `REFUSAL_UNJUSTIFIED` |
| An empty `inputs[]` | `INPUT_SET` |
| JSON nested beyond 500 levels, or not UTF-8 | `UNREADABLE` |
| An undated input whose hash also fails | status `UNDATED`; both clearance codes |
| `reporting.currencyList.published` not `YYYY-MM-DD` | `TEXT_RULE` |

## 5. Gaps found, not closed here

They need a decision, because closing them changes the accepted text.

1. **A hidden decimal in a displayed market value.** `CROSS_CHECK` compares doubles. A market-value `text` of
   `30000000.000000001` for the number `30000000` is accepted, although every amount is calculated from 30,000,000.
   Proposal: require the canonical text of the number.
2. **Values that the schema refuses and the validators accept**, as in 2.2: `exceptions[].category`, `materiality` and
   `detected`, `reviewQueue[].state` (a file saying `APPROVED` there is accepted), `artifacts.briefingSha256`,
   `inputs[].schema` other than `INVALID` (blocked, not rejected). Section 8 gives them no code. Proposal: decide before
   lot 2, which deals with approvals.
3. **2.2 only:** a time with 60 seconds or more (`14:00:75`) is C08 in Python and accepted by the browser. 2.x files keep
   the 2.2 reading, so the 3.0 reader inherits this one difference between its two sides.
4. **ISO list.** SIX's site is not reachable from the build machine: the codes come from a verbatim public snapshot and
   were compared with a second one. Amendment 180 is the latest shown by SIX on 29 December 2026; the list file itself
   states only its date.

## 6. The page

It checks a file of any version before opening it. A 3.0.0 file is checked and its verdict given, but it is not displayed:
the approved wording and the `WITHHELD` screens belong to lot 4. A 2.x file with an input of status `VALID` opens as
blocked (O-2). No catalogue text was added.
