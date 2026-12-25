# EVI-001C — Economic Exposure Core: implementation

21 December 2026. Base `a3798fe`, branch `feat/evi-001-economic-exposure`. Specification: `EVI-001-SPECIFICATION.md`.
**Status: IMPLEMENTED and TESTED. Not accepted. Not connected to the product.**

## 1. What was added
| File | Content |
| --- | --- |
| `src/cio_agent/exposure.py` | The core: `Operand`, `AssetClass`, `written`, `evaluate`, `ExposureReport` |
| `tests/test_exposure.py` | 123 tests |
| `tests/reference/` | Unmodified oracle and vectors (EVI-001A, SHA-256 checked), JavaScript replay |

No existing source, test, contract, schema or screen was changed.

## 2. Use
```python
from cio_agent.exposure import AssetClass, Operand, evaluate, written

pe = AssetClass("Private Equity",
                Operand(written("30000000"), "portfolio.csv:4:market_value"),
                Operand(written("10"), "policy.csv:4:min_pct"),
                Operand(written("22"), "policy.csv:4:max_pct"))
report = evaluate([pe, ...], Operand("45", "config.yaml:monitoring.max_asset_class_concentration_pct"), "USD")
report.assets[0].upper.amount   # '3600000' for the bundled synthetic book (total 120,000,000)
```

## 3. Decisions
| Decision | Reason | Rejected alternative |
| --- | --- | --- |
| Operands are text; a float raises | A float may no longer be the written number | Accept `repr(float)`: correct up to 15 digits, silently wrong after |
| `Decimal`, 2000 digits, inexact operations raise | Dividing by 100 always terminates; the bound covers 10,000 operands of 256 characters, with a guard if it did not | `Fraction` (kept for the oracle, so both do not share arithmetic); integers with a scale (kept for the JavaScript replay) |
| The total is computed inside | A supplied total may be a float sum or rounded | Accept a total and compare it |
| Own arithmetic context, not `rules.EXACT` | The core loads without pandas or the rules, and can be reviewed alone | Import `rules` |
| Explicit `UNAVAILABLE` | Missing information is not zero | `None` or `0` |
| No status, no sum, no ranking | Existing classification must not change; exposures overlap | A "total exposure" figure |

## 4. Verification
macOS arm64, 21 December 2026. API credentials removed from the environment. No commit exists, so this table describes the
working tree; the SHA-256 of the tested files are kept with the logs, outside the repository.

| Check | Result |
| --- | --- |
| Supplied oracle and laboratory, rerun on a copy | 4 tests and 10 vectors pass; 15 of 15 checksums match |
| Core against the oracle | 6 reference vectors; 2,500 random fractional books (1 to 8 classes); every amount and limit identical |
| Boundaries | On the limit: 0. One step across (0.01, 0.000000005, 1e-30): exactly that step, on each side |
| Size | Operands of 256 characters; 10,000 classes |
| Refusals | Floats, exponents, separators, non-ASCII digits, trailing newline, percent above 100, inverted limits, zero total, duplicates |
| Missing information | Never an amount; the absent source is named |
| JavaScript recalculation of the serialized report | 1,500 random reports agree, some with absent numbers; 9 of 9 altered reports are named |
| Altered versions of the core | 28 of 28 caught |
| Engine beside the core, bundled synthetic book | Private Equity 3,600,000 above its maximum; the same classes are BREACH |
| `tests/test_exposure.py` | 123 passed on Python 3.11, 3.12 and 3.13 |
| Full suite, Python 3.12.8 | 1,821 passed, 0 failed, 0 skipped: 605, 297, 642 and 277 in four parallel parts |
| `ruff check .`; `pip_audit` on both requirement files | Clean; no known vulnerability |
| Wheel built from a copy and installed | The core is included and gives the same amounts |
| Contract 2.2 validator on a file with an invented `economicExposure` block | Accepted: confirms that an old reader does not check it |

Found and corrected during the work: with every value absent, each figure repeated the whole list of absent values, so the
report grew with the square of the number of classes. The total now names them once, and a test limits the size.

Commands:
```bash
python -m pytest tests/test_exposure.py -q
python -m pytest            # run here as four sets of files at the same time
python -m ruff check .
python -m pip_audit -r requirements.txt -r requirements-llm.txt
```

## 5. Limits
- Tested on macOS (arm64) only; the full suite on Python 3.12.8 only. CI has not run on this work: nothing was pushed.
- The operands come from tests and from the bundled synthetic files read as text by a test, not from the product's loader.
- The core cannot know whether a book is complete or in one currency; the caller declares it. The `currency` column of a
  user's file is ignored by the product today (audit EVI-000, finding F7), which must be settled before integration.
- The JavaScript replay and the core were written by the same author in the same session. The oracle is the independent
  reference for the formulas; it does not cover the unavailable states or the `overlap` field.
- A caller who replaces fields of the report after calculation is only detected by the replay.

## 6. Next action
EVI-001D: keep the written text of the three percentages in the loader (specification, section 10), after the owner answers:
1. Is `NOT_EXACT` the right outcome for a percentage written `1e1`, or should it be converted?
2. Is contract 2.3 approved in the form of section 11, including the rejection of a 2.2 file that carries the block?
3. Should a mismatch of currencies block the exposures before integration?
