# Run-output contract 3.0.0: specification

**Status: PROPOSED.** Not reviewed, not accepted. Written 25 December 2026 (lot A-E2) from the reprise plan of
22 December 2026, §4 (`cio-security-review/REPRISE-2026-12-22/REPRISE-PLAN-AND-DESIGN.md`, outside this repository), and
from the contract 2.3 design review of 21 December 2026 (`cio-evi-audit/contract-2.3-review/CONTRACT-2.3-DESIGN-REVIEW.md`,
also outside it). It awaits a **separate, read-only review** (decision L-3) and then the **owner's acceptance**. No 3.0
code may be written before that acceptance (plan §4.4). Nothing here changes contract 2.2, which stays in force.

The owner accepted on 22 December 2026 the plan's recommendations as a batch (G-1): a major version 3.0.0, and the 2.2
security patch first (`CONTRACT-2.2-SECURITY-PATCH.md`, lot A-E1). This document turns §4 of the plan into rules. Where
the plan and the review leave a value open, it is marked **open** and is not decided here.

Words: MUST and MUST NOT are requirements. "Validators" means both the Python validator (`contract/validate_contract.py`
or its 3.0 successor) and the browser rules (`frontend/src/contract_rules.js` or its successor), with the same codes.

## 1. Why a major version

- 2.x readers check only the major version (review H1, H2). A 2.2 reader given a 2.3 file would accept it, ignore any
  new block and keep computing freshness from an invented `asOf`.
- With **3.0.0**, every unmodified 2.x reader refuses the file ("Expected major version 2") instead of certifying content
  it cannot read. This fails closed (OD-3, OD-4).
- The label 2.3.0 stays reserved for LIQ-002b (`LIQ-002-SPEC.md`), so there is no clash (OD-5).

## 2. Version (OD-4, review H2)

- `contractVersion` MUST be a JSON string matching `^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$`.
- Supported set: {`2.0.0`, `2.1.0`, `2.2.0`, `3.0.0`}.
- Anything else, including a number, `"2.3"`, `"2.3.0.1"`, `"02.3.0"` and `"2.99.0"`, is refused with
  **`UNSUPPORTED_VERSION`**, checked before any other rule, and MUST NOT crash either validator (review run V).
- 2.x files keep their 2.x rules (including the D2 patch) when read by a 3.0 reader.

## 3. Inputs and dates (OD-1, OD-3, D1, D2, D4)

### 3.1 Fields of `inputs[]`
| Field | Rule |
| --- | --- |
| `asOfBasis` | required; one of `FILE` (read from the file, e.g. `portfolio.csv`'s oldest `valuation_asof`), `DECLARED` (stated by whoever supplied the file), `GENERATED` (written by the workspace itself, e.g. `meta.json`), `NOT_DECLARED` |
| `asOf` | a timestamp; `null` **only and always** with `NOT_DECLARED`. An invented timestamp (date of receipt, cutoff) is forbidden |
| `freshness` | an hours text; `null` only and always with `NOT_DECLARED` |

### 3.2 Freshness computed by the validators
`freshnessStatus` is one of:
- `PASS` / `FAIL`: from `asOf` against the cutoff and `freshnessMaxH`, for `FILE` and `DECLARED`;
- `UNKNOWN`: when `asOf` is `null` (`NOT_DECLARED`). UNKNOWN is never PASS and never EXEMPT;
- `EXEMPT`: only for `GENERATED`, decided by type and origin (the workspace's own `meta.json`), **never by a selector**
  (D4: today `meta.json` is exported as DECLARED and VERIFIED at 0 h).

### 3.3 The selector is removed (D2)
`validationPolicy.freshnessAppliesTo` does not exist in 3.0.0. Its presence in a 3.0 file is a structure error.

### 3.4 Clearance of the review (OD-1)
- A report-level `inputsCleared` (boolean) and `inputsClearanceCodes` (array) are exported and recomputed by both
  validators.
- `inputsCleared: false` with `INPUT_DATE_UNKNOWN` when any required input is UNKNOWN; with `INPUT_STALE` when any is
  FAIL. Both codes may appear.
- `inputsCleared: false` **blocks review clearance** (the validators' `DATA_QUALITY_CLEARED` is never reached). Under 3.0
  an undated file no longer stops the run (as C-1 does under 2.2): the review is produced, marked and not clearable.
- Wording: "declared date" is never presented as corroborated source truth.

## 4. The exposure block (R1, OD-7, OD-13, E1–E3)

### 4.1 Presence and state
- `economicExposure` is **required** in 3.0.0. A 3.0 file without it is rejected (review §9 test 5).
- `status` is one of:
  - `CALCULATED`: figures present, replayed by the validators;
  - `NOT_CALCULATED`, with a stable `code`, for admissible inputs outside the core's limits (an asset-class label over 200
    characters, more than 10,000 classes). There is no figure and no zero, and **the review is not refused for this
    alone** (R1; the accepted rule "no file accepted today may be refused because of exposures");
  - `WITHHELD`, with `codes`, when `inputsCleared` is false. There is no actionable amount, whatever the arithmetic.

### 4.2 Measure and shape
- `measure` const `CAPITAL_EXPOSURE`; `additive` const `false`; `method` const `evi-exposure/1`. The four other measures
  (potential liquidity, estimated opportunity, approved intervention, verified outcome) never appear in this block.
- The block is closed (`additionalProperties: false`). No key named `total`, `sum`, `net` or `aggregate` holds an
  exposure (E1). The portfolio value is `portfolioTotal`.
- Per class and figure:
  - `amount` is canonical decimal text (no `1.0`, `01`, `-0`, `1e1`); never a JSON number; never `null`;
  - `limitAmount` (the minimum, maximum or cap as money, E3) is distinct from `limitPct`;
  - an `UNAVAILABLE` figure has **no** `amount` key and carries a `reason` from a closed list, never 0;
  - `overlap` and `totalUnknown` are explicit booleans;
  - the tolerance of the rules is disclosed (a positive figure beside WATCH or OK reads "within the rule's tolerance").
- Length bounds: operands at most 256 characters; figures at most a stated bound (the review suggests 1,024; **open**),
  the same constants in the schema and both validators (M2).

### 4.3 Presentation (OD-13, E2)
- Approved words only: EN "above maximum", "below minimum", "above concentration cap"; FR "au-dessus du maximum",
  "en dessous du minimum", "au-dessus du plafond de concentration".
- Never loss, gain, saving, cash available, at risk, trade size, opportunity, to buy, to sell.
- Amounts are shown without a sign; no sum, net or average across classes, figure kinds or measures, anywhere (screen,
  briefing, export, CSV).
- Each figure is formatted from its text, never from `Number()`. `UNAVAILABLE` is shown with its reason, never as 0, a
  blank or a dash. `overlap: true` is shown beside both figures of the class.
- Each figure states that it is relative to the policy at the valuation date and is not a trade size or realisable cash.

## 5. Currency (OD-6, C1, C2)

- One currency per review: trimmed, upper case, from a **pinned ISO 4217 list held in the repository** (no network).
- `reporting.currency`, `economicExposure.currency` and every detected source currency column MUST be equal; otherwise
  the run is refused (the loader already refuses a column in another currency, EVI-001D F7).
- With no currency column, the display says "declared review currency", never "confirmed".
- No FX conversion and no aggregation across currencies.

## 6. Operands and provenance (OD-8, OD-9, OD-11, P1–P4, M1, M2, M4)

- `portfolioTotal` is the exact sum of the canonical operands. The legacy `reporting.totalMarketValue` (a float sum) is
  labelled non-authoritative. The check between them is defined exactly: `totalMarketValue` equals the float sum of the
  exported market values in export order (OD-8); never a float epsilon.
- Text and number of a limit are the same source only when `float(text) == number` with a correctly rounded parse;
  otherwise the operand is `NOT_EXACT` (M1, review run W).
- Each operand carries:
  - `inputFile`, naming an `inputs[]` entry, whose `sha256` binds it (P1);
  - for CSV operands, the **data-record number, header = 1** (not a physical line number, P3) and the column;
  - for limits, the exact configuration key or form path the text came from (`settings:...` for the form, P2), and the
    configuration's hash if it is cited;
  - its date basis; every figure carries the weakest basis of its operands (`dateBasis`).
- An `INVALID` operand keeps a bounded typed lexeme (at most 256 characters) and its error code, or records why it was
  omitted (OD-11, P1). No free text in portable exports.
- A `NOT_EXACT` or `INVALID` operand: the matching `policy[]` number must still be present and finite; no further
  comparison (M4).
- What a hash proves (P4): that the bytes hashed during the run are the bytes named in the manifest, as reported by the
  engine. No screen or report calls the block or its operands "verified" on the strength of the hash.
- "Source verified" needs the **file-backed local re-read mode** of the validator (given the data folder, it re-hashes
  each file and re-reads each cell at its pointer, OD-9). Without the source files the status reads "arithmetic replayed,
  source unavailable", never decision-ready.

## 7. Validators (OD-12, M3, R2, R3, R4)

- The reference oracle and the JS test instrument (`tests/reference/`) are kept as references, not as product
  validators.
- New product-grade Python and JS validators implement **one written list of checks with stable codes**, compare field by
  field (key order irrelevant, review run K), share one adversarial fixture set, and do not import the production core
  (`src/`). The Python replay uses integers or `fractions.Fraction`, no float.
- Cross-checks with the rest of the file (R3): the block's classes equal `policy[].asset`, same set and order;
  `policy[].marketValue` becomes required; `concentrationPct` against `validationPolicy.concentrationCapPct` and every
  `concentration[].limitPct`; currency against `reporting.currency`; `Number(text)` against `policy[].min`, `max`,
  `marketValue` with a correctly rounded parse.
- One-way warning (R4): a class reported BREACH above its maximum has an upper exposure above 0 or UNAVAILABLE.
- A reader reports every block it did not check; a verdict never covers an unchecked block (H1).

## 8. History (OD-10, H4, H5)

- Saved reviews are never rewritten and never re-signed. Older reviews show "exposure not calculated".
- Re-pricing an old review is a new, linked review.
- Frozen genuine 2.0, 2.1 and 2.2 fixtures are committed from the available tags (`v0.2.0`, `v0.2.1`, `v0.2.2`) with their
  expected validation reports. If none exists for a version, the gap is documented and reconstructed fixtures are labelled
  as reconstructed.
- The D2 verdict changes of 2.x files are listed intended differences, not regressions (`CONTRACT-2.2-SECURITY-PATCH.md`,
  section 3).

## 9. Owner decisions OD-1 to OD-13, as they stand

| ID | Question (review §8) | Disposition proposed for 3.0.0 | Section |
| --- | --- | --- | --- |
| OD-1 | Effect of an undated input | UNKNOWN; `inputsCleared: false` (`INPUT_DATE_UNKNOWN`) blocks clearance; exposures `WITHHELD`. Under 2.2 meanwhile: the run stops (C-1, accepted) | 3.2, 3.4, 4.1 |
| OD-2 | Fix the 2.2 fail-open now | done in lot A-E1 (accepted) | — |
| OD-3 | `asOf: null` or invented timestamp | `null` with `NOT_DECLARED`; old readers refuse 3.0 by major | 1, 3.1 |
| OD-4 | Minor 2.3 or major 3.0 | major 3.0.0 (accepted, G-1); strict version string | 1, 2 |
| OD-5 | Numbering against LIQ-002b | 2.3.0 stays reserved for LIQ-002b | 1 |
| OD-6 | Currency list; money without a currency column | pinned ISO 4217 list; "declared review currency" | 5 |
| OD-7 | Block when the core cannot calculate | `NOT_CALCULATED` with a code, review not refused | 4.1 |
| OD-8 | Exact total vs `totalMarketValue` | stated float-sum check in export order; total non-authoritative | 6 |
| OD-9 | File-backed validation mode | required for "source verified" | 6 |
| OD-10 | Saved reviews before 3.0 | "exposure not calculated"; re-pricing is a new linked review | 8 |
| OD-11 | Refused text of an INVALID operand | bounded typed lexeme ≤ 256 characters, or the reason it was omitted | 6 |
| OD-12 | Which browser validator | new product validators in Python and JS; reference instruments kept | 7 |
| OD-13 | Presentation words | the EN and FR words of 4.3 | 4.3 |

The three blockers of the review: **D1** (undated file exported as fresh) is closed under 2.2 by C-1 and replaced in 3.0
by §3; **D2** (fail-open selector) is closed under 2.2 by A-E1 and the selector is removed in 3.0 (§3.3); **R1** (block
required versus no refusal) is resolved by the block-level state of §4.1.

## 10. Acceptance: the 16 test groups, retargeted to 3.0.0

Each runs in both validators with the same verdict and code, unless marked. None is weakened from the review's §9.

1. Undated input: `asOfBasis: NOT_DECLARED`, `asOf: null` gives `UNKNOWN`, never PASS or EXEMPT; `inputsCleared: false`
   with `INPUT_DATE_UNKNOWN`. Engine output for the bundled sample with no declared dates carries it for the four undated
   files.
2. `freshnessAppliesTo`: present in a 3.0 file is a structure error. 2.x files keep the A-E1 cases (`"none"`, `""`,
   `["unknown"]`, `[]` structure errors; `["portfolio"]` exempts the others; schema agrees), already in
   `contract/tests/test_freshness_selector.py`.
3. Version strings: `"2.3"`, `"2.3.0.1"`, `"02.3.0"`, `"2.99.0"` and the number 2.3 give **`UNSUPPORTED_VERSION`** and
   never crash.
4. Frozen 2.0, 2.1 and 2.2 files: validation reports byte-identical to the stored ones (except the listed D2 differences);
   rendered review unchanged; message "exposure not calculated".
5. **3.0 file without the block: rejected. Old reader rejects 3.0.0** (a 2.2 reader given any 3.0 file says major
   mismatch). A 2.2 file carrying the block: rejected by 3.0 readers.
6. Block `NOT_CALCULATED` with a code (201-character class name): accepted, no figure, review not refused.
7. Engine output for the bundled sample and every vector of `tests/reference/reference_vectors.json`: replayed with zero
   difference by both validators.
8. Random parity: at least **10,000** generated reports, zero disagreement between the engine and each validator (fixed
   seed, recorded).
9. One mutation per check, each rejected by both with the same code: changed amount (last digit), changed limit amount,
   amount as JSON number, `amount: null`, amount on an UNAVAILABLE figure, non-canonical text (`1.0`, `01`, `-0`, `1e1`),
   operand over 256 characters, figure over the stated bound, minimum above maximum, percentage above 100, unknown
   `reason`, duplicate class, class missing or added against `policy[]`, class order changed, currency differs from
   `reporting.currency`, currency lower case, currency outside the pinned ISO list, `measure` changed, `additive: true`, a
   `total`/`sum` exposure field added, an unknown key in the block, `overlap` flipped, `totalUnknown` flipped, `WITHHELD`
   block carrying an amount.
10. Key order: the same block with keys reordered is accepted.
11. Cross-checks: `float(text)` / `Number(text)` against `policy[].min`, `max`, `marketValue` and against
    `concentrationCapPct` and `concentration[].limitPct`; each mismatch rejected.
12. Text/number equality is exact: the run-W configuration gives a `NOT_EXACT` concentration operand (or is refused), never
    `45.0000000005` beside rules at 45.0.
13. Provenance: the concentration pointer names the form or the exact YAML key; the record number of a CSV with a blank
    line is the documented one; every pointer names an `inputs[]` file; the file-backed mode detects a changed cell.
14. Tolerance case: 0.0001 above a maximum with status WATCH is accepted and shown as "within the rule's tolerance".
15. Screen tests (Chromium): no figure rendered from `Number()`; UNAVAILABLE never shows 0; no sum shown; the words of
    §4.3 only (EN and FR); a reader's verdict is not shown as covering an unchecked block; `WITHHELD` shows no amount.
16. Both validators and the schema change in one commit with the shared mutation cases; `frontend/index.html` rebuilt and
    the bundled run checked.

**Listed intended differences** (not regressions): the D2 verdict changes of hand-edited 2.x files
(`CONTRACT-2.2-SECURITY-PATCH.md`, section 3).

## 11. Order of work (plan §4.4)

1. 2.2 security patch: done (A-E1), not accepted yet.
2. This specification: written (A-E2). **Next: a separate read-only review.**
3. Owner acceptance.
4. Exporter, validators and replay.
5. User interface.

No 3.0 code before step 3.

## 12. Open points, not decided here
- The figure length bound (1,024 suggested by the review).
- The stable codes of `NOT_CALCULATED`, of `reason` and of each validator check (to be written as one list in step 4).
- Whether a figure may be shown when only the limit's file is undated (OD-1 says `WITHHELD`; a narrower rule would need
  the owner).
- CLE-D4 (Capital Liquidity Engine output in a separate file, contract unchanged) stays open; the engine is gated.
