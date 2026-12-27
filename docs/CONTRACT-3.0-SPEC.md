# Run-output contract 3.0.0: specification

**Status: PROPOSED, revision 2 (27 December 2026, lot A-E4).** Not accepted. Revision 1 (`f981086`, lot A-E2) was
reviewed separately and read-only (`L3-SPEC-REVIEW.md`, outside this repository; second edition of 27 December 2026,
verdict "approvable with corrections"; a review by an AI agent, not human assurance). This revision
resolves its findings (table in §13). Four points were decided by the owner on 27 December 2026 (L3-1 to L3-4, recorded
in `ADDENDUM-L3-DECISIONS.md`) and are marked **[owner-decided]**, and the owner approved the wording of seven phrases on the same day (review §9,
**[owner-approved wording]**); the document as a whole stays PROPOSED until the owner accepts it. Points that still need the owner are marked **[open owner point]** and listed in §14. No 3.0 code may be
written before acceptance (§12). Contract 2.2 stays in force meanwhile.

Sources: the reprise plan of 22 December 2026 §4 (`REPRISE-PLAN-AND-DESIGN.md`), the contract 2.3 design review of
21 December 2026, the L-3 review, and the code at `f981086` plus lot A-E3. Words: MUST and MUST NOT are requirements.
"Validators" means the Python validator and the browser rules of 3.0, which MUST give the same verdict and the same codes.
No model (LLM) computes, checks or words a figure, a check or a verdict anywhere in this contract.

## 1. Why a major version

- 2.x readers check only the major version. A 2.2 reader would accept a 2.3 file, ignore a new block and keep computing
  freshness from an invented `asOf`. With **3.0.0**, every unmodified 2.x reader refuses the file ("Expected major
  version 2") instead of certifying content it cannot read (OD-3, OD-4). Verified by the L-3 review on today's Python
  validator, the browser rules and the `v0.2.2` validator.
- 2.3.0 stays reserved for LIQ-002b (OD-5). Note: shipped after 3.0, LIQ-002b would more naturally be 3.1.0; no decision
  is needed now.

## 2. Version and text rules (OD-4, M5, M12)

### 2.1 Version
- `contractVersion` MUST be a JSON string **equal** to a member of the supported set {`2.0.0`, `2.1.0`, `2.2.0`,
  `3.0.0`}. Membership is tested by exact equality, not by a pattern.
- Anything else, including a missing or `null` field, a number, `"2.3"`, `"2.3.0"`, `"2.3.0.1"`, `"02.3.0"`, `"2.99.0"`,
  `"3.0.0\n"`, is refused with **`UNSUPPORTED_VERSION`**, before any other rule, and MUST NOT crash either validator.
- Rules are selected by the exact version, never by comparing the minor number alone (B3; today's `minor >= 2` gate
  would switch the 2.2 rules off for 3.0.0).

### 2.2 Text rules shared by both validators (M12)
- Every length is counted in **Unicode code points** (JS: `[...s].length`, not `s.length`).
- Every pattern matches the **whole string**, with **ASCII digits only** (Python: `re.fullmatch` with `[0-9]`, never
  `\d`, never `re.match` with `$`).
- Canonical decimal text: `(0|[1-9][0-9]*)(\.[0-9]*[1-9])?`. No sign, no exponent, no leading zero, no trailing zero.
- Shared vectors: a 150-emoji label, a trailing newline, a non-ASCII digit, each refused or counted the same way in both.

### 2.3 What 3.0.0 keeps from 2.2.0 (B3)
A 3.0.0 file obeys every 2.2.0 rule (C01 to C15, W01 to W06), except those this document replaces: C08 and W03 for
`asOf: null`, W04 for the `UNDATED` status (§3.4), and the selector (§3.3). `liquidityOpening` is required, and the cash
and stress paths are replayed exactly, as in 2.2.0. Acceptance: every 2.2 rejection case, relabelled 3.0.0, is still
rejected with the same rule (§11, group 17).

### 2.4 Schema file (minor 1)
3.0 has its own schema file, `contract/run_output.v3.schema.json`; `contract/run_output.schema.json` keeps serving
2.0.0, 2.1.0 and 2.2.0 unchanged. A reader selects the schema by the exact `contractVersion` (§2.1).

### 2.5 Readable JSON, finite numbers, closed top level (M15, M16)
- Both validators refuse non-standard JSON and non-finite numbers (`NaN`, `Infinity`, `-Infinity`, and any literal that
  overflows a double, e.g. `1e999`) as **`UNREADABLE`**, in every field and every version (Python's `json` accepts `NaN`
  by default; it MUST be refused, as the browser's parser does).
- A 3.0.0 file with a top-level key not defined by this contract is **REJECTED (`UNKNOWN_BLOCK`)**. This also keeps the
  four other measures (potential liquidity, estimated opportunity, approved intervention, verified outcome) out of the
  whole file, not only out of the exposure block. In 2.x files, unknown top-level keys stay accepted, with warning W08.

## 3. Inputs and dates (OD-1, OD-3, D1, D2, D4, B1, B2, M3, M11)

### 3.1 The input set (B1)
`inputs[]` MUST contain **exactly one** entry for each of `portfolio.csv`, `policy.csv`, `liquidity.csv`,
`managers.csv`, `compliance.csv` and `meta.json`, with the matching `kind` (`portfolio`, `policy`, `liquidity`,
`managers`, `compliance`, `meta`). A missing, duplicate or extra entry REJECTS the file (`INPUT_SET`).

### 3.2 Fields of each entry
| Field | Rule |
| --- | --- |
| `asOfBasis` | required; `FILE`, `DECLARED`, `GENERATED` or `NOT_DECLARED` |
| `asOf` | a timestamp; `null` **if and only if** `NOT_DECLARED`. An invented timestamp (date of receipt, cutoff) is forbidden |
| `freshness` | an hours text; `null` **if and only if** `NOT_DECLARED` or `GENERATED` (M11) |

Basis restrictions (B2), each violation a structure error `BASIS_NOT_ALLOWED`:
- `FILE` only on `portfolio.csv` (dated by its oldest `valuation_asof`).
- `GENERATED` only on the entry whose `file` is `meta.json` and `kind` is `meta`, and only when the local workspace wrote
  that file itself. A user manifest that declares `GENERATED` is refused by the loader. A `meta.json` supplied by the
  user (command line) is `DECLARED` or `NOT_DECLARED`.

Dates (M11):
- `GENERATED`: `asOf` equals `manifest.generated` (the run's own time), may follow the cutoff, and is not age-checked.
- A date declared as a day (no time) is exported as the end of that day in the cutoff's time zone, capped at the cutoff.
  This conversion is the documented reading of a day, not an invented date.

### 3.3 The selector is removed (D2)
`validationPolicy.freshnessAppliesTo` does not exist in 3.0.0; its presence is a structure error
(`FRESHNESS_SELECTOR_INVALID`). Whether an input is exempt follows only from §3.2. In 2.x files the A-E3 rule applies:
absent or `"all"` only (§9).

### 3.4 Status, clearance and what blocks (OD-1, B1, B4, M3)
Validators compute, for each entry:
- `freshnessStatus`: `PASS` or `FAIL` from `asOf` against the cutoff and `freshnessMaxH` (`FILE`, `DECLARED`);
  `UNKNOWN` when `asOf` is `null`; `EXEMPT` only for a valid `GENERATED` entry. UNKNOWN is never PASS and never EXEMPT.
- computed status: as in 2.2, plus **`UNDATED`** for an UNKNOWN entry, which is never `VALID` or `VERIFIED`.

`inputsCleared` is true **if and only if** every entry has `freshnessStatus` PASS or a valid EXEMPT, `schema: VALID`,
`sha256Verified: true`, and no `completeness` below 100. `inputsClearanceCodes` is the sorted list, without duplicates,
of: `INPUT_DATE_UNKNOWN`, `INPUT_STALE`, `INPUT_DATE_AFTER_CUTOFF`, `INPUT_SCHEMA_INVALID`, `INPUT_HASH_MISMATCH`,
`INPUT_PARTIAL`; it is `[]` if and only if `inputsCleared` is true. Both fields are at the top level of the file. A stored
value that differs from the recomputed one REJECTS the file (`CLEARANCE_MISMATCH`).

With `inputsCleared: false`, both validators return `BLOCKED_DATA_QUALITY` (exit code 3), and every entry that is not
cleared, UNKNOWN ones included, is in `failing_inputs`. The briefing and every screen carry the mark and the codes.
Every verdict prints the age limit it applied (`freshnessMaxH`), since the writer sets it (N3).

**[owner-decided, L3-1]** The decision register refuses `APPROVE` on an item of a review whose `inputsCleared` is false,
with the stable code `REVIEW_NOT_CLEARED` and nothing written. It decides from the verdict it recomputes on the saved run
file, at the register itself (`decisions.append_decision`), not only in the HTTP route. `DEFER`, `REJECT` and
`ESCALATE` stay possible. Decisions recorded earlier are never altered. (Under 2.2, C-1 stops the run, so no such review exists; 3.0 produces
the review, marked and not approvable.)

What the engine still refuses (M3): a file whose date is after the cutoff or older than the age limit **stops the run**,
as today (`validation.validate_manifest`, the loader's valuation check). Only an undated file (`NOT_DECLARED`) produces a
marked review. `INPUT_STALE` and `INPUT_DATE_AFTER_CUTOFF` are therefore reached only by files from outside the engine.

Wording: "declared date" is never presented as corroborated source truth.

## 4. The exposure block (R1, OD-7, OD-13, E1–E3, B5, B6, B7, M2, M10)

### 4.1 State, by precedence (B5)
`economicExposure` is **required** in 3.0.0; a file without it is rejected (`EXPOSURE_MISSING`). Its `status` is, in
this order:
1. **`WITHHELD`** if and only if `inputsCleared` is false. `codes` = `inputsClearanceCodes`.
2. else **`NOT_CALCULATED`** if and only if a condition of this closed list holds (M2), `code` being the first that
   holds in this order:
   - `LABEL_TOO_LONG`: an asset-class label over 200 code points;
   - `TOO_MANY_CLASSES`: more than 10,000 classes;
   - `VALUE_TOO_LONG`: the canonical text of a market value over 256 code points (e.g. `1` followed by 300 zeros,
     accepted by today's loader).
   The review is not refused for this alone (R1: no file accepted today is refused because of exposures). Any other
   failure of the core is a defect and stops the run.
3. else **`CALCULATED`**.

Validators recompute the status (and `code` or `codes`) and reject any difference (`EXPOSURE_STATUS`).

### 4.2 Keys, by state (B5, B6)
The block is closed (`additionalProperties: false` at every level). Keys of the block:

| Key | Type | CALCULATED | NOT_CALCULATED | WITHHELD |
| --- | --- | --- | --- | --- |
| `status` | text | yes | yes | yes |
| `method` | const `evi-exposure/1` | yes | yes | yes |
| `measure` | const `CAPITAL_EXPOSURE` | yes | yes | yes |
| `additive` | const `false` | yes | yes | yes |
| `currency` | text, §5 | yes | yes | yes |
| `code` | text, §4.1 list | no | yes | no |
| `codes` | array of text, §3.4 list | no | no | yes |
| `portfolioTotal` | figure (below) | yes | no | no |
| `concentrationPct` | operand | yes | no | no |
| `assets` | array, in `policy[]` order | yes | no | no |

`WITHHELD` and `NOT_CALCULATED` carry no operand, no limit amount and no total. `policy[].marketValue` and
`reporting.totalMarketValue` stay in the file: the state hides the exposure, not the portfolio data.

Each element of `assets`:

| Key | Type |
| --- | --- |
| `asset` | text, equal to `policy[i].asset` |
| `marketValue`, `minimumPct`, `maximumPct` | operand |
| `upper`, `lower`, `concentration` | figure |
| `overlap` | `true`, `false`, or `null` **if and only if** `upper` or `concentration` is UNAVAILABLE (B6: unknown is not "no overlap") |
| `dateBasis` | `DECLARED` or `FILE`, §6 |

A **figure** is either
- `{"state": "AVAILABLE", "amount": <canonical text>, "limitAmount": <canonical text>}` (`limitAmount` absent on
  `portfolioTotal`); or
- `{"state": "UNAVAILABLE", "absent": [{"operand": "value"|"limit", "reason": "MISSING"|"NOT_EXACT"|"INVALID"}, ...],
  "totalUnknown": <boolean>}`, `absent` in the order value, limit. If `absent` is empty, `totalUnknown` MUST be true.
  An UNAVAILABLE figure has no `amount` and no `limitAmount` key. An AVAILABLE figure has neither `absent` nor
  `totalUnknown`.

`amount` and `limitAmount` are JSON strings, never numbers, never `null`. `limitAmount` is the minimum, maximum or cap as
money (E3), distinct from the percentage operand. No key named `total`, `sum`, `net` or `aggregate` holds an exposure
(E1). Bounds (M13): an operand at most **256** code points; a figure's text at most **1,024** code points.

An **operand** is either `{"text": <canonical text>, "pointer": <pointer>}`, or
`{"reason": "MISSING"|"NOT_EXACT"|"INVALID", "pointer": <pointer>, ...}` with, for INVALID only (M10):
`"error"` (closed list of the reading rules) and either `"lexeme"` (the refused text, at most 256 code points, shown as
text only) or `"lexemeOmitted": "TOO_LONG"`. Validators re-apply the reading rule to `lexeme` and reject an INVALID whose
lexeme reads as valid (`REFUSAL_UNJUSTIFIED`). NOT_EXACT and an omitted lexeme cannot be checked: the verdict lists them
as unchecked. `lexeme` is the only user text allowed in the block (it replaces revision 1's "no free text" rule, which
contradicted keeping a refused text).

### 4.3 Example, `CALCULATED` (one class shown)
```json
{"status": "CALCULATED", "method": "evi-exposure/1", "measure": "CAPITAL_EXPOSURE", "additive": false,
 "currency": "USD",
 "portfolioTotal": {"state": "AVAILABLE", "amount": "100000000"},
 "concentrationPct": {"text": "45", "pointer": {"setting": "settings:max_asset_class_concentration_pct"}},
 "assets": [{"asset": "Public Equity",
   "marketValue": {"text": "46000000", "pointer": {"inputFile": "portfolio.csv", "record": 3, "column": "market_value"}},
   "minimumPct": {"text": "30", "pointer": {"inputFile": "policy.csv", "record": 2, "column": "min_pct"}},
   "maximumPct": {"text": "50", "pointer": {"inputFile": "policy.csv", "record": 2, "column": "max_pct"}},
   "upper": {"state": "AVAILABLE", "amount": "0", "limitAmount": "50000000"},
   "lower": {"state": "AVAILABLE", "amount": "0", "limitAmount": "30000000"},
   "concentration": {"state": "AVAILABLE", "amount": "1000000", "limitAmount": "45000000"},
   "overlap": false, "dateBasis": "DECLARED"}]}
```
A class whose maximum is INVALID while another class's market value is MISSING (so the total is unknown):
```json
{"asset": "Equity",
 "marketValue": {"text": "40000000", "pointer": {"inputFile": "portfolio.csv", "record": 2, "column": "market_value"}},
 "minimumPct": {"text": "30", "pointer": {"inputFile": "policy.csv", "record": 2, "column": "min_pct"}},
 "maximumPct": {"reason": "INVALID", "error": "FORM", "lexeme": "fifty",
                "pointer": {"inputFile": "policy.csv", "record": 2, "column": "max_pct"}},
 "upper": {"state": "UNAVAILABLE", "absent": [{"operand": "limit", "reason": "INVALID"}], "totalUnknown": true},
 "lower": {"state": "UNAVAILABLE", "absent": [], "totalUnknown": true},
 "concentration": {"state": "UNAVAILABLE", "absent": [], "totalUnknown": true},
 "overlap": null, "dateBasis": "DECLARED"}
```
(`portfolioTotal` is then `{"state": "UNAVAILABLE", "absent": [], "totalUnknown": true}`; the missing value appears on
its own class's figures. The `error` codes are the closed list of the reading rules, to be listed with §8.)
`NOT_CALCULATED`: `{"status": "NOT_CALCULATED", "method": "evi-exposure/1", "measure": "CAPITAL_EXPOSURE",
"additive": false, "currency": "USD", "code": "LABEL_TOO_LONG"}`.
`WITHHELD`: the same keys with `"codes": ["INPUT_DATE_UNKNOWN"]` instead of `code`.

### 4.4 Presentation (OD-13, E2, B7, minor 3)
- Approved limit words (OD-13): EN "above maximum", "below minimum", "above concentration cap"; FR "au-dessus du maximum",
  "en dessous du minimum", "au-dessus du plafond de concentration".
- Never loss, gain, saving, cash available, at risk, trade size, opportunity, to buy, to sell. Amounts without a sign;
  no sum, net or average across classes, figure kinds or measures, anywhere (screen, briefing, export, CSV).
- Each figure is formatted from its text, never from `Number()`. UNAVAILABLE is shown with its reasons, never as 0, a
  blank or a dash. `overlap: true` is shown beside both figures of the class; `null` reads "unknown".
- Tolerance (B7). "Within the rule's tolerance" applies to one figure and its own status, and is derived for display, not
  stored. Upper or lower: only when `policy[].status` is not BREACH. Concentration: only when
  `policy[].concentrationStatus` is OK. (A class at 46 %, band 30–50, cap 45 is WATCH for the band and a cap breach: its
  concentration figure is never "within tolerance".)
- Each figure states that it is relative to the policy at the valuation date and is not a trade size or realisable cash.
- Shortened amounts (M17): a figure shown shorter than its text says so and gives access to the exact text; a non-zero
  amount is never shown as zero (0.004 is not "0.00").
- **[owner-approved wording, 27 December 2026, review §9]** (wording only, not the spec):

| Use | English | Français |
| --- | --- | --- |
| tolerance (above) | within the rule's tolerance | dans la tolérance de la règle |
| §5, `DECLARED` | declared review currency | devise déclarée de la revue |
| §4.1 `NOT_CALCULATED`, older reviews | exposure not calculated | exposition non calculée |
| §4.1 `WITHHELD` | exposure withheld: inputs not cleared | exposition non affichée : données non validées |
| UNAVAILABLE | not available: (reason) | non disponible : (raison) |
| §6.5 `NOT_RUN` | arithmetic replayed, source unavailable | calcul revérifié, source non disponible |
| §9, every 2.x file | date basis not recorded | origine de la date non enregistrée |

- Phrases used here but not yet approved **[open owner point O-1]**, proposed: "stated in the files" / "indiquée dans les
  fichiers" (§5, `SOURCE_COLUMN`); "overlap unknown" / "chevauchement inconnu" (`overlap: null`); "source re-read" /
  "source relue" (§6.5, `MATCH`); "date not declared" keeps its existing catalogue text (`ui.date_not_declared`).

## 5. Currency (OD-6, C1, C2, M8)

- One currency per review: trimmed, upper case, a member of a **pinned ISO 4217 list held in the repository** (no
  network). The file records the list's publication date and amendment number, fixed when the list is added. `XXX` (no
  currency) and `XTS` (testing) are excluded, as the review asks under OD-6. Real codes such as `XAF` stay allowed.
- `reporting.currencyBasis` (new): `SOURCE_COLUMN` when at least one input column states the currency, `DECLARED` when
  none does. The loader checks the columns (EVI-001D F7); validators check only that `reporting.currency` equals the
  block's `currency` and belongs to the list.
- Display: `DECLARED` reads "declared review currency" (approved, §4.4); `SOURCE_COLUMN` reads "stated in the files"
  (O-1). Never "confirmed".
- No FX conversion and no aggregation across currencies.
- Intended change: a currency outside the list, accepted today (any text up to 8 characters), refuses a new run.

## 6. Operands, total and provenance (OD-8, OD-9, OD-11, P1–P4, M1, M7, M9)

### 6.1 Total **[owner-decided, L3-2]** (replaces revision 1's float-sum check)
- The reference total is the exact sum of the market values. Validators read each `policy[].marketValue` as the decimal
  of its shortest round-trip text (Python `repr`, JS `String`) and sum those decimals exactly; the sum is order-free.
  This recovers the written amounts because the loader refuses any amount whose shortest round-trip text differs from
  what was written (`loader.exact_money`). (The binary value of a double such as 0.1 is not the written decimal, so
  "exact sum of the doubles" would be wrong; this is how the review's "exact sum of `policy[].marketValue`" is read.)
- In 3.0.0, in all three block states, `reporting.totalMarketValue` MUST be the double nearest to that reference total
  (correctly rounded); the exporter writes it so. The field stays labelled non-authoritative.
- In a `CALCULATED` block, `portfolioTotal.amount` MUST equal the reference total exactly (`EXPOSURE_TOTAL`).
- The block's classes follow `policy[]` order (today the bridge follows the portfolio file; to change in step 4).

### 6.2 Pointers (M7, P2, P3)
An operand has exactly one pointer:
- `{"inputFile", "record", "column"}` for a CSV cell; `inputFile` names an `inputs[]` entry, whose `sha256` binds it.
  `record` counts as the loader counts: header = 1; blank and whitespace-only lines are not counted. It is not a
  physical line number.
- `{"setting"}` for the form or the configuration: `settings:<key>` for the form, `config:<exact YAML path>` for a file
  (the key the text actually came from, e.g. `max_asset_class_concentration_written`). A setting has no `inputFile` and
  no date basis: it is "as set for this run". If the configuration file is cited, its hash is exported in `manifest`.
- `portfolioTotal` has no pointer; it is derived from every `marketValue`.

`dateBasis` of a class is the weakest basis among its CSV operands, in the order `DECLARED` (weaker) then `FILE`
(stronger). `NOT_DECLARED` cannot occur in a `CALCULATED` block (it makes the block `WITHHELD`); `GENERATED` is never an
operand source.

### 6.3 Text and number (M1 of the 2.3 review)
Text and number of a limit are the same source only when `float(text) == number`, with a correctly rounded parse in both
languages; otherwise the operand is `NOT_EXACT` (never refused: refusal would break R1). The run-W configuration
(`45.0` and `45.0000000005`) gives NOT_EXACT.

### 6.4 What a hash proves (P4)
That the bytes hashed during the run are the bytes named in the manifest, as reported by the engine. No screen or report
calls the block or its operands "verified" on the strength of the hash.

### 6.5 Source re-read (OD-9, M9) **[owner-decided, L3-3]**
- The file-backed mode exists in the **Python validator only**. Given the review's data folder, it re-hashes each file
  and re-reads each cell at its pointer, converting cells with the loader's own rules (`written()` for amounts,
  `percent()` for limits) before comparing with canonical text.
- Its result is a separate field of the **validation report**, `sourceCheck`: `NOT_RUN`, `MATCH` or `MISMATCH`. It is
  never written in the run file. `MISMATCH` rejects.
- Figures may be shown with `NOT_RUN`, with "arithmetic replayed, source unavailable" beside each figure, and never as
  "source verified". `DATA_QUALITY_CLEARED` does not imply `MATCH`. Only `MATCH` may read "source re-read".
- Work required before release (not in this contract's text): save the exact bytes of every input file, `meta.json` and
  the manifest with a review (today only the five CSV files are kept, in text mode, which would change line endings on
  Windows; from reading, not run).

## 7. Validators (OD-12, M3 of the 2.3 review, R2, R3, R4, minor 2, minor 5)

- The reference oracle and the JS test instrument (`tests/reference/`) are kept as references, not product validators.
- New product validators in Python and JS implement the check table of §8, compare field by field (key order
  irrelevant), share one adversarial fixture set, and import nothing from `src/`. The Python replay uses integers or
  `fractions.Fraction`, no float.
- In a 2.x file, a top-level key unknown to the reader gives warning **W08 `UNCHECKED_BLOCK`** naming it; the verdict
  never covers it. In a 3.0.0 file it is `UNKNOWN_BLOCK` (§2.5).
- One-way warning **W09 `BREACH_WITHOUT_EXPOSURE`** (R4): a class BREACH above its maximum whose upper figure is
  AVAILABLE and `"0"`.

## 8. Check table (M13; codes fixed here, not in step 4)

| Code | Level | Check |
| --- | --- | --- |
| `UNREADABLE` | reject | §2.5: non-standard JSON, non-finite number |
| `UNSUPPORTED_VERSION` | reject | §2.1 |
| `UNKNOWN_BLOCK` | reject | §2.5: unknown top-level key in 3.0.0 |
| `TEXT_RULE` | reject | a text breaks §2.2 (length, pattern, canonical form) |
| `INPUT_SET` | reject | §3.1 |
| `BASIS_NOT_ALLOWED` | reject | §3.2 basis restrictions; `asOf`/`freshness` null rules |
| `FRESHNESS_SELECTOR_INVALID` | reject | selector present in 3.0 (§3.3); 2.x: other than absent or `"all"` |
| `CLEARANCE_MISMATCH` | reject | stored `inputsCleared` or codes differ from §3.4 |
| `EXPOSURE_MISSING` | reject | no block |
| `EXPOSURE_STATUS` | reject | status, `code` or `codes` differ from §4.1 |
| `EXPOSURE_SHAPE` | reject | a key present or absent against §4.2, a JSON number or `null` amount, a wrong const |
| `EXPOSURE_CLASSES` | reject | classes not equal to `policy[].asset`, same set and order; duplicate class |
| `EXPOSURE_AMOUNT` | reject | a figure's amount or limit amount differs from the replay |
| `EXPOSURE_TOTAL` | reject | `portfolioTotal` differs from the reference total; `totalMarketValue` not its nearest double (§6.1) |
| `EXPOSURE_OVERLAP` | reject | `overlap` differs from §4.2 |
| `EXPOSURE_ABSENT` | reject | `absent` or `totalUnknown` differs from the replay (operands compared: for MISSING, `pointer` only; for NOT_EXACT, `pointer` and the `policy[]` number present and finite; for INVALID, `pointer`, `error`, `lexeme` re-read) |
| `REFUSAL_UNJUSTIFIED` | reject | §4.2 INVALID lexeme reads as valid |
| `CROSS_CHECK` | reject | `Number(text)` against `policy[].min`, `max`, `marketValue`, `validationPolicy.concentrationCapPct`, `concentration[].limitPct` |
| `CURRENCY` | reject | §5 |
| `POINTER` | reject | §6.2 (unknown `inputFile`, record < 2, setting form) |
| `DATE_BASIS` | reject | `dateBasis` differs from §6.2 |
| C01–C15 | reject | as 2.2 (§2.3) |
| W01–W06, W08, W09 | warning | as 2.2; §7 (W08 in 2.x files only) |
| `REVIEW_NOT_CLEARED` | register refusal | §3.4, L3-1 (decision register, not a validator verdict) |

Shared mutation cases: one per row at least, each rejected by both validators with the code above.

## 9. 2.x files read by a 3.0 reader (OD-10, M5, M6) **[L3-4 owner-decided]**

- 2.x files keep their 2.x rules, with the 2.2 patch (D2 as corrected by A-E3). **Any 2.x array selector is REJECTED
  (`FRESHNESS_SELECTOR_INVALID`) by both readers and the schema** (M18; done for 2.2 in `6de8866`).
- **[owner-decided, L3-4]** A 3.0 reader blocks any 2.x file that exempts a source file from the age check. Since A-E3
  that file is already `REJECTED` by the selector rule (`FRESHNESS_SELECTOR_INVALID`), which blocks more strictly; no
  `EXEMPT` source file can remain in a valid 2.x file.
- What the patches do and do not close (M6): D1 is closed for **new** 2.2 exports (C-1 stops the run); an older 2.2 file
  from `5db99c6` (unreleased) with a date set at receipt still reads PASS. For **every** 2.x file a 3.0 reader shows
  "date basis not recorded" (approved, §4.4), since 2.x files carry no `asOfBasis`; for each 2.x input whose status is
  `VALID` it shows "date not declared", and it never presents such a review as fully age-checked. Whether it must also
  block such a file is **[open owner point O-2]**; recommended: block, as a listed difference (only the unreleased
  `5db99c6` wrote such files).
- Intended verdict differences for 2.x files (not regressions):
  1. D2: a selector other than absent or `"all"` (`CONTRACT-2.2-SECURITY-PATCH.md` §3 and §7);
  2. strict versions: `"2.3"`, `"2.3.0"`, `"2.99.0"`, a missing or `null` version: `UNSUPPORTED_VERSION` (today cleared);
  3. a 2.0, 2.1 or 2.2 file carrying `economicExposure`: rejected (`EXPOSURE_SHAPE`), since no 2.x engine writes it;
  4. non-finite numbers (`NaN`, ...), accepted today by the Python validator: `UNREADABLE` (M15);
  5. O-2 if the owner chooses to block.
  All other unknown keys in 2.x files stay accepted, with W08.
- Saved reviews are never rewritten and never re-signed. Older reviews show "exposure not calculated". Re-pricing an
  old review is a new review; any relation to the earlier one is recorded outside the run file, which has no link field
  (N5).

## 10. History fixtures (M4, H4)

- Genuine **2.1.0** fixtures from the three tags `v0.2.0`, `v0.2.1`, `v0.2.2` (all write 2.1.0, verified with `git grep`).
- Genuine **2.2.0** fixture from a named commit of this branch, labelled "from an unreleased commit".
- **2.0.0**: no genuine file exists (`PROJECT_CONTEXT.md` §2); one reconstructed fixture, labelled as such.
- Expected reports come from the 2.2 validators at the A-E3 commit. **Departure from the review**, which named `1245955`:
  that commit still accepted the array selector withdrawn by A-E3.
- Reports are compared after removing `contract_version`, `file` and `file_sha256`; everything else is identical,
  except the listed differences of §9.

## 11. Acceptance: the 16 test groups, retargeted, and two more

Each runs in both validators with the same verdict and code, unless marked. None is weakened from the 2.3 review's §9,
except test 4, which now allows the listed differences of §9.

1. Undated input: `NOT_DECLARED`, `asOf: null` gives UNKNOWN, `UNDATED`, never PASS or EXEMPT; `inputsCleared: false`
   with `INPUT_DATE_UNKNOWN`; `BLOCKED_DATA_QUALITY`, exit 3; block `WITHHELD`. Engine output for the bundled sample with
   no declared dates carries it for the four undated files. Input set (B1): each of the six entries removed in turn, one
   duplicated, each failing check set in turn, `inputsCleared` flipped, a code added and removed: same verdict and code
   in both, no amount in any uncleared case. Basis (B2): `GENERATED` on each of the five CSV files and `FILE` on each
   non-portfolio file: `BASIS_NOT_ALLOWED`; a command-line manifest declaring `GENERATED` is refused at load. A run two
   hours after the cutoff is accepted, `meta.json` EXEMPT (M11). A stale and a future-dated upload are refused, nothing
   saved (M3).
2. Selector: present in a 3.0 file, `FRESHNESS_SELECTOR_INVALID`. 2.x files: the A-E3 cases of
   `contract/tests/test_freshness_selector.py` (every value but absent or `"all"` refused, arrays included; `["meta"]`
   with CSV files from 2020 and `["portfolio"]` REJECTED in the 2.2 and 3.0 readers and the schema).
3. Versions: the strings of §2.1, the number 2.3 and `null` give `UNSUPPORTED_VERSION` and never crash. Readability
   (M15): `NaN`, `Infinity`, `-Infinity`, `1e999` in each numeric field give `UNREADABLE` in both. Closed top level
   (M16): one unknown key, and each of the four other measures as a top-level block, give `UNKNOWN_BLOCK`.
4. Frozen fixtures of §10: reports identical after the stated removals, except listed differences; rendered review
   unchanged; "exposure not calculated".
5. 3.0 file without the block: `EXPOSURE_MISSING`. An old reader rejects 3.0.0 (major mismatch). A 2.x file carrying
   the block: rejected by 3.0 readers.
6. `NOT_CALCULATED`, at each bound and one past it (200/201-code-point label, 10,000/10,001 classes, 256/257-code-point
   market value): past the bound, accepted, no figure, review not refused. Each status declared in each of the other two
   situations is rejected; each extra key in a `WITHHELD` or `NOT_CALCULATED` block is rejected. An ordinary file marked `NOT_CALCULATED`: `EXPOSURE_STATUS`. An undated
   file with a 201-code-point class: `WITHHELD` in both (precedence).
7. Engine output for the bundled sample and every vector of `tests/reference/reference_vectors.json`: replayed with zero
   difference by both validators.
8. Random parity (and 20,000 seeded books for §6.1, one unit in the last place of `totalMarketValue` rejected): at least
   **10,000** generated reports, fixed recorded seed, zero disagreement between the engine and
   each validator, with at least 500 reports of each status, 1,000 with an unavailable operand, 1,000 with an overlap and
   1,000 books of 9 or more classes.
9. One mutation per check of §8, each rejected by both with its code. At least: changed amount (last digit), changed
   limit amount, amount as JSON number, `amount: null`, amount on an UNAVAILABLE figure, non-canonical text (`1.0`, `01`,
   `-0`, `1e1`), operand over 256 code points, figure over 1,024, minimum above maximum, percentage above 100, unknown
   `reason`, duplicate class, class missing or added against `policy[]`, class order changed, currency differs from
   `reporting.currency`, currency lower case, currency outside the list, `measure` changed, `additive: true`, a
   `total`/`sum` field added, an unknown key in the block, `overlap` flipped, `overlap` false where it is `null`,
   `totalUnknown` flipped, `inputsCleared` flipped, a clearance code added or removed, an input entry removed,
   `asOf: null` with `DECLARED`, a timestamp with `NOT_DECLARED`, `CALCULATED` with uncleared inputs, `NOT_CALCULATED`
   without cause, `WITHHELD` with `limitAmount` or `portfolioTotal`, wrong `dateBasis`, wrong pointer, unjustified
   INVALID, `totalMarketValue` changed.
10. Key order: the same block with keys reordered is accepted. The two examples of §4.3 validate in the schema and both
    validators; the four absence patterns (value, limit, both, total only) replay identically.
11. Cross-checks of `CROSS_CHECK`, each mismatch rejected.
12. Text/number: the run-W configuration gives `NOT_EXACT` for the concentration operand (not a refusal).
13. Provenance: the concentration pointer names the form or the exact YAML key; the record of a CSV with a blank or
    whitespace-only line is the documented one; every CSV pointer names an `inputs[]` file. File-backed mode (Python
    only): a changed cell gives `MISMATCH`; without the folder, `NOT_RUN`.
14. Tolerance: 0.0001 above a maximum with status WATCH reads "within the rule's tolerance"; the 46 % / band 30–50 /
    cap 45 class shows the breach wording for its concentration figure.
15. Screen tests (Chromium): no figure rendered from `Number()`; UNAVAILABLE never shows 0; no sum shown; only approved
    words (EN, FR); a verdict never shown as covering an unchecked block; `WITHHELD` shows no amount; `NOT_RUN` wording
    beside each figure; `APPROVE` unavailable on an uncleared review (L3-1); 0.004, 0.0001 and a 20-digit amount
    never shown as zero or silently shortened, EN and FR (M17); a 2.x file shows "date basis not recorded" and, for an
    undated `5db99c6` file (probe P3), "date not declared" (M6, A2).
16. Both validators and the 3.0 schema change in one commit with the shared mutation cases; `frontend/index.html`
    rebuilt and the bundled run checked.
17. (B3) Every 2.2 rejection case of the existing tests, relabelled 3.0.0 and completed with the 3.0 fields, is still
    rejected by the same rule; a 3.0.0 file without `liquidityOpening` is rejected.
18. (L3-1) On an uncleared review, `APPROVE` through the API and through a direct register call is refused with
    `REVIEW_NOT_CLEARED` and nothing written; `DEFER`, `REJECT`, `ESCALATE` are recorded; a cleared review still accepts
    all four.

## 12. Status and order of work (M14)

| Item | Decision | Work |
| --- | --- | --- |
| OD-2, D2 fix in 2.2 | accepted 22 Dec 2026; corrected by L3-5 on 27 Dec | A-E1 then A-E3: IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED |
| C-1, undated input stops a 2.2 run | accepted 22 Dec 2026 | A-E1: IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED |
| Major version 3.0.0 (G-1) | accepted 22 Dec 2026 | this specification: PROPOSED |
| L3-1 to L3-4 | accepted 27 Dec 2026 | written into this revision; not implemented |

Order: 2.2 patch (done, not accepted) → this specification, revision 2 → short re-check of the changed sections by a
separate reader → owner acceptance → exporter, validators and replay → interface. No 3.0 code before acceptance.

## 13. Resolution of the L-3 review's findings

| Finding | Section(s) | Resolution |
| --- | --- | --- |
| B1 clearance with missing, unhashed or invalid inputs | §3.1, §3.4, §8 | full input set required (`INPUT_SET`); clearance includes schema, hash, completeness; six codes; `CLEARANCE_MISMATCH` |
| B2 `GENERATED` as an exemption | §3.2, §11.1 | `GENERATED` only on workspace `meta.json`, `FILE` only on `portfolio.csv`; `BASIS_NOT_ALLOWED`; loader refuses a declared `GENERATED` |
| B3 2.2 rules kept | §2.1, §2.3, §11.17 | stated; exact-version selection; regression group 17 |
| B4 approval on uncleared inputs | §3.4, §11.15, §11.18 | `BLOCKED_DATA_QUALITY`, exit 3, `UNDATED`; L3-1 [owner-decided]: `REVIEW_NOT_CLEARED` at the register itself, from the recomputed verdict |
| B5 states not closed | §4.1, §4.2 | precedence, recomputed status (`EXPOSURE_STATUS`), keys by state |
| B6 no field table; `overlap`, `reason`, `totalUnknown` | §4.2, §4.3 | key tables, examples; `overlap` nullable; `absent` list; `totalUnknown` only on UNAVAILABLE. Departure: the operand-level `reason` keeps the core's three values; `absent` entries name the operand role (`value`, `limit`) instead of the core's free `source` text |
| B7 tolerance and two statuses | §4.4, §11.14 | per-figure rule; 46/50/45 case |
| M1 float-sum (2nd edition: all three states) | §6.1 | L3-2 [owner-decided]: nearest double of the exact total; without a block total, from `policy[].marketValue`, read as shortest round-trip decimals, which the loader ties to the written amounts |
| M2 `NOT_CALCULATED` list | §4.1 | closed list of three codes; other core failures stop the run |
| M3 stale file | §3.4 | engine keeps refusing stale and future-dated files (today's stricter rule) |
| M4 history fixtures | §10 | 2.1.0 from tags; 2.2.0 labelled unreleased; 2.0.0 reconstructed; stated removals. Departure: expected reports from the A-E3 validators, not `1245955` |
| M5 other 2.x differences | §2.1, §9 | listed; missing or `null` version is `UNSUPPORTED_VERSION` |
| M6 "closed under 2.2" overstated | §9 | restated; "date basis not recorded" for every 2.x file; L3-4 [owner-decided]; blocking 2.x `VALID` inputs: O-2 |
| M7 provenance of settings | §6.2 | one pointer per operand; settings have no date basis; order of bases |
| M8 currency basis | §5 | `currencyBasis`; display rules; list change listed; `XXX`, `XTS` excluded; edition recorded in the file |
| M9 file-backed mode | §6.5 | Python only; `sourceCheck` in the report; record counting; cell conversion; L3-3 [owner-decided]; storage work listed |
| M10 unproven INVALID | §4.2 | `error` + `lexeme` or `lexemeOmitted`; `REFUSAL_UNJUSTIFIED`; unchecked listed |
| M11 `GENERATED` and day dates | §3.2 | `asOf` = `manifest.generated`, `freshness` null; day → end of day capped |
| M12 text rules | §2.2 | code points, whole-string ASCII patterns, canonical pattern, exact version equality |
| M13 untestable criteria | §8, §11 | codes fixed; bound 1,024; test 12 NOT_EXACT; mutations added; minimum counts in test 8 |
| M14 "accepted" | §12, §11 | decision and work told apart; test 4 exception stated |
| M15 non-finite numbers (2nd edition) | §2.5, §8, §9, §11.3 | `UNREADABLE` in both validators, every version |
| M16 unknown top-level block (2nd edition) | §2.5, §7, §8, §11.3 | `UNKNOWN_BLOCK` in 3.0.0; W08 kept for 2.x |
| M17 shortened amounts (2nd edition) | §4.4, §11.15 | stated; tests 0.004, 0.0001, 20 digits |
| M18 2.x arrays (2nd edition) | §3.3, §9, §11.2 | every 2.x array REJECTED (done for 2.2 in `6de8866`) |
| A1 A-E1 array regression | — | fixed by A-E3 (`6de8866`), not by this document |
| A2 A-E1 disclosure | `CONTRACT-2.2-SECURITY-PATCH.md` §5; §11.15 | disclosure corrected in this lot; the test rename and a browser test of "date not declared" on a P3 file are **not done** (code, outside this docs-only lot); the latter is in group 15 |
| N1 / minor 1 schema file | §2.4 | `run_output.v3.schema.json` for 3.0.0; the 2.x schema serves 2.x |
| minor 2 (1st ed.) unchecked blocks | §2.5, §7 | `UNKNOWN_BLOCK` in 3.0, W08 in 2.x |
| minor 3 (1st ed.) French words | §4.4 | seven phrases owner-approved (review §9); three more: O-1 |
| N2 / minor 4 LIQ-002b numbering | §1 | noted; no decision needed |
| N3 age limit printed | §3.4 | every verdict prints `freshnessMaxH` |
| N4 "none is weakened" | §11 | exception for test 4 stated |
| N5 "linked review" | §9 | link recorded outside the run file |
| N6 / minor 5 no LLM; fields per reason | header; §8 `EXPOSURE_ABSENT` | stated; named |

## 14. Open owner points

| Id | Question | Recommendation |
| --- | --- | --- |
| O-1 | Approve three more phrases of §4.4 not covered by the approval of 27 December ("stated in the files", "overlap unknown", "source re-read", with their French) | approve, adjusting words if wished |
| O-2 | Must a 3.0 reader block a 2.x file with an input of status `VALID` (dated at receipt, only from unreleased `5db99c6`)? | block, as a listed difference |

CLE-D4 (Capital Liquidity Engine output) stays open and untouched; the engine is gated.
