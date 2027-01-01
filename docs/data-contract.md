# Data contract and operating assumptions

All files are **required**. Text is UTF-8, CSV uses a header row, numeric percentages use `25.0` for 25% (not `0.25`), and dates use ISO `YYYY-MM-DD`.

`data_manifest.json` must enumerate exactly the other six input files, each with a declared `source`, `owner`, timezone-aware `as_of`, `classification` (`SYNTHETIC`, `CONFIDENTIAL`, or `RESTRICTED`) and lowercase hex `sha256`. Classifications must match the manifest classification. File contents must match SHA-256 declarations or execution is blocked. This detects file changes; it does not prove the source itself is truthful.

**Reference CLI safety boundary:** only `SYNTHETIC` manifests and `meta.json.dataset_type = synthetic_demo` are accepted. Confidential/production data are intentionally rejected until institution-specific storage, access controls and governance are implemented.

| Input | Required columns |
| --- | --- |
| `portfolio.csv` | `asset_class`, `market_value`, `period_return_pct`, `benchmark_return_pct`, `valuation_asof` |
| `policy.csv` | `asset_class`, `target_pct`, `min_pct`, `max_pct` |
| `liquidity.csv` | `period`, `expected_inflows`, `expected_outflows`, `notes` |
| `managers.csv` | `manager`, `asset_class`, `status`, `watchlist`, `update`, `action`, `owner`, `due_date` |
| `compliance.csv` | `exception_id`, `category`, `description`, `policy_limit`, `observed_value`, `materiality`, `status`, `owner`, `due_date`, `source_ref` |
| `meta.json` | `dataset_type`, `verified`; optional `policy_version`, `performance_method` |

## Validation and formulas

- Market values are nonnegative and expressed in **one configured currency**. Shorts and derivative look-through are out of scope.
- **Currency columns are read, never ignored (EVI-001D).** A column of any input file whose name states a currency
  (`currency`, `Currency`, `ccy`, `base_currency`, `devise`, ...) must hold the review's currency on every row; a
  different or blank value refuses the file by name and row. `meta.json` may state `currency`, with the same rule.
  Nothing is converted.
- **File dates (EVI-001D).** In the local application, `portfolio.csv` is dated by its oldest `valuation_asof` (end of
  that day, never after the cutoff). The user declares the date of each other file on the setup screen. **An undeclared
  date stops the run** (decision C-1, 22 December 2026): contract 2.2 cannot say "date unknown", because `asOf` is a
  required timestamp, so the engine refuses with "date not declared: this review cannot be cleared" instead of exporting
  the file as received at the cutoff. A declared date after the cutoff, or older than the age limit, also refuses the run.
  The proposed contract 3.0 is to carry an explicit unknown date instead.
- **Every input is age-checked (contract 2.2, D2).** `validationPolicy.freshnessAppliesTo` is valid only when absent
  (meaning `"all"`) or the text `"all"`. Any other value, **every array included** (`["meta"]`, even a list of all six
  kinds), `"none"`, `""`, a number or `null`, is a structure error `FRESHNESS_SELECTOR_INVALID` in the schema, the Python
  validator and the browser rules alike. Before the patch the two validators read any text other than `"all"` as "check
  nothing" (fail-open). An array of kinds, briefly accepted in `1245955`, still exempted the unlisted kinds and was
  withdrawn (L3-5, lot A-E1R, 27 December 2026). The engine always writes `"all"`.
- **Historical limit: incomplete manifests (contract 2.0 to 2.2).** The validators do not require each of the six inputs
  to be listed in `inputs[]`. A file that lists only `portfolio.csv` passes the structure and consistency checks and can
  read `DATA_QUALITY_CLEARED`. That result proves the listed inputs passed; it is **not proof of a complete review**, and
  no screen or report may present it so: the validator prints "n of 6 required files listed" with the verdict, and both
  data-check screens show it (A-E1S). The engine always lists all six inputs. The proposed contract 3.0 rejects an
  incomplete input set (B1).
- **Completeness text (contract 2.2, A-E1S).** An optional `inputs[].completeness` is read as Python's `float()` and as
  JavaScript's `parseFloat()` would read it, and the lower value is kept, in both validators; below 100, or unreadable,
  the input is PARTIAL. The engine never writes it.
- Asset classes in portfolio and policy must match one-to-one; duplicates fail.
- For each asset class: `0 ≤ min_pct ≤ target_pct ≤ max_pct ≤ 100`; target weights must total 100%.
- Current allocation `% = 100 × asset-class market value / total market value`.
- Drift is `current allocation − policy target`, measured in percentage points.
- BREACH: current weight outside `[min_pct, max_pct]`.
- CONCENTRATION BREACH: current weight above `max_asset_class_concentration_pct` (single global cap in this prototype, not a look-through exposure calculation).
- WATCH: weight within a configurable number of percentage points of either bound, including the bound itself.
- Liquidity starts with the market value of the configured cash class, at the data cutoff. That opening balance is tested against the floor like every later date: below it is a CONSTRAINT, a Liquidity finding (`LIQ-OPENING`) and a decision for the committee, whatever later inflows bring. Projected cash then adds each period's expected inflows and subtracts outflows **cumulatively**. Below the configurable minimum is a CONSTRAINT.
- Liquidity amounts are added, scaled and compared with the floor in **exact decimal arithmetic**, on the decimals written in the files: no tolerance, no rounding to cents. A balance exactly on the floor is not below it (`0.3 − 0.1` against `0.2` is equal); any shortfall, one cent or 0.001, is a CONSTRAINT. Exact for amounts of up to 15 significant digits (for example 9,999,999,999,999.99); beyond that the CSV reader has already approximated the amount. Exported amounts are the exact values converted once to the nearest double. For a 2.2 file the contract validators replay that computation exactly, with no tolerance: a contradiction of any size is rejected. The opening cash must equal the market value of the cash sleeve named by `liquidityOpening.assetClass`. Files older than 2.2 keep the legacy ±0.01 checks and warning W07. Full statement: `docs/LIQ-001-SPEC.md`.
- Liquidity stress (optional `stress.scenarios` in the config): for each scenario, every forecast inflow is multiplied by `1 − inflow_haircut_pct / 100` and every outflow by `outflow_multiplier` (0–10), then cash is projected cumulatively from the same starting balance. Reported: lowest projected cash and its period, first period below the floor, funding gap `floor − lowest cash` when below the floor, else 0. The opening balance at the data cutoff counts as the first point of every scenario. With multiplier 1 and haircut 0 the path equals the base projection.
- Open compliance exceptions sort by user-provided materiality (High, Medium, Low), then due date. The engine does not infer root causes or determine legal severity.
- Reported asset-class excess returns are `period_return_pct − benchmark_return_pct`. **No consolidated portfolio return or time-weighted return is calculated.**

## Provenance and limitations

All figures originate in the provided files; external reconciliation is not performed. `meta.json: verified: true` is only a **source claim**, not verification by this program. `source_ref` is retained as plain text, not dereferenced or authenticated. The program rejects missing/stale valuations, but cannot independently establish valuation accuracy or source authenticity.

No live custodian, market-data, portfolio-management, compliance or settlement connectors are present. The CLI has no write access to financial systems and no transaction functions. Real systems require identity, permissions, approvals, event logs, reconciliations, security controls and institutional validation.

## Output contract

The run export (`run_output.json`) is specified in `contract/run_output.schema.json` and validated by `contract/validate_contract.py`. Mapping, states and trust boundaries: [INTEGRATION.md](INTEGRATION.md).
