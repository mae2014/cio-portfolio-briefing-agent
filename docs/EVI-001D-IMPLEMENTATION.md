# EVI-001D — Reading the operands from the user's files; source dates (F1) and currency (F7)

21 December 2026. Branch `feat/evi-001-economic-exposure`, after `be44f82`. Owner decisions of the same day: exponent
notation accepted through exact parsing; currency mismatches refused, no conversion; contract 2.2 unchanged until EVI-001D
is validated and 2.3 independently reviewed; F1 and F7 before any amount is shown.
**Status: IMPLEMENTED and TESTED. Not accepted. No amount is shown to users.**

## 1. What changed
| Area | Change | Files |
| --- | --- | --- |
| F7 currency | Any column whose name states a currency must hold the review currency on every row; blank or other is refused by file and row. `meta.json` `currency` likewise | `loader.check_currency` |
| F1 dates | `portfolio.csv` dated by its oldest `valuation_asof` (end of day, capped at the cutoff); other files by a date the user declares; undeclared files exported `VALID` with "date not declared, age not checked" | `server.run_engine`, `schemas.SourceRecord.as_of_basis`, `validation`, `export`, setup screen, data checks |
| Exact percentages | The loader keeps the text of `min_pct`, `max_pct` and of the concentration limit (YAML, or the `/api/run` value as typed); the rules still use the floats | `loader`, `server.json_settings` |
| Exponent notation | `exposure.percent`: `1e1` is exactly 10; finite, 0 to 100, at most 256 characters written out, exponent at most 4 digits | `exposure.py` |
| Bridge | `exposure_inputs.report(inputs)`; a limit the engine accepts but exact reading refuses (`100.00000000000000001`, limits inverted beyond 16 digits) is `UNAVAILABLE` / `INVALID`, the review is not refused | `exposure_inputs.py` |
| Five measures | The report declares `measure: CAPITAL_EXPOSURE`; the other four (potential liquidity, estimated opportunity, approved intervention, verified outcome) are named and never computed here | `exposure.MEASURES` |

Nothing calls `exposure_inputs` yet. Contract 2.2, its schema, both validators and the bundled run in `frontend/index.html`
are unchanged (the page was rebuilt around the same payload, byte for byte).

## 2. Behaviour that changes for users
- A file with a currency column in another currency, or blank, is now refused. It was accepted before.
- Uploaded files are no longer all shown as 0 h old and verified. Undated files say "date not declared".
- A declared date older than the age limit refuses the run, as it would for a dated valuation.

> **Superseded on 22–25 December 2026** (`CONTRACT-2.2-SECURITY-PATCH.md`): an undated file now stops the run (C-1),
> and `freshnessAppliesTo` fails closed (D2). Section 3 below was also inaccurate: the validators accepted *every* text
> and treated every text other than `all` as "check nothing" (contract 2.3 design review, D2).

## 3. Found on the way: contract 2.2 is inconsistent about `freshnessAppliesTo`
The JSON schema allows a list of file kinds; the Python and browser validators accept only the text `all`. A run could
therefore not mark only some files as age-checked without changing the validators. Undated files are told apart by their
status instead. To settle in the contract 2.3 review.

## 4. Verification
macOS arm64, Python 3.12.8, 21 December 2026, API credentials removed from the environment.

| Check | Result |
| --- | --- |
| `tests/test_evi001d.py` | 91 passed: dates (declared, undeclared, derived, refused), currency (5 files x 6 column spellings, blank, look-alike names, `meta.json`), exact percentages (11 spellings, 16 refusals), bridge (sample, 17 digits, exponents, out of range, inverted, changed frame), YAML and HTTP concentration text, classification unchanged |
| `tests/test_evi001d_ui.py` (Chromium) | 2 passed: a declared date reaches the review; 3 undated files read "date not declared"; EUR refused in words |
| Full suite, four parallel parts | **1,914 passed, 0 failed, 0 skipped** (699, 412, 550, 253). Existing tests unchanged except `test_exposure.py`, whose isolation test now allows the bridge |
| `ruff check .`; `pip_audit` | Clean; no known vulnerability |
| `frontend/index.html` | Rebuilt; bundled run byte-identical (15,295 bytes) |

## 5. Limits
- A declared date is the user's statement; the program cannot check it against the file's content.
- Currency columns are recognised by name. A currency written inside another column (`"1,000 EUR"`) is refused as an
  invalid number for amounts, but not detected in free text.
- One currency per review. Multi-currency books need FX rules: out of scope.
- `meta.json` written by the local application states no currency; only user datasets may.

## 6. Next action
EVI-001F, after the independent review of contract 2.3 (`EVI-001-SPECIFICATION.md`, section 11): export the report in an
optional block, replay it in both validators, then show it.
