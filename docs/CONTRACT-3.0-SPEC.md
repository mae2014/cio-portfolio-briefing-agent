# Run-output contract 3.0.0: specification

**Status: PROPOSED, revision 3 (27 December 2026, lot A-E2R).** Not accepted. Revision 1 (`f981086`, lot A-E2) was
reviewed separately and read-only (`L3-SPEC-REVIEW.md`, outside this repository; second edition of 27 December 2026,
verdict "approvable with corrections"; a review by an AI agent, not human assurance). Revision 2 (`080146a`, committed
under the earlier lot name A-E4) resolved its findings; revision 3 adds the owner's conditions of 27 December 2026
(nine requirements, §13) and the exhaustive resolution matrix (§14). History is not rewritten.

Owner standing, marked in the text:
- **[owner-decided]**: L3-1 to L3-4 (`ADDENDUM-L3-DECISIONS.md`, outside this repository), and the nine requirements of
  the owner's directive of 27 December 2026 (same file, second section);
- **[owner-approved wording]**: seven phrases approved on 27 December 2026 (review §9); wording only;
- **[open owner point]**: listed in §15.

The document as a whole stays PROPOSED until the owner accepts it. A targeted independent review (L-3R) follows; this
document is not its own review. No 3.0 code may be written before acceptance (§12). Contract 2.2 stays in force.

Sources: the reprise plan of 22 December 2026 §4 (`REPRISE-PLAN-AND-DESIGN.md`), the contract 2.3 design review of
21 December 2026, the L-3 review, and the code at `f981086` plus lot A-E1R (`6de8866`, first committed as A-E3, and its evidence commit). Words: MUST and MUST NOT are requirements.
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
and stress paths are replayed exactly, as in 2.2.0. **[owner-decided, requirement 3]** In particular these 2.2 financial
invariants are kept unchanged, with their current tolerance where they have one and none where they have none:

| Rule | Kept as in 2.2.0 |
| --- | --- |
| C01–C04 | unique identifiers; review items linked; exceptions from the reported run; the run is a draft, never approved |
| C05, C06, C11, C12 | band order; current and target sums (0.05 pp per sleeve, a rounding rule on exported percentages, not on amounts); allocation status and drift against the band and the watch buffer |
| C07 | liquidity cumulative: net flow = inflows − outflows, cash carried forward, status against the floor; **exact decimal replay, no tolerance** |
| C10 | concentration status against observed and limit |
| C13 | manifest consistency |
| C14 | stress scenarios are the base forecast scaled by their factors, cumulative; **exact replay**, funding gap included |
| C15 | the opening cash is the first point of the forecast, equals the market value of the cash sleeve, and is tested against the floor at the cutoff (`cash < floor` strict and exact); row and opening floors equal the policy floor |
| C09, W01–W06 | enumerations and warnings |

No 3.0 rule may loosen one of them. Acceptance: every 2.2 rejection case, relabelled 3.0.0, is still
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

### 2.6 Closed schema; unknown is never false **[owner-decided, requirement 6]**
- `contract/run_output.v3.schema.json` is closed at every object level (`additionalProperties: false`) and lists every
  key, its type and when it is present (§4.2 for the exposure block). The schema and both validators change together.
- A value that is not known is written as an explicit unknown, never as `false`, `0`, `""` or an absent key that a
  reader would default to false: `overlap: null`; `freshnessStatus: UNKNOWN`; computed status `UNDATED`; `UNAVAILABLE`
  figures; `totalUnknown: true`; `sourceCheck: NOT_RUN`. A reader that treats any of them as false, zero, PASS, `MATCH`
  or "no overlap" does not conform. Each has a mutation in §11 group 19 (b) (the unknown replaced by its false-like value).
- A boolean field is used only where both values are known facts (`additive`, `inputsCleared`, `sha256Verified`).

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
(`FRESHNESS_SELECTOR_INVALID`). Whether an input is exempt follows only from §3.2. In 2.x files the A-E1R rule applies:
absent or `"all"` only (§9).

### 3.4 Status, clearance and what blocks (OD-1, B1, B4, M3)
Validators compute, for each entry:
- `freshnessStatus`: `PASS` or `FAIL` from `asOf` against the cutoff and `freshnessMaxH` (`FILE`, `DECLARED`);
  `UNKNOWN` when `asOf` is `null`; `EXEMPT` only for a valid `GENERATED` entry. UNKNOWN is never PASS and never EXEMPT.
- computed status: as in 2.2, plus **`UNDATED`** for an UNKNOWN entry, which is never `VALID` or `VERIFIED`.

`inputsCleared` is true **if and only if** every entry has `freshnessStatus` PASS or a valid EXEMPT, `schema: VALID`,
`sha256Verified: true`, and no `completeness` below 100.

**A hash present is not a source checked [owner-decided, requirement 1].** Three facts are kept apart, in fields and in
words:
- *hash present*: `sha256` is 64 lower-case hex characters (checked by the validators);
- *hash matched at run time*: `sha256Verified: true`, the engine's own report when it read the file; the validators
  cannot recompute it from the run file and only check its type;
- *source file checked by a reader*: `sourceCheck: MATCH` in the validation report (§6.5), and nothing else.
No field, verdict or screen may present the first two as the third. `inputsCleared` uses the second as a condition,
never as proof that a reader saw the file. `inputsClearanceCodes` is the sorted list, without duplicates,
of: `INPUT_DATE_UNKNOWN`, `INPUT_STALE`, `INPUT_DATE_AFTER_CUTOFF`, `INPUT_SCHEMA_INVALID`, `INPUT_HASH_MISMATCH`,
`INPUT_PARTIAL`; it is `[]` if and only if `inputsCleared` is true. Both fields are at the top level of the file. A stored
value that differs from the recomputed one REJECTS the file (`CLEARANCE_MISMATCH`).

With `inputsCleared: false`, both validators return `BLOCKED_DATA_QUALITY` (exit code 3), and every entry that is not
cleared, UNKNOWN ones included, is in `failing_inputs`. The briefing and every screen carry the mark and the codes.
Every verdict prints the age limit it applied (`freshnessMaxH`), since the writer sets it (N3).

**[owner-decided, L3-1 and requirement 4]** No interface may record an approval of an item of a review whose
`inputsCleared` is false: not the page, not the HTTP route, not a command-line tool, not a direct call of the register
(`decisions.append_decision`), and not a signed envelope (the signed decision lines of the security work). The rule is
enforced where every path meets, in the register, from the verdict it recomputes on the saved run file; an interface may
also refuse earlier, never later. The refusal has the stable code `REVIEW_NOT_CLEARED` and writes nothing. Register
verification (the replay of the chain) MUST also reject an `APPROVE` line on an uncleared review, signed or not, so that
a line appended by hand or by an older build fails verification instead of standing. Human remediation stays open:
`DEFER`, `REJECT` and `ESCALATE` (with their comment), notes, and a new run with declared dates, which is a new review.
Decisions recorded earlier are never altered. (Under 2.2, C-1 stops the run, so no such review exists; 3.0 produces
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

`WITHHELD` and `NOT_CALCULATED` carry no operand, no limit amount and no total: **no exposure amount can be deduced
from the fields kept in the block [owner-decided, requirement 5]**. Their keys are exactly those of the table above;
validators recompute the state (`EXPOSURE_STATUS`) and reject any other key (`EXPOSURE_SHAPE`).

**The rest of the file, checked.** Outside the block, a file keeps the 2.2 fields, from which an exposure can be rebuilt:
- `policy[].marketValue`, `policy[].min`, `policy[].max`, `reporting.totalMarketValue`,
  `validationPolicy.concentrationCapPct` and `concentration[].limitPct`: for example the upper exposure is
  `max(0, marketValue − max × total / 100)`, exact whenever the exported doubles carry the written values;
- `exceptions[]`, whose `observed`, `permitted` and `deviation` texts state each breach;
- the briefing, which states the same facts in words.
The requirement therefore holds **for the fields kept in the block, not for the whole file**. Removing those fields would
hide the data the reviewer needs to correct the inputs, break the 2.2 invariants kept by requirement 3 (C05 to C15 read
them) and widen the product's scope. This document does **not** claim that a `WITHHELD` file hides every exposure. It
requires instead that no reader, screen, briefing, export or tool computes, shows or exports an exposure amount for a
`WITHHELD` or `NOT_CALCULATED` block, and that the state reads "exposure withheld: inputs not cleared". Whether the owner
wants the stronger, whole-file reading, and at what cost, is **[open owner point O-3]**.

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
- **Allocation tolerances are not concentration rules [owner-decided, requirement 7].** The allocation band has a watch
  buffer (`allocationWatchBufferPp`): a weight within it of a bound is WATCH, a warning, and the buffer never widens the
  band. The concentration cap has no watch buffer: its status is OK or BREACH only. Both classifications compare
  doubles with the engine's existing comparison margin (1e-9 percentage point, a 2.2 rule kept unchanged); exposure
  figures use no margin at all. A figure, a status or a word of one rule is never used for the other.
- Tolerance (B7). "Within the rule's tolerance" applies to one figure and its own status, and is derived for display, not
  stored. Upper or lower: only when `policy[].status` is not BREACH. Concentration: only when
  `policy[].concentrationStatus` is OK. (A class at 46 %, band 30–50, cap 45 is WATCH for the band and a cap breach: its
  concentration figure is never "within tolerance".)
- Each figure states that it is relative to the policy at the valuation date and is not a trade size or realisable cash.
- A `WITHHELD` or `NOT_CALCULATED` block: no exposure amount is computed, shown or exported anywhere, even from the other
  fields of the file (§4.2, requirement 5).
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
- **[owner-decided, L3-2 and requirement 8]** The exact sum is authoritative. In 3.0.0, in all three block states,
  `reporting.totalMarketValue` MUST be that exact sum converted **once**, correctly rounded, to the historical number
  format (an IEEE 754 double); the exporter writes it so, and validators check it by equality, **with no epsilon**. The
  field stays labelled non-authoritative; no rule or screen computes anything from it.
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
- Figures may be shown with `NOT_RUN`, with "arithmetic replayed, source unavailable" beside each figure.
  **[owner-decided, requirement 9]** Without a source re-read (`NOT_RUN`), no result, figure, verdict, screen, briefing
  or export is called "source-verified", "source verified", "decision-ready" or an equivalent, in English or French.
  `DATA_QUALITY_CLEARED` does not imply `MATCH`. Only `MATCH` may read "source re-read". Even with `MATCH`, readiness
  for a decision remains a human judgement: no state of this contract is named "decision-ready".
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

- 2.x files keep their 2.x rules, with the 2.2 patch (D2 as corrected by A-E1R). **Any 2.x array selector is REJECTED
  (`FRESHNESS_SELECTOR_INVALID`) by both readers and the schema** (M18; done for 2.2 in `6de8866`).
- **[owner-decided, L3-4]** A 3.0 reader blocks any 2.x file that exempts a source file from the age check. Since A-E1R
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
- Expected reports come from the 2.2 validators at the A-E1R commit. **Departure from the review**, which named `1245955`:
  that commit still accepted the array selector withdrawn by A-E1R.
- Reports are compared after removing `contract_version`, `file` and `file_sha256`; everything else is identical,
  except the listed differences of §9.

## 11. Acceptance: the 16 test groups, retargeted, and three more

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
2. Selector: present in a 3.0 file, `FRESHNESS_SELECTOR_INVALID`. 2.x files: the A-E1R cases of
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
18. (L3-1, requirement 4) On an uncleared review, `APPROVE` through the page, the HTTP route, any command-line tool, a
    direct register call and a signed envelope is refused with `REVIEW_NOT_CLEARED` and nothing written; a register
    holding an `APPROVE` line on an uncleared review, appended by hand, fails chain verification; `DEFER`, `REJECT`,
    `ESCALATE` are recorded; a cleared review still accepts all four.
19. (Owner requirements 1, 5, 6, 9)
    (a) a file whose inputs all have `sha256Verified: true` but whose report has `sourceCheck: NOT_RUN` is never shown
    or reported as "source checked", "source verified" or "decision-ready";
    (b) each explicit unknown of §2.6 replaced by its false-like value (`overlap: false` for `null`, `PASS` for
    `UNKNOWN`, `VALID` for `UNDATED`, `0` for an UNAVAILABLE amount, `totalUnknown` removed, `MATCH` for `NOT_RUN`) is
    rejected or, for report-only fields, never displayed as known;
    (c) a `WITHHELD` file: no exposure amount appears on any screen, in the briefing, in any export or CSV, although the
    2.2 fields remain (§4.2);
    (d) the words "source-verified", "source verified" and "decision-ready", and their French, appear nowhere with
    `NOT_RUN`.

## 12. Status and order of work (M14)

| Item | Decision | Work |
| --- | --- | --- |
| OD-2, D2 fix in 2.2 | accepted 22 Dec 2026; corrected by L3-5 on 27 Dec | A-E1 (`1245955`), then A-E1R (`6de8866`, first named A-E3, and its evidence commit): IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED |
| C-1, undated input stops a 2.2 run | accepted 22 Dec 2026 | A-E1: IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED |
| Major version 3.0.0 (G-1) | accepted 22 Dec 2026 | this specification: PROPOSED |
| L3-1 to L3-4 | accepted 27 Dec 2026 | written into this document; not implemented |
| Nine requirements of the owner's directive | given 27 Dec 2026 | written into revision 3 (§13); requirement 5 met for the block, whole-file reading O-3; not implemented |

Order: 2.2 patch (done, not accepted) → this specification, revision 3 → targeted independent review L-3R of the
changed sections → owner acceptance → exporter, validators and replay → interface. No 3.0 code before acceptance.

## 13. The owner's nine requirements of 27 December 2026 (lot A-E2R) **[owner-decided]**

| # | Requirement (summary of the owner's words) | Sections | Rule in this document | Acceptance |
| --- | --- | --- | --- | --- |
| 1 | Exhaustive manifest of required files, no duplicates; a hash present is distinct from a source file actually checked | §3.1, §3.4, §6.4, §6.5 | exactly the six files, `INPUT_SET`; three facts kept apart (hash present, matched at run time, `sourceCheck: MATCH`) | group 1 (input set); group 19 (a) |
| 2 | `GENERATED` exemption strictly reserved to admissible metadata | §3.2 | only the workspace's own `meta.json`; `BASIS_NOT_ALLOWED` elsewhere; refused in a user manifest | group 1 (basis) |
| 3 | Every 2.2 financial invariant kept, the exact liquidity checks included | §2.3 | C01–C15, W01–W06 named; C07, C14, C15 exact; nothing loosened | group 17 |
| 4 | No approval of an uncleared review, alternative interfaces included; human remediation allowed | §3.4 | `REVIEW_NOT_CLEARED` in the register (every path), and in chain verification; `DEFER`, `REJECT`, `ESCALATE`, notes, new run allowed | groups 15, 18 |
| 5 | `WITHHELD` and `NOT_CALCULATED` strictly defined and checkable; no exposure amount deducible from the fields kept in a `WITHHELD` block | §4.1, §4.2, §4.4 | precedence, recomputed state, exact key list; block holds no amount, operand or total. The rest of the file still allows a rebuild: stated, open point **O-3** | groups 6, 9, 15; group 19 (c) |
| 6 | Closed, explicit schema; UNKNOWN never treated as FALSE | §2.6, §4.2 | closed at every level; explicit unknowns listed; a false-like reading does not conform | group 19 (b) |
| 7 | Allocation tolerances distinct from concentration rules | §4.4 | watch buffer for the band only; cap OK/BREACH only; tolerance phrase per figure and its own status | group 14 |
| 8 | OD-8: exact sum authoritative, one correctly rounded conversion to the historical format, no epsilon | §6.1 | exact sum; `totalMarketValue` its nearest double by equality | group 8 (20,000 books, one ulp rejected) |
| 9 | Without a source re-read, never "source-verified" or "decision-ready" | §6.5, §4.4 | words forbidden with `NOT_RUN`, EN and FR; no state named "decision-ready" | group 15; group 19 (d) |

## 14. Exhaustive resolution matrix of the L-3 findings

The owner's directive counts 26 findings of the first edition of the review: 7 blockers (B1–B7), 14 major (M1–M14) and
5 minor (first edition, numbered m1–m5 here). The second edition kept those numbers and added M15–M18, N1–N6 and A1–A2;
they follow, so that no finding is left out. Status values: **Resolved in text** (a normative rule and a test exist in
this document; nothing is implemented); **Resolved, owner-decided**; **Open owner point**; **Outside this document**
(resolved or to be resolved by another lot).

| Finding | Revised section | Normative rule | Acceptance test | Status |
| --- | --- | --- | --- | --- |
| B1 clearance with missing, unhashed or invalid inputs | §3.1, §3.4, §8 | exactly the six inputs, else `INPUT_SET`; `inputsCleared` iff dates PASS or valid EXEMPT, schema VALID, hash matched, completeness 100; six codes, sorted, empty iff cleared; `CLEARANCE_MISMATCH` | group 1: each entry removed, one duplicated, each failing check, `inputsCleared` flipped, a code added and removed; no amount when uncleared | Resolved in text |
| B2 `GENERATED` as an exemption | §3.2 | `GENERATED` only on the workspace's `meta.json`; `FILE` only on `portfolio.csv`; `BASIS_NOT_ALLOWED`; loader refuses a declared `GENERATED` | group 1: `GENERATED` on each CSV, `FILE` on each non-portfolio file, CLI manifest with `GENERATED` | Resolved in text (requirement 2) |
| B3 2.2 rules not carried into 3.0 | §2.1, §2.3 | every 2.2 rule kept except those named; rules chosen by exact version | group 17: every 2.2 rejection relabelled 3.0.0 still rejected; no `liquidityOpening` rejected | Resolved in text (requirement 3) |
| B4 approval of an uncleared review | §3.4 | `BLOCKED_DATA_QUALITY`, exit 3, `UNDATED`; `REVIEW_NOT_CLEARED` at the register for every interface and in chain verification; remediation allowed | groups 15, 18 | Resolved, owner-decided (L3-1, requirement 4) |
| B5 states not closed | §4.1, §4.2 | precedence WITHHELD > NOT_CALCULATED > CALCULATED; recomputed (`EXPOSURE_STATUS`); exact keys per state | group 6: each status in each other situation, each extra key, the double-condition file | Resolved in text (requirement 5, block); whole file: O-3 |
| B6 no field table; `overlap`, `reason`, `totalUnknown` | §4.2, §4.3 | key tables by state; `overlap` null iff upper or concentration UNAVAILABLE; `absent` list (role, reason) in order value, limit; empty `absent` needs `totalUnknown: true`; AVAILABLE has neither | group 10: examples validate; four absence patterns; group 9: `overlap` false for null | Resolved in text. Departure: `absent` names the operand role, not the core's free `source` text |
| B7 tolerance wording and two statuses | §4.4 | phrase per figure and its own status (`status` for upper/lower, `concentrationStatus` for concentration); derived, not stored | group 14: 0.0001 case; 46/50/45 case shows the breach | Resolved in text (requirement 7) |
| M1 float sum not reproducible | §6.1 | exact sum of shortest round-trip texts of `policy[].marketValue`; `totalMarketValue` its nearest double, by equality, all states; `portfolioTotal` equal to it | group 8: 20,000 seeded books accepted; one ulp changed rejected | Resolved, owner-decided (L3-2, requirement 8) |
| M2 `NOT_CALCULATED` list incomplete | §4.1 | closed list `LABEL_TOO_LONG`, `TOO_MANY_CLASSES`, `VALUE_TOO_LONG`; other core failures stop the run | group 6: each bound and one past it | Resolved in text |
| M3 stale file: refused or marked | §3.4 | engine still refuses stale and future-dated files; those codes reached only by outside files | group 1: stale and future upload refused, nothing saved | Resolved in text (keeps today's stricter rule) |
| M4 history fixtures not makeable | §10 | 2.1.0 from tags; 2.2.0 from a named unreleased commit; 2.0.0 reconstructed; compare without `contract_version`, `file`, `file_sha256` | group 4 | Resolved in text. Departure: expected reports from the A-E1R validators, not `1245955` |
| M5 other 2.x verdict changes | §2.1, §9 | listed differences: D2, strict versions, block in 2.x, non-finite numbers; missing or null version `UNSUPPORTED_VERSION` | groups 3, 5: one case per difference, before and after | Resolved in text |
| M6 "closed under 2.2" overstated | §9 | exact scope stated; "date basis not recorded" for every 2.x file, "date not declared" for status VALID; 2.x exempting files rejected | group 15: P3 file in EN and FR | Resolved, owner-decided (L3-4); blocking 2.x VALID inputs: open point O-2 |
| M7 provenance of settings | §6.2 | one pointer per operand: CSV cell or setting; settings have no date basis; DECLARED weaker than FILE | group 13: cap from form and YAML; a cap pointing to a CSV rejected (`POINTER`) | Resolved in text |
| M8 currency basis | §5 | `reporting.currencyBasis`; display by basis; pinned ISO list, `XXX`, `XTS` excluded; list change listed | groups 9, 15: both bases shown; mismatch, lower case, unknown code rejected | Resolved in text; one display phrase in O-1 |
| M9 file-backed mode undefined | §6.5 | Python only; `sourceCheck` in the report, never in the run file; MISMATCH rejects; loader's record counting and cell conversion; storage of exact bytes listed as work | group 13: changed cell, changed file, missing file, wrong pointer, blank line; Windows round trip | Resolved, owner-decided (L3-3, requirement 9) |
| M10 unproven INVALID | §4.2 | `error` and `lexeme`, or `lexemeOmitted: TOO_LONG`; `REFUSAL_UNJUSTIFIED`; unchecked listed | group 9: valid lexeme marked INVALID rejected; omitted listed as unchecked | Resolved in text |
| M11 `GENERATED` and day dates | §3.2 | `GENERATED`: `asOf` = `manifest.generated`, `freshness` null; a day is its end, capped at the cutoff | group 1: run two hours after the cutoff accepted, `meta.json` EXEMPT | Resolved in text |
| M12 text rules differ in Python and JS | §2.1, §2.2 | code points; whole-string ASCII patterns; canonical decimal pattern; version by exact equality | shared vectors: emoji label, trailing newline, non-ASCII digit | Resolved in text |
| M13 untestable criteria | §8, §11 | codes fixed in §8; figure bound 1,024; test 12 NOT_EXACT only; mutations listed; minimum counts in group 8 | §8 and §11 match row for row | Resolved in text |
| M14 "accepted" for decision and work | §12, §11 | decision and work told apart; test 4 exception stated | text check | Resolved in text |
| m1 schema file (= N1) | §2.4, §2.6 | `run_output.v3.schema.json` for 3.0.0, closed; 2.x schema unchanged for 2.x | group 16 | Resolved in text (requirement 6) |
| m2 unchecked blocks | §2.5, §7 | 3.0.0: unknown top-level key `UNKNOWN_BLOCK`; 2.x: warning W08 | group 3 | Resolved in text |
| m3 French words | §4.4 | seven phrases approved; three more proposed | group 15 | Seven resolved (owner-approved wording); three: open point O-1 |
| m4 LIQ-002b numbering (= N2) | §1 | 2.3.0 stays reserved; 3.1.0 would fit after 3.0 | none needed | Resolved in text: noted, no decision needed now |
| m5 fields compared per absence reason | §8 (`EXPOSURE_ABSENT`) | MISSING: pointer; NOT_EXACT: pointer and `policy[]` number present and finite; INVALID: pointer, `error`, `lexeme` re-read | group 9 | Resolved in text |
| M15 non-finite numbers (2nd ed.) | §2.5, §8, §9 | `NaN`, `Infinity`, overflow: `UNREADABLE` in both, every version | group 3 | Resolved in text |
| M16 unknown top-level block (2nd ed.) | §2.5, §7, §8 | `UNKNOWN_BLOCK` in 3.0.0, the four other measures included; W08 in 2.x | group 3 | Resolved in text |
| M17 shortened amounts (2nd ed.) | §4.4 | a shortened amount says so and gives the exact text; non-zero never shown as zero | group 15: 0.004, 0.0001, 20 digits, EN and FR | Resolved in text |
| M18 2.x array selector (2nd ed.) | §3.3, §9 | every 2.x array `FRESHNESS_SELECTOR_INVALID` in both readers and the schema | group 2 | Resolved in text; 2.2 readers fixed by A-E1R (`6de8866`, evidence in `A-E1R-D2-EVIDENCE.md`) |
| N3 age limit printed (2nd ed.) | §3.4 | every verdict prints `freshnessMaxH` | group 15 | Resolved in text |
| N4 "none is weakened" (2nd ed.) | §11 | exception for test 4 stated | text check | Resolved in text |
| N5 "linked review" (2nd ed.) | §9 | link recorded outside the run file | text check | Resolved in text |
| N6 no model computes a figure (2nd ed.) | header | stated | text check | Resolved in text |
| A1 A-E1 array regression (2nd ed.) | — (2.2 code) | selector absent or `"all"` only | `contract/tests/test_freshness_selector.py`; `A-E1R-D2-EVIDENCE.md` | Outside this document: fixed by A-E1R, not accepted |
| A2 A-E1 disclosure (2nd ed.) | `CONTRACT-2.2-SECURITY-PATCH.md` §5; group 15 | disclosure corrected | browser test on a P3 file (group 15) | Disclosure corrected; the test rename and the browser test are code, not done in this docs-only lot |

## 15. Open owner points

| Id | Question | Recommendation |
| --- | --- | --- |
| O-1 | Approve three more phrases of §4.4 not covered by the approval of 27 December ("stated in the files", "overlap unknown", "source re-read", with their French) | approve, adjusting words if wished |
| O-2 | Must a 3.0 reader block a 2.x file with an input of status `VALID` (dated at receipt, only from unreleased `5db99c6`)? | block, as a listed difference |
| O-3 | Requirement 5 read for the whole file: must a `WITHHELD` file also withhold the fields from which an exposure can be rebuilt (`policy[]` amounts and percentages, `totalMarketValue`, the cap, `exceptions[]` texts, the briefing)? This document meets it for the block only (§4.2) | keep the 2.2 fields and forbid any computation or display of the amount (as written); the stronger reading would hide the data needed to fix the inputs and change the 2.2 invariants |

CLE-D4 (Capital Liquidity Engine output) stays open and untouched; the engine is gated.
