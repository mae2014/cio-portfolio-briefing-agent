# LIQ-002 validation report (LIQ-002a, exact amounts at every monetary boundary)

**Branch and base**
- Branch: `fix/liq-002`. Base: `main` at `69581bb`.
- Date: 15 Dec 2026.
- Environment: macOS, Python 3.12.15.

**Contract**
- `contract/` is unchanged: `git diff -- contract/` is empty.
- The version stays 2.2.0.

## 1. Rule

An amount is accepted only when the float the engine uses carries **exactly** the decimal written, that is when
`Decimal(repr(float(raw))) == Decimal(raw)`. Otherwise:
- the input is refused, and the field is named;
- nothing is rounded, and no review is saved.

Classification is unchanged:
- `cash < floor` gives CONSTRAINT;
- `cash == floor` gives OK;
- there is no epsilon.

## 2. Boundaries covered

| Boundary | Where | Evidence |
| --- | --- | --- |
| CSV monetary columns | `loader.exact_money`, `_numeric` | `tests/test_liq002_ingestion.py`: 53 cases, including a 50,000-case sweep and a test that a refused run saves nothing |
| YAML `monitoring.liquidity_floor` | `loader._yaml_money`, which reads the scalar as written in the YAML node | `tests/test_liq002_boundaries.py`: exact and refused values; other settings unchanged; negative-floor message kept |
| HTTP `/api/run` | body read with `parse_float=Decimal`; `server._money` | raw-body tests through `make_server`; installed-package smoke test (§4) |
| Browser setup form | `setup.js` `decScale`: the unit is applied to the digits; `floorText()` is sent as a string | Node test of `decScale`; Playwright test: 2.007 m sends `"2007000"`, and reopening shows `2.007` with the million unit |

## 3. Quality gate (`make check`: pytest, Ruff, pip-audit)

**First run** (kept with the review evidence): **1 failed, 1,589 passed**, Ruff not reached.
- Failing test: `test_server.py::test_bad_requests_are_rejected_before_the_engine[-out of range]`.
- Cause: the new HTTP path returned `values must be >= 0` for a negative floor, a regression of the error message.
- Fix: `server._money` now returns the existing `Setting out of range: liquidity_floor`.
- The test was not modified.

**Removed churn:** the rebuilt page had regenerated the bundled sample run. `frontend/index.html` was rebuilt from
HEAD's own bundled run, so its `BUNDLED` line is now byte-identical to HEAD. Its diff holds only the `setup.js` change.

**Second run** (kept with the review evidence): **1,590 passed, 0 failed, 0 skipped** (9 min 14 s); Ruff "All checks passed!"; pip-audit "No known vulnerabilities found"; exit 0.

## 4. Installed package

1. A wheel was built from a copy of the tree: `cio_portfolio_briefing_agent-1.0.0rc3-py3-none-any.whl`, SHA-256
   `beded8fe…b4d6c9`.
2. It was installed in a fresh virtual environment (Python 3.12.15). Runs used `python -I`.
3. `scripts/check_installed.py` printed PASS for each of its 6 steps: package resources, HTTP frontend, financial review,
   decision recording, restart and integrity, installed product acceptance.

LIQ-002 HTTP smoke test on the installed package (kept with the review evidence). The opening cash is 8,750,000.

| Floor sent | HTTP | Status | Floor saved | New review |
| --- | --- | --- | --- | --- |
| `8750000.0` (number) | 200 | OK | 8750000.0 | 1 |
| `"8750000.0"` (text, as the browser sends) | 200 | OK | 8750000.0 | 1 |
| `8750000.01` | 200 | CONSTRAINT | 8750000.01 | 1 |
| `"2007000"` (2.007 m from the form) | 200 | OK | 2007000.0 | 1 |
| `9007199254740993` | 400 | — | — | 0 |
| `NaN` | 400 | — | — | 0 |
| `"1e3"` | 400 | — | — | 0 |
| `-0.01` | 400 (`Setting out of range`) | — | — | 0 |

## 5. Requested checks

- **Legacy API compatibility.** Python callers passing a float are unchanged. `json_settings` keeps every other setting
  as a float. A JSON number or a string is accepted for the floor.
- **Historical settings restoration.** A saved floor is reopened by exact decimal scaling (`decScale(saved, −power)`).
  If that fails, the previous division is used, so legacy floors are shown as saved.
- **Non-finite values.** NaN, Infinity and −Infinity are refused at HTTP, in YAML (`.nan`, `.inf`) and in CSV.
- **Fail-closed persistence.** Every refusal happens before the engine runs. Tests and the smoke test show 0 new
  reviews, and `settings.json` keeps the numeric floor that was run.
- **Misleading successful reviews.** No refused input produces HTTP 200 or a saved review. Rounding to a nearby value,
  which used to happen, is now impossible.

## 6. Final gate result

`make check` exit 0: 1590 passed, 0 failed, 0 skipped, Ruff clean, no known vulnerabilities (pip-audit on `requirements.txt` and `requirements-llm.txt`). The pre-push hook reruns the same gate on the committed tree.

## 7. Known limitations

- **Precision.** LIQ-002a is not native arbitrary precision. An amount that a float cannot carry exactly is refused,
  not kept. Native Decimal and additive `…Text` fields belong to LIQ-002b (contract 2.3), which is not started.
- **Percentages.** Percentage fields are unchanged (GAP-16).
- **Display.** The browser uses `Number()` to display very large amounts. What is sent is the exact text.
- **Saved reviews.** Reviews saved before LIQ-002 with an odd binary floor, for example 2007000.0000000002, reopen as
  saved. They are not rewritten.
- **Merge.** The branch is not merged into `main`.
