# Run-output contract 3.0.0: specification

**Status: PROPOSED, revision 5 (28 December 2026, lot A-E3S).** Not accepted. Revision 1 (`f981086`, lot A-E2) was
reviewed separately and read-only (`L3-SPEC-REVIEW.md`, outside this repository; second edition of 27 December 2026,
verdict "approvable with corrections"; a review by an AI agent, not human assurance). Revision 2 (`080146a`, committed
under the earlier lot name A-E4) resolved its findings; revision 3 adds the owner's conditions of 27 December 2026 (nine
requirements, §13) and the exhaustive resolution matrix (§14). Revision 4 corrects the findings of the independent
review L-3R of `44433eb` (`L3R-SPEC-REVIEW.md`, outside this repository; §14.2). It was written by the session that made
that review, so it needs a check by another reader. Revision 5 makes the three text corrections of the independent
check L-3R2 of revision 4 (`L3R2-SPEC-RECHECK.md`, outside this repository; N-B1 to N-B3, §14.3) and records the owner's
decisions O-1 to O-5, confirmed on 28 December 2026 ("Oui, je confirme"), as amended the same day by the owner's
directives C and D (`ADDENDUM-L3-DECISIONS.md`, last two sections), which take precedence where they differ. Revision 5
was committed in two steps (`420e66b`, then a second documentation commit for directives C and D). The owner's
confirmation of those decisions is not acceptance of this specification (gate G1, §12). History is not rewritten.

**Amendment A1 (29 December 2026, owner directive F), §16.** The text above and below is the one the owner accepted at
gate G1 on 29 December 2026, commit `32b8c01e7977b780bdda3acdbf3f333427d9b677` (SHA-256 of this file then:
`444c30e751bc349c38f1a63b08f4bd0674b7b14460392209daac465ca4b1c9df`), left as it was. §16 completes §2.5, §3.1, §3.4,
§4.2, §5, §6.2, §6.3 and §8; where they differ, §16 prevails. Short pointers mark the places a reader would otherwise
be misled.

**Amendment A2 (29 December 2026, owner directive G), §17.** It records the acceptance of lot 1 and of A1, and two
readings: one leading byte order mark is accepted, and W04 is still emitted on an undated input declared otherwise. It
changes no rule.

**Amendment A3 (30 December 2026, owner decision), §18.** It records the acceptance of this text with A2 (SHA-256
`557042fc408a14998dfeefbb834fb648d94906574af947dde6b8dc5ae0061bae`), makes the 2.x reading of §17.3 the owner's, and
adds the two register codes `RUN_FILE_UNREADABLE` and `VERDICT_NOT_COMPUTED` (§18.3). It changes no validator rule.

Owner standing, marked in the text:
- **[owner-decided]**: L3-1 to L3-4 (`ADDENDUM-L3-DECISIONS.md`, outside this repository), and the nine requirements of
  the owner's directive of 27 December 2026 (same file, second section);
- **[owner-approved wording]**: seven phrases approved on 27 December 2026 (review §9), seven more approved as O-1 on
  28 December 2026, and the O-5 phrase in French and English (directives C and D, 28 December 2026); wording only;
- **[owner-decided, O-n]**: the owner's decisions O-1 to O-5 of 27 and 28 December 2026 (`ADDENDUM-L3-DECISIONS.md`, last
  three sections), listed with their dates in §15. No owner point is open in this revision.

The document as a whole stays PROPOSED until the owner accepts it. This document is not its own review. No 3.0 code may
be written before acceptance (§12). Contract 2.2 stays in force.

Sources: the reprise plan of 22 December 2026 §4 (`REPRISE-PLAN-AND-DESIGN.md`), the contract 2.3 design review of 21
December 2026, the reviews L-3, L-3R and L-3R2, and the code at `f981086` plus the 2.2 lots A-E1R (`6de8866`, first
committed as A-E3, and its evidence commit) and A-E1S (`21130b4`), which is the 2.2 baseline of this document (N-m4). Words: MUST and MUST NOT are requirements. "Validators" means the Python validator and the browser
rules of 3.0, which MUST give the same verdict and the same codes. No model (LLM) computes, checks or words a figure, a
check or a verdict anywhere in this contract.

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
- **Labels (N-m3).** Asset-class names (`policy[].asset`, `concentration[].holder`, `economicExposure.assets[].asset`)
  have at least 1 code point, no character of Unicode category Cc or Cf (so no newline, tab, U+001C
  to U+001F or U+FEFF), and do not begin or end with white space, white space meaning exactly U+0020, U+00A0, U+1680,
  U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F and U+3000 (the same set in Python and JavaScript once Cc and Cf are
  excluded). Otherwise `TEXT_RULE`. Length is not part of this rule: over 200 code points is `NOT_CALCULATED`
  (`LABEL_TOO_LONG`, §4.1). Under 3.0 the loader refuses such a label by file and row before any rule, so the engine
  never exports one; this refusal is a listed intended change for new runs (§9). 2.x files keep the 2.2 reading.
- Shared vectors, in group 9 of §11 (N-m7): a label of 150 emoji is 150 code points, valid in both; a label ending with
  a newline or with U+FEFF is `TEXT_RULE` in both; a numeric text with a non-ASCII digit (`"١٠٠"`) is `TEXT_RULE` in
  both; a version `"3.0.0\n"` is `UNSUPPORTED_VERSION` in both.

### 2.3 What 3.0.0 keeps from 2.2.0 (B3)
A 3.0.0 file obeys every 2.2.0 rule (C01 to C15, W01 to W06), except those this document replaces: C08 and W03 for
`asOf: null`, W04 for the `UNDATED` status (§3.4), and the selector (§3.3). `liquidityOpening` is required, and the cash
and stress paths are replayed exactly, as in 2.2.0. **[owner-decided, requirement 3]** In particular these 2.2 financial
invariants are kept unchanged, with their current tolerance where they have one and none where they have none:

| Rule | Kept as in 2.2.0 |
| --- | --- |
| C01–C04 | unique identifiers; review items linked; exceptions from the reported run; the run is a draft, never approved |
| C05, C06, C11 | band order; current and target sums (0.05 pp per sleeve, a rounding rule on exported percentages, not on amounts) |
| C12 | allocation status and drift against the band and the watch buffer; in 3.0.0 the status on the exact weight of §2.8, not the exported one **[owner-decided, O-4]**; bounds, buffer, cap and margin unchanged; the drift check stays on the exported numbers |
| C07 | liquidity cumulative: net flow = inflows − outflows, cash carried forward, status against the floor; **exact decimal replay, no tolerance** |
| C10 | concentration status against observed and limit; in 3.0.0 on the exact weight of §2.8, not the exported one **[owner-decided, O-4]**; bounds, buffer, cap and margin unchanged |
| C13 | manifest consistency |
| C14 | stress scenarios are the base forecast scaled by their factors, cumulative; **exact replay**, funding gap included |
| C15 | the opening cash is the first point of the forecast, equals the market value of the cash sleeve, and is tested against the floor at the cutoff (`cash < floor` strict and exact); row and opening floors equal the policy floor |
| C09, W01–W06 | enumerations and warnings |

No 3.0 rule may loosen one of them. The one named exception to requirement 3 is O-4 **[owner-decided, directive C, 28
December 2026]**: C10 and C12 judge the exact weight instead of the exported one, with every threshold, the watch buffer,
the cap and the authorised 1e-9 point margin unchanged (§2.8); 2.x files keep the 2.2 comparison. Engine and validators
make this change in the same lot (§12, lot 3), with the independent threshold and mutation tests of group 20 (a). Any
correction of the same defect in contract 2.2 is a separate lot with its own non-regression check, outside this
document, and is not defined here. For an `EXEMPT` entry (§3.4) the 2.2 date rules and W03 do not apply. Acceptance (N-B3): every 2.2
rejection case, relabelled 3.0.0, is still rejected by the same rule, or by `INPUT_SET` when the fault is in the list of
inputs, or by `WEIGHT_MISMATCH` when only an exported weight is wrong (O-4, R3-1); a file with several faults reports those of its first failing stage (§8; §11, group 17).

The `completeness` pattern of §3.4 is stricter than the 2.2 reading of `21130b4` (`"1e2"`, `" 100"`, `"150%"` and
`"100."` are accepted by 2.2 and refused by 3.0). This changes no engine file, since the engine never writes the field;
2.x files keep the 2.2 reading (N-m9).

### 2.4 Schema file (minor 1)
3.0 has its own schema file, `contract/run_output.v3.schema.json`; `contract/run_output.schema.json` keeps serving
2.0.0, 2.1.0 and 2.2.0 unchanged. A reader selects the schema by the exact `contractVersion` (§2.1).

### 2.5 Readable JSON, finite numbers, closed top level (M15, M16)
- Both validators refuse non-standard JSON and non-finite numbers (`NaN`, `Infinity`, `-Infinity`, and any literal that
  overflows a double, e.g. `1e999`) as **`UNREADABLE`**, in every field and every version (Python's `json` accepts `NaN`
  by default; it MUST be refused, as the browser's parser does).
- **Every JSON number is converted to a double before any rule** (R-m1), integer literals included, so that Python and
  the browser read the same value; `9007199254740993` is `9007199254740992` in both. An integer too long for a parser is
  `UNREADABLE`, never a crash.
- A 3.0.0 file with a top-level key not defined by this contract is **REJECTED (`UNKNOWN_BLOCK`)**. This also keeps the
  four other measures (potential liquidity, estimated opportunity, approved intervention, verified outcome) out of the
  whole file, not only out of the exposure block. In 2.x files, unknown top-level keys stay accepted, with warning W08.

### 2.6 Closed schema; unknown is never false **[owner-decided, requirement 6]**
- `contract/run_output.v3.schema.json` is closed at every object level (`additionalProperties: false`) and lists every
  key, its type and when it is present (§2.7; §4.2 for the exposure block). The schema and both validators change
  together.
- A value that is not known is written as an explicit unknown, never as `false`, `0`, `""` or an absent key that a
  reader would default to false: `overlap: null`; `freshnessStatus: UNKNOWN`; computed status `UNDATED`; `UNAVAILABLE`
  figures; `sourceCheck: NOT_RUN`. An absent `completeness` is shown as "not measured", never as complete (R-m2). A
  reader that treats any of them as false, zero, PASS, `MATCH` or "no overlap" does not conform. Each has a mutation in
  §11 group 19 (b) (the unknown replaced by its false-like value).
- A boolean field is used only where both values are known facts (`additive`, `inputsCleared`, `sha256Verified`).

### 2.7 Keys of a 3.0.0 file (R-M7)
The keys are those listed in the 2.2 schema (`contract/run_output.schema.json` at `44433eb`), at the same places, with
the changes below. Any other key is rejected: `UNKNOWN_BLOCK` at the top level, `EXPOSURE_SHAPE` in the exposure block,
`UNKNOWN_KEY` anywhere else.

| Place | Change against the 2.2 schema |
| --- | --- |
| top level | new, required: `inputsCleared`, `inputsClearanceCodes`, `economicExposure`; `liquidityOpening` required |
| `reporting` | new, required: `currencyBasis` (§5), `currencyList` = `{"published": <YYYY-MM-DD>, "amendment": <text>}`; `totalMarketValue` required |
| `validationPolicy` | removed: `freshnessAppliesTo` (its own code, §3.3) |
| `policy[]` | `marketValue` required, a number of 0 or more |
| `inputs[]` | new, required: `asOfBasis`; `kind` required; `asOf` and `freshness` may be `null` (§3.2) |
| `manifest` | new: `configSha256`, present if and only if a pointer uses `config:` (§6.2) |
| `exceptions[].timeline` | `detected`, `reviewDue` (may be `null`) |
| `exceptions[].trail[]` | `state`, `ts`, `note` |
| `liquidityStress[].path[]` | the six keys of the 2.2 schema |

`exceptions[].facts` holds `run`, `evaluated_by`, `input_rows` and, by `rule`:

| `rule` | Other keys |
| --- | --- |
| `allocation_band` | `weight_pct`, `min_pct`, `max_pct`, `target_pct`, `drift_pp` |
| `concentration_cap` | `weight_pct`, `cap_pct` |
| `liquidity_floor`, opening (`LIQ-OPENING`) | `opening_cash`, `floor`, `shortfall` |
| `liquidity_floor`, period | `projected_cash`, `floor`, `net_flow` |
| `compliance_register` | `category`, `source_ref`, `materiality_provided` |
| `manager_watchlist` | `asset_class` |

An unknown `rule` is a structure error (`UNKNOWN_KEY`).

### 2.8 Weights and statuses agree with the money (R-B2)
2.2 does not compare `policy[].current` with `marketValue`, nor check `concentrationStatus`. 3.0.0 adds, in all three
block states; nothing of 2.2 is loosened:
- the **exact weight** of a class is 100 × its market value / the reference total (§6.1), as an exact fraction;
- `policy[].current` differs from it by at most 5e-7 + 1e-9 percentage point: the export's rounding to six decimals and
  the engine's existing margin, on a percentage, never on an amount (`WEIGHT_MISMATCH`);
- `concentration[]` holds exactly one row per class (`holder`), with `observed` equal to that class's `current` and
  `limitPct` equal to `concentrationCapPct` (`WEIGHT_MISMATCH`);
- `concentrationStatus` is `OK` or `BREACH`, and is `BREACH` if and only if the class's `concentration[]` row is
  `breach`, itself checked by C10 (`CONCENTRATION_STATUS`).
- C10 and C12 do not judge a weight that is undefined (a book of zero, a `holder` that is not a class, a duplicate
  class); C01, `EXPOSURE_TOTAL` or `WEIGHT_MISMATCH` reports the fault (R3-1).

**[owner-decided, O-4, 28 December 2026] One comparison, on the exact weight.** The engine, the briefing and both
validators apply one comparison: the exact weight against the decimal of the shortest text of each limit and of the
buffer, with an exact margin of 1e-9 percentage point. C10 reads the weight of the row's class. Thresholds, watch buffer,
cap, the strict comparison and the margin do not change; only the weight that is compared changes, exact instead of
rounded to six decimals. No exposure figure uses any margin. 2.2 files keep the 2.2 comparison. Under 2.2 an excess
between 1e-9 and about 5e-7 point (0.10 above 54,000,000 on a book of 120,000,000, maximum and cap 45 %) makes the engine
export BREACH while its own validator rejects the file; under 3.0.0 the same file is accepted with BREACH and an exact
exposure of 0.1, and a file whose statuses were edited to hide that breach is rejected (C10, C12). An excess of at most
1e-9 point stays OK by the kept margin, and its exact amount is still shown. The engine and the validators change in
the same lot (§12, lot 3): until then the validators of lot 1 keep the 2.2 comparison for C10 and C12, otherwise an exact
validator would reject the engine's float statuses. A correction in 2.2 would be a separate lot (§2.3).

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
- `GENERATED` only on the entry whose `file` is `meta.json` and `kind` is `meta`, and only when the local workspace
  wrote that file itself. **No manifest may contain `GENERATED`**: the loader refuses it, whoever wrote the manifest
  (R-M2). The local server tells the engine that it wrote `meta.json` through an in-process argument, never through a
  file, an environment variable or a command-line option. A `meta.json` supplied by the user (command line) is
  `DECLARED` or `NOT_DECLARED`. Validators cannot prove who wrote `meta.json`; the validation report says so for a
  `GENERATED` entry.

Dates (M11):
- `GENERATED`: `asOf` equals `manifest.generated` (the run's own time), may follow the cutoff, and is not age-checked.
  Any other `asOf` on a `GENERATED` entry is `BASIS_NOT_ALLOWED`.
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
- computed status: as in 2.2, plus **`UNDATED`** for an UNKNOWN entry, which is never `VALID` or `VERIFIED`. For an
  `EXEMPT` entry it follows from schema, hash and completeness only: a date after the cutoff does not make it `INVALID`.
- `completeness`, when present, is a whole-string match of `(100(\.0+)?|[1-9]?[0-9](\.[0-9]+)?)%?`, else `TEXT_RULE`.

`inputsCleared` is true **if and only if** every entry has `freshnessStatus` PASS or a valid EXEMPT, `schema: VALID`,
`sha256Verified: true`, and no `completeness` below 100.

**A hash present is not a source checked [owner-decided, requirement 1].** Three facts are kept apart, in fields and in
words:
- *hash present*: `sha256` is 64 lower-case hex characters (checked by the validators);
- *hash matched at run time*: `sha256Verified: true`, the engine's own report when it read the file; the validators
  cannot recompute it from the run file and only check its type;
- *source file checked by a reader*: `sourceCheck: MATCH` in the validation report (§6.5), and nothing else. No field,
verdict or screen may present the first two as the third. The 2.2 names stay, with a fixed meaning (R-m3): input status
`VERIFIED` means only "hash matched at run time" and is never displayed as "verified"; `sourceVerifiedClaim` is shown,
if at all, only as a claim of the files that was not checked. `inputsCleared` uses the second as a condition, never as
proof that a reader saw the file. `inputsClearanceCodes` is the sorted list, without duplicates, of:
`INPUT_DATE_UNKNOWN`, `INPUT_STALE`, `INPUT_DATE_AFTER_CUTOFF`, `INPUT_SCHEMA_INVALID`, `INPUT_HASH_MISMATCH`,
`INPUT_PARTIAL`; it is `[]` if and only if `inputsCleared` is true. Both fields are at the top level of the file. A
stored value that differs from the recomputed one REJECTS the file (`CLEARANCE_MISMATCH`).

With `inputsCleared: false`, both validators return `BLOCKED_DATA_QUALITY` (exit code 3), and every entry that is not
cleared, UNKNOWN ones included, is in `failing_inputs`. The briefing and every screen carry the mark and the codes.
Every verdict prints the age limit it applied (`freshnessMaxH`), since the writer sets it (N3).

**[owner-decided, L3-1 and requirement 4]** `APPROVE` is accepted **only if the verdict recomputed on the bytes of the
saved run file is `DATA_QUALITY_CLEARED`** (R-B1). `BLOCKED_DATA_QUALITY`, `REJECTED` for any reason, `UNREADABLE` and
an unsupported version all refuse it, even when `inputsCleared` is true. **[owner-decided, O-2]** `APPROVE` is also
refused on **every 2.x review**, whatever its verdict, because its date basis was never recorded (§9). The refusal has
the stable code `REVIEW_NOT_CLEARED` and writes nothing.
- **Every path.** The page, the HTTP route, a command-line tool, a direct call of the register
  (`decisions.append_decision`), a signed append and the submission of a signed envelope (in the security work,
  `reviewers.append_signed` and `reviewers.submit`). These paths do not share one writer today, so the rule is **one
  function that every writer calls** under the register's lock, just before writing. An interface may also refuse
  earlier, never later.
- **Verdict.** It comes from the 3.0 Python validator, which MUST be part of the installed package (today `contract/` is
  not; R-m5). If the verdict cannot be computed, `APPROVE` is refused.
- **Three separate results for every register (N-B2; O-5 as amended by directive C).** Integrity and eligibility are
  computed independently of each other. Effect is computed from both and from the register's own rules. Each is
  reported on its own:
  1. *Integrity*, the cryptographic integrity of the register. Computed by replaying the register's own rules on every
     line exactly as it was written: hash chain, signatures, journal anchors, binding to the bytes of the saved run file
     (`CONTENT`), and the order rules (round, makers, `supersedes`). An `APPROVE` that passed those rules keeps its effect
     on the later checks of those rules, so this section never makes a genuine register fail. Reported as `PASS` or
     `FAIL`, with the first failing line and its cause. Only a `FAIL` here is corruption, and only a `FAIL` stops the
     register from being extended. Real integrity faults keep blocking, whatever the eligibility.
  2. *Eligibility*, the financial admissibility of each `APPROVE` line. Computed by the function above on the verdict
     recomputed from the saved run file; an `APPROVE` on a 2.x review is never eligible under 3.0. Reported line by
     line: eligible; `APPROVED_NOT_CLEARED` on any review that is not 2.x (R3-5); `APPROVED_UNDER_2X` on a 2.x review. Ineligibility is
     never reported as corruption, never changes the integrity result, and never blocks an authorised remediation.
  3. *Effect*, the operational effect and the count towards a quorum (R3-B1). Integrity `PASS` and eligibility are
     both necessary: without either, an `APPROVE` line is never in force and never counted. When both hold, the
     register's own rules decide. In an unsigned register, only the latest line of an item can be in force. In a signed
     register, any later proposal on the item (`DEFER` or `ESCALATE`) cancels the effect of the approvals recorded
     before it, whether it continues the open round or opens a new one; a `REJECT` closes the round as rejected; the
     item is approved only when the approvals recorded since the latest proposal reach the quorum. Reported per item:
     approved and in force, or not. An ineligible line is never shown, exported, counted or used as approved.
- **No global result hides an ineligible approval.** The output of `cio-control verify`, its final summary line, and
  every screen that shows the state of a register state separately the number of ineligible approvals and name each
  one (line, item, code), even when integrity passes. "All passed", "verified", "OK" or any equivalent, in English or
  French, never stands alone while there is one. `verify` fails on an integrity `FAIL` and on an `APPROVED_NOT_CLEARED`
  line, naming the cause. On a 2.x review **[owner-decided, O-5, 28 December 2026]** an earlier
  `APPROVE` is kept, never in force under 3.0 and never counted, and reads "Approval recorded under contract 2.x —
  without effect under contract 3.0." / « Approbation enregistrée sous le contrat 2.x — sans effet sous le contrat 3.0. »,
  with the verdict of that review beside it; `verify` does not fail for this reason alone, but its summary still counts
  and names it. Old lines are never rewritten and never re-signed.
- **Remediation stays open.** Only an integrity failure stops a register from being extended. `DEFER`, `REJECT` and
  `ESCALATE` can therefore be recorded after an ineligible line, under the register's own rules, signed-role rules
  included. Two cases need a new run instead: a signed review whose saved file changed after a signature (`CONTENT`),
  and a file that cannot be parsed. A new run with declared dates is a new review. Lines recorded earlier are never
  altered.
- **Quorum.** All signed lines of a review are bound to the same bytes, so eligible and ineligible approvals of one
  review cannot mix.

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
- `policy[].current` and `drift`, and `concentration[].observed`: with **one** amount, such as `liquidityOpening.cash`,
  they give the total, hence every exposure, even without the fields above (L-3R rebuilt the sample's 3,600,000 this
  way);
- `exceptions[]`: the `observed`, `permitted`, `deviation` and `risk` texts, and `facts` (weight, minimum, maximum, cap);
- `reviewQueue[].rationale` and the briefing, which state the same facts in words. The requirement therefore holds **for
the fields kept in the block, not for the whole file**. Removing those fields would hide the data the reviewer needs to
correct the inputs, stop the 2.2 invariants kept by requirement 3 that read them (C05, C06, C10, C12, C15; and C07
and C14, which start from the opening cash; C11 reads only targets, N-m7) and widen the product's scope. This document does **not** claim that a
`WITHHELD` file hides every exposure, nor that an exposure is mathematically impossible to rebuild from the other
accessible data. **[owner-decided, O-3, 28 December 2026]** `WITHHELD` is a financial governance state, not a
confidentiality mechanism; the historical fields needed for diagnosis and remediation are kept. It requires instead that no reader, screen, briefing, export or tool computes,
shows or exports, or uses as a validated result, an exposure amount for a `WITHHELD` or `NOT_CALCULATED` block, and
that the state reads "exposure withheld: inputs not cleared".

Each element of `assets`:

| Key | Type |
| --- | --- |
| `asset` | text, equal to `policy[i].asset` |
| `marketValue` | operand, always with a `text`: never absent (below) |
| `minimumPct`, `maximumPct` | operand |
| `upper`, `lower`, `concentration` | figure |
| `overlap` | `null` **if and only if** `upper` or `concentration` is UNAVAILABLE (B6: unknown is not "no overlap"); else `true` if and only if both amounts are non-zero; else `false` |
| `dateBasis` | `DECLARED` or `FILE`, §6 |

**Formulas (R-M3; method `evi-exposure/1`, `EVI-001-SPECIFICATION.md`).** A is the class's market value, T the reference
total (§6.1), percentages are the operands' texts. All are exact and unrounded:

| Figure | `amount` | `limitAmount` |
| --- | --- | --- |
| `upper` | max(0, A − T × maximum / 100) | T × maximum / 100 |
| `lower` | max(0, T × minimum / 100 − A) | T × minimum / 100 |
| `concentration` | max(0, A − T × cap / 100) | T × cap / 100 |
| `portfolioTotal` | T | absent |

A **figure** is either
- `{"state": "AVAILABLE", "amount": <canonical text>, "limitAmount": <canonical text>}`; or
- `{"state": "UNAVAILABLE", "reason": "NOT_EXACT"|"INVALID"}`, the reason of its limit operand, with no other key. A
  figure is UNAVAILABLE if and only if its limit operand has no `text`. `portfolioTotal` is always AVAILABLE.

**No absent market value (R-B3, R-M4).** The loader refuses a missing or inexact market value, and a class without one
has no weight and no total. So `policy[].marketValue` is required, and the reasons `MISSING` and `totalUnknown` of the
core and of revision 3 do **not** exist in this contract: a file that declares a number absent while it holds it could
hide a breach. If the core ever returns them, the run stops.

`amount` and `limitAmount` are JSON strings, never numbers, never `null`. `limitAmount` is the minimum, maximum or cap as
money (E3), distinct from the percentage operand. No key named `total`, `sum`, `net` or `aggregate` holds an exposure
(E1). Bounds (M13): an operand at most **256** code points; a figure's text at most **1,024** code points.

An **operand** is either `{"text": <canonical text>, "pointer": <pointer>}`, or, for a limit only:
- `{"reason": "NOT_EXACT", "pointer": <pointer>}`: the text is unknown, does not denote the number of the file (§6.3),
  or is not of the form `[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?`;
- `{"reason": "INVALID", "error": <code>, "pointer": <pointer>, ...}` with either `"lexeme"` (the refused text, at most
  256 code points, shown as text only) or `"lexemeOmitted": "TOO_LONG"`.

Exponents (N-m1): leading zeros of an exponent are ignored for its value and for its length bound, so `1e-00001` reads
as 0.1, as the engine reads it, and its canonical text is `0.1`. Without leading zeros the exponent has at most 4 digits;
otherwise the operand is `INVALID` with `TOO_LONG`.

`error` is one of this closed list (R-M1), the first that holds in this order (a text over 256 code points is always
`TOO_LONG`, with its lexeme omitted):

| `error` | Meaning |
| --- | --- |
| `NEGATIVE` | below zero as written (`-1e-400`, which a double reads as zero) |
| `TOO_LONG` | text, exponent or canonical form beyond 256 (`1e-300`) |
| `PERCENT_RANGE` | above 100 as written, though not as a double |
| `LIMIT_ORDER` | on **both** limits of a class, each readable alone, when the exact minimum is above the exact maximum |

Validators check the claim (M10):
- a `lexeme` MUST have the form above and `float(lexeme)` MUST equal the number of the file (`CROSS_CHECK`); so an
  invented text such as "fifty" is rejected;
- the reading rule applied to `lexeme` MUST give the stated `error`; for `LIMIT_ORDER` the two lexemes are compared.
  Otherwise `REFUSAL_UNJUSTIFIED`;
- two limits given as `text` with the minimum above the maximum are rejected (`LIMIT_ORDER`).

`NOT_EXACT` and an omitted lexeme cannot be checked from the file. Each gives warning **W10 `OPERAND_UNCHECKED`** with
the class and the operand, and the screen says that exposure was not checked for that limit. `lexeme` is the only user
text allowed in the block (it replaces revision 1's "no free text" rule, which contradicted keeping a refused text).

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
A class of the same book whose maximum was written `1e-300`, too long once written out:
```json
{"asset": "Legacy Holdings",
 "marketValue": {"text": "40000", "pointer": {"inputFile": "portfolio.csv", "record": 4, "column": "market_value"}},
 "minimumPct": {"text": "0", "pointer": {"inputFile": "policy.csv", "record": 5, "column": "min_pct"}},
 "maximumPct": {"reason": "INVALID", "error": "TOO_LONG", "lexeme": "1e-300",
                "pointer": {"inputFile": "policy.csv", "record": 5, "column": "max_pct"}},
 "upper": {"state": "UNAVAILABLE", "reason": "INVALID"},
 "lower": {"state": "AVAILABLE", "amount": "0", "limitAmount": "0"},
 "concentration": {"state": "AVAILABLE", "amount": "0", "limitAmount": "45000000"},
 "overlap": null, "dateBasis": "DECLARED"}
```
`NOT_CALCULATED`: `{"status": "NOT_CALCULATED", "method": "evi-exposure/1", "measure": "CAPITAL_EXPOSURE",
"additive": false, "currency": "USD", "code": "LABEL_TOO_LONG"}`.
`WITHHELD`: the same keys with `"codes": ["INPUT_DATE_UNKNOWN"]` instead of `code`.

### 4.4 Presentation (OD-13, E2, B7, minor 3)
- Approved limit words (OD-13): EN "above maximum", "below minimum", "above concentration cap"; FR "au-dessus du
  maximum", "en dessous du minimum", "au-dessus du plafond de concentration".
- Never loss, gain, saving, cash available, at risk, trade size, opportunity, to buy, to sell. Amounts without a sign;
  no sum, net or average across classes, figure kinds or measures, anywhere (screen, briefing, export, CSV).
- Each figure is formatted from its text, never from `Number()`. UNAVAILABLE is shown with its reason, never as 0, a
  blank or a dash. `overlap: true` is shown beside both figures of the class; `null` reads "unknown".
- **Allocation tolerances are not concentration rules [owner-decided, requirement 7].** The allocation band has a watch
  buffer (`allocationWatchBufferPp`): a weight within it of a bound is WATCH, a warning, and the buffer never widens the
  band. The concentration cap has no watch buffer: its status is OK or BREACH only. Both classifications compare
  exact values with the engine's existing comparison margin (1e-9 percentage point, a 2.2 rule kept unchanged)
  **[owner-decided, O-4]**; exposure figures use no margin at all. A figure, a status or a word of one rule is never used for the other.
- Tolerance (B7). "Within the rule's tolerance" applies to one figure and its own status, and is derived for display,
  not stored. Upper or lower: only when `policy[].status` is not BREACH. Concentration: only when
  `policy[].concentrationStatus` is OK. In both cases the exact amount MUST also be at most 1e-9 percentage point of the
  exact total (R-B2): a larger amount never reads as tolerated, whatever the status says. (A class at 46 %, band 30–50,
  watch buffer 4, cap 45 is WATCH for the band and a cap breach: its concentration figure is never "within tolerance".
  With the default buffer of 1 the same class is OK for the band, with the same conclusion for the cap; N-m7.)
- Each figure states that it is relative to the policy at the valuation date and is not a trade size or realisable cash.
- A `WITHHELD` or `NOT_CALCULATED` block: no exposure amount is computed, shown or exported anywhere, even from the other
  fields of the file (§4.2, requirement 5).
- Shortened amounts (M17): a figure shown shorter than its text says so and gives access to the exact text; a non-zero
  amount is never shown as zero (0.004 is not "0.00").
- **Non-zero deviations (N-m10).** A deviation, weight or drift in percentage points that is not zero is never written
  as zero. It is shown with two decimals, or with as many as needed to reach its first non-zero digit, up to its exact
  text, rounded half away from zero on the exact value (R3-4): 0.0000833 pp above the maximum is "0.00008 pp", never
  "0.00 pp"; 0.0000866 pp is "0.00009 pp". The same rule applies in the briefing and in
  exports. Two conforming implementations therefore show the same digits.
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

- **[owner-decided, O-1, 28 December 2026]** Seven more phrases, approved. "Source re-read" means only that the local
  re-read checks succeeded (§6.5); it shows neither the external authenticity nor the economic truth of the source.
  "Stated in the files" means that at least one column states the currency, not that every file does:

| Use | English | Français |
| --- | --- | --- |
| §5, `SOURCE_COLUMN` | stated in the files | indiquée dans les fichiers |
| `overlap: null` | overlap unknown | chevauchement inconnu |
| §6.5 `MATCH` | source re-read | source relue |
| reason `NOT_EXACT` | the limit could not be read exactly; exposure not checked | la limite n'a pas pu être lue exactement ; exposition non contrôlée |
| reason `INVALID` | the limit as written cannot be used; exposure not checked | la limite telle qu'écrite est inutilisable ; exposition non contrôlée |
| §6.2, a setting | as set for this run | telle que réglée pour cette revue |
| §9, 2.x file without the six inputs | incomplete input list | liste de fichiers incomplète |

- **[owner-approved wording, O-5, directives C and D, 28 December 2026]** An `APPROVE` recorded on a 2.x review
  (§3.4), always with the verdict of that review beside it:

| Use | English | Français |
| --- | --- | --- |
| §3.4, `APPROVED_UNDER_2X` | Approval recorded under contract 2.x — without effect under contract 3.0. | Approbation enregistrée sous le contrat 2.x — sans effet sous le contrat 3.0. |

- Existing catalogue texts are kept: "date not declared", "not measured", and the 2.2 data-check screens' "{n} of 6
  required files listed: not a complete review" / "{n} sur 6 fichiers requis listés : revue incomplète" (lot A-E1S). A
  3.0 reader uses the approved "incomplete input list" for a 2.x file without the six inputs, with the number listed
  beside it (§9); the 2.2 text stays where 2.2 screens show it. No new approval is needed (N-m8).

## 5. Currency (OD-6, C1, C2, M8)

- One currency per review: trimmed, upper case, a member of a **pinned ISO 4217 list held in the repository** (no
  network). The file records the list's publication date and amendment number in `reporting.currencyList`, fixed when the
  list is added. `XXX` (no
  currency) and `XTS` (testing) are excluded, as the review asks under OD-6. Real codes such as `XAF` stay allowed.
- `reporting.currencyBasis` (new): `SOURCE_COLUMN` when at least one input column states the currency, `DECLARED` when
  none does. The loader checks the columns (EVI-001D F7); validators check only that `reporting.currency` equals the
  block's `currency` and belongs to the list.
- Display: `DECLARED` reads "declared review currency" (approved, §4.4); `SOURCE_COLUMN` reads "stated in the files"
  (approved, O-1). Never "confirmed".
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
  field stays labelled non-authoritative; no rule or screen computes anything from it. A total of zero, or one that
  overflows a double, stops the run, and is `EXPOSURE_TOTAL` in a file.
- In a `CALCULATED` block, `portfolioTotal.amount` MUST equal the reference total exactly (`EXPOSURE_TOTAL`).
- The block's classes follow `policy[]` order (today the bridge follows the portfolio file; to change in step 4).

### 6.2 Pointers (M7, P2, P3)
An operand has exactly one pointer:
- `{"inputFile", "record", "column"}` for a CSV cell; `inputFile` names an `inputs[]` entry, whose `sha256` binds it.
  `record` counts as the loader counts: header = 1; blank and whitespace-only lines are not counted. It is not a
  physical line number.
- `{"setting"}` for the form or the configuration: `settings:max_asset_class_concentration_pct` for the form;
  `config:monitoring.max_asset_class_concentration_pct` for a configuration file. A setting has no `inputFile` and no
  date basis: it is "as set for this run". If `config:` is used, the file's SHA-256 is `manifest.configSha256`.

Each operand has only one possible place (R-M5); anything else is `POINTER`:

| Operand | Pointer |
| --- | --- |
| `marketValue` | `portfolio.csv`, `market_value` |
| `minimumPct`, `maximumPct` | `policy.csv`, `min_pct` and `max_pct`, the same record for both |
| `concentrationPct` | one of the two settings above, never a CSV cell |

Two classes never share a record of the same file. For n classes the records of each file are exactly 2 to n + 1: every
data record is used once. A pointer to the wrong record of the right column can only be found by the re-read (§6.5).
- `portfolioTotal` has no pointer; it is derived from every `marketValue`.

`dateBasis` of a class is the weakest basis among its CSV operands, in the order `DECLARED` (weaker) then `FILE`
(stronger). `NOT_DECLARED` cannot occur in a `CALCULATED` block (it makes the block `WITHHELD`); `GENERATED` is never an
operand source.

### 6.3 Text and number (M1 of the 2.3 review)
Text and number of a limit are the same source only when `float(text) == number`, with a correctly rounded parse in both
languages; otherwise the operand is `NOT_EXACT` (never refused: refusal would break R1). The run-W configuration
(`45.0` and `45.0000000005`) gives NOT_EXACT.

*Amendment A1 (§16.2): this equality of doubles holds for limits only; a `marketValue` text MUST be the exact canonical
writing of the number, and a limit text above 100 whose double is 100 is `CROSS_CHECK` (§16.1, reading 1).*

**The loader's number (N-m2).** Under 3.0 the loader converts every limit it reads from a CSV file (`min_pct`, `max_pct`)
with a correctly rounded parse of the written text (Python `float()` of the trimmed text), never with `pandas`' default
parser, which can be one unit off beyond 15 significant digits (`66.6666666666666667`). So a written limit that is a
valid decimal is always exported as `float(text)`, and `NOT_EXACT` on a CSV limit arises only when the text is not of the
form of §4.2. Without this rule two conforming engines could export different numbers for the same text, and one of
them would mark the limit `NOT_EXACT`.

### 6.4 What a hash proves (P4)
That the bytes hashed during the run are the bytes named in the manifest, as reported by the engine. No screen or report
calls the block or its operands "verified" on the strength of the hash.

### 6.5 Source re-read (OD-9, M9) **[owner-decided, L3-3]**
- The file-backed mode exists in the **Python validator only**. Given the review's data folder, it re-hashes each file
  and re-reads each cell at its pointer, converting cells with the loader's own rules (`written()` for amounts,
  `percent()` for limits) before comparing with canonical text. It also compares the asset name at each record.
- Its result is a separate field of the **validation report**, `sourceCheck`: `NOT_RUN`, `MATCH` or `MISMATCH`. It is
  never written in the run file. `MISMATCH` rejects (`SOURCE_MISMATCH`).
  - `NOT_RUN`: no folder was given, or the block has no operand to re-read. A folder that was given but is empty,
    incomplete or unreadable is `MISMATCH`, never `NOT_RUN` (R-M6).
  - `MATCH`: the six files are present, each hash equals `inputs[].sha256`, every pointed cell and asset name is equal,
    and `portfolio.csv` and `policy.csv` have no data record left without a pointer.
- `MATCH` covers the operands read from CSV cells. It does not cover the concentration limit, which reads "as set for
  this run" beside its figure, nor the liquidity, manager or compliance values of the run file. The report says so. In a
  `WITHHELD` or `NOT_CALCULATED` block there are no pointers: only the presence and the hashes of the files are checked;
  the result is `NOT_RUN` if they agree, else `MISMATCH`.
- Figures may be shown with `NOT_RUN`, with "arithmetic replayed, source unavailable" beside each figure.
  **[owner-decided, requirement 9]** Without a source re-read (`NOT_RUN`), no result, figure, verdict, screen, briefing
  or export is called "source-verified", "source verified", "decision-ready" or an equivalent, in English or French.
  `DATA_QUALITY_CLEARED` does not imply `MATCH`. Only `MATCH` may read "source re-read". This means only that the local
  re-read checks succeeded. It shows neither the external authenticity nor the economic truth of the source
  **[owner-decided, O-1]**. Even with `MATCH`, readiness
  for a decision remains a human judgement: no state of this contract is named "decision-ready".
- Work required before release (not in this contract's text): save the exact bytes of every input file, `meta.json` and
  the manifest with a review (today only the five CSV files are kept, in text mode, which would change line endings on
  Windows; from reading, not run).

## 7. Validators (OD-12, M3 of the 2.3 review, R2, R3, R4, minor 2, minor 5)

- The reference oracle and the JS test instrument (`tests/reference/`) are kept as references, not product validators.
- New product validators in Python and JS implement the check table of §8, compare field by field (key order
  irrelevant), share one adversarial fixture set, and import nothing from the engine's calculation, loading or export
  modules. The Python validator is shipped in the installed package (§3.4). The Python replay uses integers or
  `fractions.Fraction`, no float.
- In a 2.x file, a top-level key unknown to the reader gives warning **W08 `UNCHECKED_BLOCK`** naming it; the verdict
  never covers it. In a 3.0.0 file it is `UNKNOWN_BLOCK` (§2.5).
- R4 of the 2.3 review (a breach with no exposure) needs no warning in 3.0.0: with the exact weight of §2.8 (O-4), a
  BREACH above the maximum always has a positive upper amount, and any other pairing fails C12 or `EXPOSURE_AMOUNT`.
- **W10 `OPERAND_UNCHECKED`** (§4.2): a limit whose reason cannot be checked from the file.

## 8. Check table (M13; codes fixed here, not in step 4)

| Code | Level | Check |
| --- | --- | --- |
| `UNREADABLE` | reject | §2.5: non-standard JSON, non-finite number |
| `UNSUPPORTED_VERSION` | reject | §2.1 |
| `UNKNOWN_BLOCK` | reject | §2.5: unknown top-level key in 3.0.0 |
| `UNKNOWN_KEY` | reject | §2.7: unknown key below the top level, outside the exposure block; unknown finding rule |
| `STRUCTURE` | reject | a required key missing or a wrong type, outside the exposure block; a value outside the enumeration of `asOfBasis` or `currencyBasis` (R3-8); amendment A1 adds the values of §16.3 |
| `TEXT_RULE` | reject | a text breaks §2.2 (length, pattern, canonical form) |
| `INPUT_SET` | reject | §3.1 |
| `BASIS_NOT_ALLOWED` | reject | §3.2 basis restrictions; `asOf`/`freshness` null rules; `GENERATED` with another `asOf` than `manifest.generated` |
| `FRESHNESS_SELECTOR_INVALID` | reject | selector present in 3.0 (§3.3); 2.x: other than absent or `"all"` |
| `WEIGHT_MISMATCH` | reject | §2.8: `current`, `observed` or `limitPct` |
| `CONCENTRATION_STATUS` | reject | §2.8 |
| `CLEARANCE_MISMATCH` | reject | stored `inputsCleared` or codes differ from §3.4 |
| `EXPOSURE_MISSING` | reject | no block |
| `EXPOSURE_STATUS` | reject | status, `code` or `codes` differ from §4.1 |
| `EXPOSURE_SHAPE` | reject | a key present or absent against §4.2, a JSON number or `null` amount, a wrong const |
| `EXPOSURE_CLASSES` | reject | classes not equal to `policy[].asset`, same set and order; duplicate class |
| `EXPOSURE_AMOUNT` | reject | a figure's amount or limit amount differs from the replay |
| `EXPOSURE_TOTAL` | reject | `portfolioTotal` differs from the reference total; `totalMarketValue` not its nearest double; total of zero or overflow (§6.1) |
| `EXPOSURE_OVERLAP` | reject | `overlap` differs from §4.2 |
| `EXPOSURE_ABSENT` | reject | a figure UNAVAILABLE although its limit has a `text`, or the reverse; `reason` differs from the operand's |
| `REFUSAL_UNJUSTIFIED` | reject | §4.2: the lexeme does not give the stated `error` |
| `LIMIT_ORDER` | reject | §4.2: two limits given as text, minimum above maximum |
| `CROSS_CHECK` | reject | `Number(text)`, or `Number(lexeme)`, against `policy[].min`, `max`, `marketValue`, `validationPolicy.concentrationCapPct`; a lexeme not of the form of §4.2; for `marketValue`, the canonical text of the number (amendment A1, §16.2) |
| `CURRENCY` | reject | §5 |
| `POINTER` | reject | §6.2: any place other than the operand's own, a record outside 2 to n + 1, a record used twice, two records for one class's limits |
| `SOURCE_MISMATCH` | reject | §6.5, file-backed mode of the Python validator only |
| `DATE_BASIS` | reject | `dateBasis` differs from §6.2 |
| C01–C15 | reject | as 2.2 (§2.3) |
| W01–W06, W08, W10 | warning | as 2.2; §7 (W08 in 2.x files only) |
| `REVIEW_NOT_CLEARED` | register refusal | §3.4, L3-1 (decision register, not a validator verdict) |
| `APPROVED_NOT_CLEARED` | register eligibility, failure | §3.4: an `APPROVE` line on a review that is not 2.x where `APPROVE` is refused; not in force, not counted; the integrity result is separate |
| `APPROVED_UNDER_2X` | register eligibility, reported | §3.4, O-5: an `APPROVE` line on a 2.x review; kept, not in force, not counted; counted and named in every summary; `verify` does not fail for it alone |

**Order and parity (R-M8, N-B3, N-M1). This order is normative [owner-decided, directive C].** For a 3.0.0 file the
checks run in the stages below, 8a, 8b and 8c being three stages. **All** codes of the first failing stage are reported,
sorted by code and without duplicates, and later stages do not run. The same input gives the same state and the same
list of codes in Python and JavaScript; parity compares that whole list and the state. Stage 8 is split because its
checks depend on each other (N-M1): an operand text changed to `46000001` fails `CROSS_CHECK` in 8b, so the replay of 8c,
which would also differ, does not run, and the list is exactly `["CROSS_CHECK"]`. In 8b and 8c every expected value
comes from the replay and the fixed places of §6.2, never from another declared field (R3-1).

| Stage | Codes |
| --- | --- |
| 1 readable | `UNREADABLE` |
| 2 version | `UNSUPPORTED_VERSION` (also a missing version or a top level that is not an object) |
| 3 structure | `STRUCTURE`, `UNKNOWN_BLOCK`, `UNKNOWN_KEY`, `FRESHNESS_SELECTOR_INVALID`, `TEXT_RULE`, `EXPOSURE_MISSING`, `EXPOSURE_SHAPE` (against the declared status) |
| 4 inputs | `INPUT_SET`, `BASIS_NOT_ALLOWED`, C08; only if all three pass, `CLEARANCE_MISMATCH` |
| 5 2.2 rules | C01–C15 except C08 |
| 6 total | `EXPOSURE_TOTAL` for `reporting.totalMarketValue` (all three block states) |
| 7 money | `WEIGHT_MISMATCH`, `CONCENTRATION_STATUS`, `CURRENCY`, `EXPOSURE_STATUS` |
| 8a block, classes | `EXPOSURE_CLASSES`, alone |
| 8b block, operands | `POINTER`, `DATE_BASIS`, `CROSS_CHECK`, `REFUSAL_UNJUSTIFIED`, `LIMIT_ORDER` |
| 8c block, replay | `EXPOSURE_AMOUNT`, `EXPOSURE_ABSENT`, `EXPOSURE_OVERLAP`, `EXPOSURE_TOTAL` for `portfolioTotal`. In every replay, A is the exact value of `policy[].marketValue` (§6.1) |
| 9 source | `SOURCE_MISMATCH` (Python, folder given) |

A fault that one of C01–C15 covers (timestamp, hash, enumeration) is reported under that rule, never as `STRUCTURE` or
`TEXT_RULE` (N-B3). A top level that is not an object has the code `UNSUPPORTED_VERSION`, not `STRUCTURE`. Warnings are reported only when
no stage fails; clearance then gives `BLOCKED_DATA_QUALITY` or `DATA_QUALITY_CLEARED`. 2.x files keep the 2.2 order.

Shared mutation cases: one per row at least, warnings included, each giving the same list in both validators, except
`SOURCE_MISMATCH` and the three register codes, which have their own tests (groups 13, 18 and 20).

## 9. 2.x files read by a 3.0 reader (OD-10, M5, M6) **[L3-4 owner-decided]**

- 2.x files keep their 2.x rules, with the 2.2 patch (D2 as corrected by A-E1R, and the `completeness` reading of A-E1S,
  `21130b4`). **Any 2.x array selector is REJECTED
  (`FRESHNESS_SELECTOR_INVALID`) by both readers and the schema** (M18; done for 2.2 in `6de8866`).
- **[owner-decided, L3-4]** A 3.0 reader blocks any 2.x file that exempts a source file from the age check. Since A-E1R
  that file is already `REJECTED` by the selector rule (`FRESHNESS_SELECTOR_INVALID`), which blocks more strictly; no
  `EXEMPT` source file can remain in a valid 2.x file.
- What the patches do and do not close (M6, R-M9): D1 is closed for **new** 2.2 exports (C-1 stops the run). Older files
  still read PASS with a date set at receipt:
  - `5db99c6` (unreleased) wrote undated files with status `VALID`;
  - the local server of earlier 2.2.0 builds, `main` at `463477c` included, dated **every** uploaded file at the cutoff,
    age `0h`, with status `VERIFIED`. **Nothing in such a file shows that the date was not declared.**
- For **every** 2.x file a 3.0 reader therefore shows "date basis not recorded" (approved, §4.4), since 2.x files carry
  no `asOfBasis`; for each 2.x input whose status is `VALID` it also shows "date not declared". It never presents a 2.x
  review as fully age-checked. **[owner-decided, O-2, 27 and 28 December 2026]** Two rules, cumulative:
  - `APPROVE` is refused on every 2.x review (§3.4), whatever its verdict. To approve, run the review again under 3.0
    with declared dates.
  - In a 2.x file, a required input whose declared status is `VALID` has no established date. If no rule rejects the
    file, a 3.0 reader returns `BLOCKED_DATA_QUALITY` (exit code 3), names that input's file in the report's
    `failing_inputs`, and gives it `computed_status: UNDATED` in the report's `inputs` list, the status that §3.4
    reports with `INPUT_DATE_UNKNOWN` (R3-6). The verdict of every other 2.x file is unchanged.
  Every 2.x review stays readable; `DEFER`, `REJECT` and `ESCALATE` stay possible; the saved files are neither modified
  nor re-signed. An old `VERIFIED` status is **not sufficient proof of where a date came from** **[owner-decided,
  directive C]**. **Known limit, accepted by the owner:** files of earlier builds, `main` included, that dated undated
  files at the cutoff with status `VERIFIED` cannot be told apart from correctly dated files; their verdict does not
  change. No 2.x review can receive a **new** approval, which covers them. Approvals already recorded on 2.x reviews are
  kept without effect and reported as such (O-5, §3.4).
- **Incomplete manifests.** 2.x does not require the six inputs. For a 2.x file that does not list them all, a 3.0
  reader shows "incomplete input list" with the number listed, beside the verdict in the command line, the report and
  every screen, and never presents the review as complete. Like every 2.x review, it cannot be approved (O-2).
- Intended verdict differences for 2.x files (not regressions):
  1. D2: a selector other than absent or `"all"` (`CONTRACT-2.2-SECURITY-PATCH.md` §3 and §7);
  2. strict versions: `"2.3"`, `"2.3.0"`, `"2.99.0"`, a missing or `null` version: `UNSUPPORTED_VERSION` (today cleared);
  3. a 2.0, 2.1 or 2.2 file carrying `economicExposure`: rejected (`EXPOSURE_SHAPE`), since no 2.x engine writes it;
  4. non-finite numbers (`NaN`, ...), accepted today by the Python validator: `UNREADABLE` (M15);
  5. an integer too long for the parser: `UNREADABLE` (today a crash in Python);
  6. a required input of status `VALID`: `BLOCKED_DATA_QUALITY` (cleared today) (O-2);
  7. an integer literal beyond 2^53, read as its nearest double in both readers (N-m5): a 2.x file with a row floor
     written `9007199254740993` against a policy floor of `9007199254740992` is rejected by C07 in today's Python
     validator and is not after, since both readers then read `9007199254740992`; the browser already reads it so today
     (R3-7).
  For new 3.0 runs, not 2.x files: a label outside the rule of §2.2 is refused at load (N-m3), and a currency outside
  the list of §5 refuses the run.
  All other unknown keys in 2.x files stay accepted, with W08.
- Saved reviews are never rewritten and never re-signed. Older reviews show "exposure not calculated". Re-pricing an
  old review is a new review; any relation to the earlier one is recorded outside the run file, which has no link field
  (N5).

## 10. History fixtures (M4, H4)

- Genuine **2.1.0** fixtures from the three tags `v0.2.0`, `v0.2.1`, `v0.2.2` (all write 2.1.0, verified with `git
  grep`).
- Genuine **2.2.0** fixture from a named commit of this branch, labelled "from an unreleased commit".
- An **undated `5db99c6` file** (an input of status `VALID`, written by the local server at `5db99c6`), labelled "from an
  unreleased commit", and the same file with every date declared (N-B1, O-2).
- **2.0.0**: no genuine file exists (`PROJECT_CONTEXT.md` §2); one reconstructed fixture, labelled as such.
- Expected reports come from the 2.2 validators at `21130b4` (A-E1S), the current 2.2 baseline (N-m4). **Departure from
  the L-3 review**, which named `1245955`: that commit still accepted the array selector withdrawn by A-E1R, and read
  `completeness` differently in Python and the browser.
- Reports are compared after removing `contract_version`, `file` and `file_sha256`; everything else is identical,
  except the listed differences of §9. Reading a fixture never changes its bytes.

## 11. Acceptance: the 16 test groups, retargeted, and four more

Expected results are fixed in the shared cases, written from this document and not produced by the code under test.
Where a group gives an expected list of codes, it is the whole list of §8 for that input, the same in both validators.

Each runs in both validators with the same verdict and code, unless marked. None is weakened from the 2.3 review's §9,
except test 4, which now allows the listed differences of §9.

1. Undated input: `NOT_DECLARED`, `asOf: null` gives UNKNOWN, `UNDATED`, never PASS or EXEMPT; `inputsCleared: false`
   with `INPUT_DATE_UNKNOWN`; `BLOCKED_DATA_QUALITY`, exit 3; block `WITHHELD`. Engine output for the bundled sample with
   no declared dates carries it for the four undated files. Input set (B1): each of the six entries removed in turn, one
   duplicated, each failing check set in turn, `inputsCleared` flipped, a code added and removed: same verdict and code
   in both, no amount in any uncleared case. Basis (B2): `GENERATED` on each of the five CSV files and `FILE` on each
   non-portfolio file: `BASIS_NOT_ALLOWED`; any manifest containing `GENERATED` is refused at load, the server's own
   included; `GENERATED` with an `asOf` other than `manifest.generated` is rejected (R-M2). A run two
   hours after the cutoff is accepted, `meta.json` EXEMPT (M11). A stale and a future-dated upload are refused, nothing
   saved (M3).
2. Selector: present in a 3.0 file, `FRESHNESS_SELECTOR_INVALID`. 2.x files: the A-E1R cases of
   `contract/tests/test_freshness_selector.py` (every value but absent or `"all"` refused, arrays included; `["meta"]`
   with CSV files from 2020 and `["portfolio"]` REJECTED in the 2.2 and 3.0 readers and the schema).
3. Versions: the strings of §2.1, the number 2.3 and `null` give `UNSUPPORTED_VERSION` and never crash. Readability
   (M15): `NaN`, `Infinity`, `-Infinity`, `1e999` in each numeric field give `UNREADABLE` in both; `9007199254740993`
   gives the same verdict in both, and a 5,000-digit integer never crashes (R-m1). Closed top level (M16): one unknown
   key, and each of the four other measures as a top-level block, give `UNKNOWN_BLOCK`; one unknown key in each object
   of §2.7 gives `UNKNOWN_KEY`. A 2.x file with an unknown key gives W08.
4. Frozen fixtures of §10: reports identical after the stated removals, except listed differences; rendered review
   unchanged; "exposure not calculated". A 2.x file listing one input shows "incomplete input list" in the command line,
   the report and every screen (R-M9). O-2 (N-B1), in both 3.0 validators: the undated `5db99c6` file gives
   `BLOCKED_DATA_QUALITY`, exit 3, with the right input named in `failing_inputs` and `computed_status: UNDATED`; the same file
   with every date declared, the three 2.1.0 fixtures and a file from `main` keep their verdict; the bytes of every
   fixture are unchanged after reading.
5. 3.0 file without the block: `EXPOSURE_MISSING`. An old reader rejects 3.0.0 (major mismatch). A 2.x file carrying
   the block: rejected by 3.0 readers.
6. `NOT_CALCULATED`, at each bound and one past it (200/201-code-point label, 10,000/10,001 classes, 256/257-code-point
   market value): past the bound, accepted, no figure, review not refused. Each status declared in each of the other two
   situations is rejected; each extra key in a `WITHHELD` or `NOT_CALCULATED` block is rejected. An ordinary file marked
   `NOT_CALCULATED`: `EXPOSURE_STATUS`. An undated file with a 201-code-point class: `WITHHELD` in both (precedence).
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
   `inputsCleared` flipped, a clearance code added or removed, an input entry removed,
   `asOf: null` with `DECLARED`, a timestamp with `NOT_DECLARED`, `CALCULATED` with uncleared inputs, `NOT_CALCULATED`
   without cause, `WITHHELD` with `limitAmount` or `portfolioTotal`, wrong `dateBasis`, wrong pointer, unjustified
   INVALID, `totalMarketValue` changed. From L-3R:
   - `current`, `drift` and `observed` moved by +0.01 for one class and −0.01 for another (`WEIGHT_MISMATCH`; this case
     passes every 2.2 rule today); the market value of a class other than cash tripled, `totalMarketValue` recomputed:
     rejected, with the list fixed in the shared cases (N-B3); `observed` changed, a `concentration[]` row missing,
     `limitPct` different from the cap (`WEIGHT_MISMATCH`), `concentrationStatus` flipped (`CONCENTRATION_STATUS`), in
     each block state;
   - `marketValue` absent, `null` or negative; a market-value operand with a `reason`; a figure with `reason: "MISSING"`;
   - each `error` with a lexeme that justifies it (accepted) and with one that does not; "fifty"; an unknown `error`;
     `LIMIT_ORDER` on one limit only; two exact limits in the wrong order (`LIMIT_ORDER`);
   - `NOT_EXACT` and `lexemeOmitted` accepted with W10 naming the class and operand;
   - files with two faults, in one stage and in two: the same whole list in both validators (R-M8);
   - one expected list per case, the same in both validators (N-B3): an input `asOf` of "13/11/2026 14:00" gives
     `["C08"]`; `portfolio.csv` listed twice gives `["INPUT_SET"]`; `manifest.fullHash` "abc" gives `["C13"]`; the 0.01
     case above gives `["WEIGHT_MISMATCH"]`; an operand text changed to `46000001` gives `["CROSS_CHECK"]` (stage 8b,
     N-M1); a class removed from the block and an amount changed gives `["EXPOSURE_CLASSES"]` (stage 8a);
   - shared text vectors (§2.2, N-m3, N-m7): a 150-emoji label accepted; a label ending with a newline, a label ending
     with U+FEFF and a numeric text `"١٠٠"` each give `["TEXT_RULE"]`; an exponent `1e-00001` read as 0.1 (N-m1);
     `9007199254740993` read as `9007199254740992` in both (N-m5).

   The cases above, by code, where the code is not named beside them:

   | Code | Case |
   | --- | --- |
   | `STRUCTURE` | `marketValue` absent, `null` or negative; `liquidityOpening` removed |
   | `TEXT_RULE` | `completeness` "100abc"; a label with a trailing newline; a block text not canonical or over its bound |
   | `CLEARANCE_MISMATCH` | `inputsCleared` flipped; a clearance code added or removed |
   | `EXPOSURE_SHAPE` | JSON number or `null` amount, amount on an UNAVAILABLE figure, unknown key, unknown `reason` or `error`, `additive: true` |
   | `EXPOSURE_CLASSES` | class missing, added, duplicated or out of order |
   | `EXPOSURE_AMOUNT` | amount or limit amount changed in its last digit |
   | `EXPOSURE_TOTAL` | `totalMarketValue` one unit in the last place off; `portfolioTotal` changed; a book of zero |
   | `EXPOSURE_OVERLAP` | `overlap` flipped; `false` where it is `null` |
   | `EXPOSURE_ABSENT` | a figure UNAVAILABLE although its limit has a text; a reason other than its operand's |
   | `REFUSAL_UNJUSTIFIED` | a valid lexeme marked INVALID |
   | `CURRENCY` | the four currency cases |
   | `DATE_BASIS` | wrong `dateBasis` |
   | `SOURCE_MISMATCH` | group 13 |
10. Key order: the same block with keys reordered is accepted. Complete files built around the examples of §4.3 validate
    in the schema and both validators. Each limit operand (minimum, maximum, cap), with each reason, makes only its own
    figure UNAVAILABLE and replays identically.
11. Cross-checks of `CROSS_CHECK`, each mismatch rejected.
12. Text/number: the run-W configuration gives `NOT_EXACT` for the concentration operand (not a refusal). A CSV limit
    written `66.6666666666666667` is exported as `float(text)` and keeps its `text` (N-m2).
13. Provenance: the concentration pointer names the form or the exact YAML key; the record of a CSV with a blank or
    whitespace-only line is the documented one; every CSV pointer names an `inputs[]` file. File-backed mode (Python
    only): a changed cell, a changed file, a missing file, an empty folder, a pointer to another record or an omitted
    record gives `MISMATCH`; without the folder, `NOT_RUN`; a `WITHHELD` file never gives `MATCH`. A concentration
    pointer to a CSV cell, a limit pointer to `portfolio.csv` and a record used twice give `POINTER`. Save and re-read
    round trip on Windows (R-M6).
14. Tolerance: 0.0001 above a maximum with status WATCH reads "within the rule's tolerance"; the 46 % / band 30–50 /
    watch buffer 4 / cap 45 class is WATCH for the band and shows the breach wording for its concentration figure; an amount above 1e-9 point of the total never reads
    as tolerated, whatever the status.
15. Screen tests (Chromium): no figure rendered from `Number()`; UNAVAILABLE never shows 0; no sum shown; only approved
    words (EN, FR); a verdict never shown as covering an unchecked block; `WITHHELD` shows no amount; `NOT_RUN` wording
    beside each figure; `APPROVE` unavailable on an uncleared review (L3-1) and on every 2.x review (O-2); a deviation of
    0.0000833 pp shown "0.00008 pp", never "0.00 pp" (N-m10); every verdict shows `freshnessMaxH`; both
    currency bases; absent `completeness` reads "not measured"; `sourceVerifiedClaim: true` never reads as verified; W10
    shown; 0.004, 0.0001 and a 20-digit amount never shown as zero or silently shortened, EN and FR (M17); a 2.x file
    shows "date basis not recorded" and, for an undated `5db99c6` file (probe P3), "date not declared" (M6, A2).
16. Both validators and the 3.0 schema change in one commit with the shared mutation cases; `frontend/index.html`
    rebuilt and the bundled run checked.
17. (B3, N-B3) Every 2.2 rejection case of the existing tests, relabelled 3.0.0 and completed with the 3.0 fields, is
    still rejected by the same rule, or by `INPUT_SET` when the fault is in the list of inputs, or by `WEIGHT_MISMATCH`
    when only an exported weight is wrong (O-4, R3-1); a file with several faults
    reports those of its first failing stage. Every case of `tests/test_rules_js_parity.py` that 2.2 rejects has an
    expected list under 3.0.0, the same in both validators. A 3.0.0 file without `liquidityOpening` is rejected.
18. (L3-1, requirement 4) Reviews that are not cleared: `BLOCKED_DATA_QUALITY`; `REJECTED` with `inputsCleared: true` (a
    C07 fault); `INPUT_SET`; `UNREADABLE`; an unsupported version; a 2.x file rejected by a 3.0 reader; a 2.x file that
    is `DATA_QUALITY_CLEARED` (O-2). On each, `APPROVE` through each path (page, HTTP route, command line, direct
    register call, signed append, signed envelope) is refused with `REVIEW_NOT_CLEARED` and nothing written. A register
    holding such a line, added by hand with a valid chain, on a 3.0.0 review: integrity passes, `APPROVED_NOT_CLEARED`,
    not in force, `verify` fails, and `DEFER`, `REJECT` and `ESCALATE` can still be recorded, except on a file that
    cannot be parsed (N-B2). The signed register Eve, Ann, Pam, Eve (Eve escalates, Ann approves, Pam defers, Eve
    rejects) on a review that is not cleared: integrity passes, no approval is in force, and a new `DEFER` is recorded.
    One byte added to a signed review gives `CONTENT` and refuses every decision. A truncated run file refuses every
    decision and says that a new run is needed. `APPROVE` is refused in all three. A cleared 3.0 review accepts all
    four. Effect (R3-B1), on a cleared 3.0 review with every line valid and every approval eligible: quorum 1, Pam
    escalates, Ann approves, Pam defers: no approval in force; the same, then Bob rejects: item rejected; quorum 2, Pam
    escalates, Ann approves, Pam defers, Bob approves: one approval counted (1 of 2), item not approved; unsigned,
    `APPROVE` then `REJECT` on the same item: the `REJECT` in force; a signed register whose quorum is reached with no
    later line: approval in force. The test runs on the installed package, outside the repository (R-m5).
19. (Owner requirements 1, 5, 6, 9)
    (a) a file whose inputs all have `sha256Verified: true` but whose report has `sourceCheck: NOT_RUN` is never shown
    or reported as "source checked", "source verified" or "decision-ready";
    (b) each explicit unknown of §2.6 replaced by its false-like value (`overlap: false` for `null`, `PASS` for
    `UNKNOWN`, `VALID` for `UNDATED`, `0` for an UNAVAILABLE amount, `MATCH` for `NOT_RUN`) is
    rejected or, for report-only fields, never displayed as known;
    (c) a `WITHHELD` file: no exposure amount appears on any screen, in the briefing, in any export or CSV, although the
    2.2 fields remain (§4.2);
    (d) the words "source-verified", "source verified" and "decision-ready", and their French, appear nowhere with
    `NOT_RUN`.
20. (Owner decisions O-4 and O-5, as amended by directive C)
    (a) O-4, **independent threshold tests**, in the engine and both validators, with expected statuses and amounts
    written by hand in exact decimals in the shared cases, never computed by the code under test. For each threshold of
    a class (minimum, maximum, concentration cap, each watch line: minimum + buffer and maximum − buffer) the weight is
    set exactly 1e-9 point and 2e-9 point below the threshold, exactly on it, and 1e-9 point and 2e-9 point above it,
    so that the 1e-9 point margin itself is tested on both sides; each case states the expected `status`,
    `concentrationStatus`, exposure amount and list of codes. The six cases of L-3R2 §4 (Public Equity, total
    120,000,000, band 35–45, watch buffer 1, cap 45: 54,000,000.10 BREACH, accepted, exposure 0.1; 41,999,999.90 BREACH,
    accepted; 52,799,999.90 and 43,200,000.10 OK, accepted; 54,000,000.66 with maximum 45.0000006 and cap 60 WATCH,
    accepted; 54,000,000.0012 WATCH, accepted, its exact amount shown) and the book 34,800,000,001.16 of 116,000,000,000
    with maximum 30 (accepted when engine and validators are both exact) are among them. Group 8 gives zero
    disagreement on its 10,000 reports.
    **Mutation tests aimed at hidden breaches:** for every case above that is a BREACH, the statuses edited to WATCH, to
    OK and, for a cap breach only, to "within" (each alone, then together with `current` and `observed` edited to agree
    with the rounded weight; R3-9)
    are rejected with the expected list (C10, C12, or `WEIGHT_MISMATCH` and `CONCENTRATION_STATUS` as §8 orders them);
    no such mutation is accepted by either validator.
    (b) O-5 and the three results: a 2.x register with an earlier `APPROVE`: integrity `PASS`; eligibility
    `APPROVED_UNDER_2X` for that line; effect: no approval in force, none counted; `verify` passes, the line shows
    "Approval recorded under contract 2.x — without effect under contract 3.0." / « Approbation enregistrée sous le
    contrat 2.x — sans effet sous le contrat 3.0. » with the review's verdict; a new `APPROVE` is refused; a `DEFER` is
    recorded. The same register with one byte of that line changed: integrity `FAIL`, `verify` fails on integrity, and
    the ineligible line is not reported as the cause.
    (c) **No global result hides an ineligible approval:** for a register with at least one `APPROVED_UNDER_2X` or
    `APPROVED_NOT_CLEARED` line, the test fails if the output of `verify`, its final summary line, or any screen showing
    the register's state (Chromium, EN and FR) shows "All passed", "verified", "OK" or an equivalent without, in the same
    view, the number of ineligible approvals and the line and item of each. The `verify` part runs in lot 2, the screen
    part in lot 4 (R3-9).

## 12. Status and order of work (M14)

| Item | Decision | Work |
| --- | --- | --- |
| OD-2, D2 fix in 2.2 | accepted 22 Dec 2026; corrected by L3-5 on 27 Dec | A-E1 (`1245955`), then A-E1R (`6de8866`, first named A-E3, and its evidence commit): IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED |
| C-1, undated input stops a 2.2 run | accepted 22 Dec 2026 | A-E1: IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED |
| 2.2 `completeness` parity and incomplete-manifest notice | asked 27 Dec 2026 ("Oui, les deux") | A-E1S (`21130b4`): IMPLEMENTED and TESTED, not REPRODUCED, not ACCEPTED; the 2.2 baseline of this document |
| Major version 3.0.0 (G-1) | accepted 22 Dec 2026 | this specification: PROPOSED |
| L3-1 to L3-4 | accepted 27 Dec 2026 | written into this document; not implemented |
| Nine requirements of the owner's directive | given 27 Dec 2026 | written into this document (§13); not implemented |
| O-1 to O-5 | decided 27 and 28 Dec 2026 (§15) | written into revision 5; not implemented |
| Findings of L-3R3 | R3-B1 and R3-1 to R3-10 corrected in the last documentation commit of revision 5 (§14.4) | not implemented; a check of that commit by L-3R3, limited to the difference |
| Findings of L-3R | correction asked by the owner on 27 Dec 2026 | written into revision 4 (§14.2); not implemented |
| Findings of L-3R2 | corrections N-B1 to N-B3 written into revision 5 (§14.3) | not implemented; revision 5 checked by L-3R3 (`L3R3-SPEC-CHECK.md`, outside this repository) at `5e9cbd8`: BLOCKED on R3-B1 |

**Implementation sequence (from L-3R2 §8).** Scope: the reprise plan (§4.4, §5) and the decision memo (§5, packages A, B,
C) only. Synthetic data only. No new feature. Every gate is an explicit answer of the owner; no gate implies the next.

| Step | Content | Depends on | Exit test |
| --- | --- | --- | --- |
| 0. Text | This revision: N-B1 to N-B3, O-1 to O-5 as amended by directives C and D, the L-3R2 points N-M1, N-m1 to N-m10, and the L-3R3 corrections R3-B1, R3-1 to R3-10. Documents only | the owner's confirmation and directives C and D of 28 Dec 2026 | L-3R3 checks the exact final commit, on the corrections and their interactions: APPROVABLE |
| **Gate G1** | The owner accepts the specification at that commit, and decides on the 2.2 lots (A-E1, A-E1R, A-E1S) | step 0 | written acceptance naming the commit |
| 1. Validators | Python and browser rules, v3 schema, shared mutation cases, `frontend/index.html` rebuilt, in **one commit**; the Python validator enters the package; C10 and C12 keep the 2.2 comparison until lot 3 | G1 | groups 2, 3, 5, 9, 10, 11, 16, 17, except the cases of groups 9 and 17 whose list depends on O-4, tested in lot 3 (R3-2); the reader part of 4; 2.2 tests unchanged |
| 2. Approval gate | One function for every unsigned writer and the replay; integrity, eligibility and effect reported separately (§3.4) | 1 | group 18, unsigned paths, and group 20 (b) and the `verify` part of (c), on the installed package |
| 3. Loader, engine, exporter | Date basis, currency list, label rule, exact limit parse, exact total, pointers, block; exact status (O-4) in the engine **and** C10, C12 of both validators in the same commit; exact bytes of inputs saved; file re-read | 1, **and 2** | groups 1, 6, 7, 8 (10,000 reports, 20,000 books), 12, 13, 20 (a), and the O-4 cases of groups 9 and 17; the rest of 4 |
| 4. Interface and briefing | Approved words, `WITHHELD`, W10, older reviews; existing screens only | 2, 3 | groups 14, 15, 19 and the screen part of 20 (c) in Chromium, EN and FR |
| **Gate G2** | The owner accepts lots 1 to 4 on the final head of PR 7 | an independent read-only check of the code; the five CI jobs green on that head | acceptance record |
| 5. Integration, first part | PR 6, **then** PR 8, then the UI base. Each merge has its own authorisation | the security conditions of the memo §4: remaining attacks A7 and C4, CodeQL alert 10 and the proposed dismissals decided one by one | full suite and CI on `main` after each merge |
| 6. Compatibility review, then PR 7 | Bring the integrated base into PR 7 without rewriting history; add the approval gate to `append_signed`, `submit` and the signed replay | 4, 5 | group 18, signed paths, with the Eve, Ann, Pam, Eve register; backup and restore of the exact bytes; Windows round trip; full suite |
| **Gate G3** | The owner authorises the merge of PR 7 | 6 | the integrated baseline exists: end of package A |
| 7. Package B | Smallest decision dossier on the existing findings, queue and register; two synthetic cases (overlapping limits, dated liquidity gap), one complete, one blocked by missing evidence; no new page | G3, and a separate owner decision on its scope | scenarios W01 to W12 of the dossier document |
| 8. Package C | Release candidate: clean install, demonstration and failure cases, accessibility, backup and recovery, limits written for the user, context and gap registers updated | 7 | full suite, exact oracle, Python and JavaScript parity, CI and installed product on macOS, Windows and Linux; reproduction by another reader |
| **Gate G4** | The owner alone authorises the tag and the Professional Evaluation Release | 8 | acceptance record; security functions included only if the qualified cryptographic review is done, otherwise left out by a written owner decision |

Two dependencies: **lot 2 before lot 3**, because once the exporter writes undated reviews marked `WITHHELD`, today's
register would accept `APPROVE` on them; and **lots 2 and 3 are delivered together**, because after lot 2 alone every
review is still 2.x, so nothing could be approved. No 3.0 code before gate G1.

**L-3R2 §5, read again under directive C.** Every point whose absence would let two correct implementations differ in
verdict, codes or displayed amount is now settled in the text: N-m1 (§4.2), N-m2 (§6.3), N-m3 (§2.2), N-m5 (§9),
N-m7 (§2.2, §4.4, §4.2), N-m10 (§4.4), N-M1 (§8). One remains a note, with its reason:
- N-M2: the 2.2 small-breach defect is wider than revision 4 described (watch lines, minimum, an edited file). Under 3.0
  it is closed by O-4 (§2.8, group 20 (a)); 2.x files keep the 2.2 comparison by decision, so their verdicts are
  unchanged and no 3.0 implementation can differ on them. Its correction in 2.2 is a separate lot (§2.3).

## 13. The owner's nine requirements of 27 December 2026 (lot A-E2R) **[owner-decided]**

| # | Requirement (summary of the owner's words) | Sections | Rule in this document | Acceptance |
| --- | --- | --- | --- | --- |
| 1 | Exhaustive manifest of required files, no duplicates; a hash present is distinct from a source file actually checked | §3.1, §3.4, §6.4, §6.5 | exactly the six files, `INPUT_SET`; three facts kept apart (hash present, matched at run time, `sourceCheck: MATCH`) | group 1 (input set); group 19 (a) |
| 2 | `GENERATED` exemption strictly reserved to admissible metadata | §3.2 | only the workspace's own `meta.json`; `BASIS_NOT_ALLOWED` elsewhere; refused in every manifest; passed in process only | group 1 (basis) |
| 3 | Every 2.2 financial invariant kept, the exact liquidity checks included | §2.3, §2.8 | C01–C15, W01–W06 named; C07, C14, C15 exact; nothing loosened; the one named exception is O-4 (C10, C12 on the exact weight, thresholds and the 1e-9 margin unchanged; engine and validators in one lot; a 2.2 correction is a separate lot); weights and concentration status also compared with the money (§2.8) | groups 9, 17, 20 (a) |
| 4 | No approval of an uncleared review, alternative interfaces included; human remediation allowed | §3.4, §9 | `APPROVE` only on `DATA_QUALITY_CLEARED`, and never on a 2.x review, by one function called by every writer; integrity, eligibility and effect are three separate results, so `DEFER`, `REJECT`, `ESCALATE` and a new run stay possible after an ineligible line, and no global result hides an ineligible approval | groups 15, 18, 20 (b), (c) |
| 5 | `WITHHELD` and `NOT_CALCULATED` strictly defined and checkable; no exposure amount deducible from the fields kept in a `WITHHELD` block | §4.1, §4.2, §4.4 | precedence, recomputed state, exact key list; block holds no amount, operand or total. The rest of the file still allows a rebuild, stated; `WITHHELD` is a governance state, not a confidentiality mechanism (O-3, decided) | groups 6, 9, 15; group 19 (c) |
| 6 | Closed, explicit schema; UNKNOWN never treated as FALSE | §2.6, §2.7, §4.2 | closed at every level, key table in §2.7; explicit unknowns listed; a false-like reading does not conform | groups 3, 9; group 19 (b) |
| 7 | Allocation tolerances distinct from concentration rules | §4.4 | watch buffer for the band only; cap OK/BREACH only; tolerance phrase per figure, its own status and at most 1e-9 point of the exact total | group 14 |
| 8 | OD-8: exact sum authoritative, one correctly rounded conversion to the historical format, no epsilon | §6.1 | exact sum; `totalMarketValue` its nearest double by equality | group 8 (20,000 books, one ulp rejected) |
| 9 | Without a source re-read, never "source-verified" or "decision-ready" | §6.5, §4.4 | words forbidden with `NOT_RUN`, EN and FR; no state named "decision-ready" | group 15; group 19 (d) |

## 14. Exhaustive resolution matrix of the review findings

### 14.1 Review L-3 (corrected after L-3R and L-3R2)

The owner's directive counts 26 findings of the first edition of the review: 7 blockers (B1–B7), 14 major (M1–M14) and
5 minor (first edition, numbered m1–m5 here). The second edition kept those numbers and added M15–M18, N1–N6 and A1–A2;
they follow, so that no finding is left out. Status values: **Resolved in text** (a normative rule and a test exist in
this document; nothing is implemented); **Resolved, owner-decided**; **Open owner point**; **Outside this document**
(resolved or to be resolved by another lot).

| Finding | Revised section | Normative rule | Acceptance test | Status |
| --- | --- | --- | --- | --- |
| B1 clearance with missing, unhashed or invalid inputs | §3.1, §3.4, §8, §9 | exactly the six inputs, else `INPUT_SET`; `inputsCleared` iff dates PASS or valid EXEMPT, schema VALID, hash matched, completeness 100; six codes, sorted, empty iff cleared; `CLEARANCE_MISMATCH` | group 1: each entry removed, one duplicated, each failing check, `inputsCleared` flipped, a code added and removed; no amount when uncleared | Resolved in text for 3.0; 2.x files show "incomplete input list" and cannot be approved (O-2, decided) |
| B2 `GENERATED` as an exemption | §3.2 | `GENERATED` only on the workspace's `meta.json`; `FILE` only on `portfolio.csv`; `BASIS_NOT_ALLOWED`; loader refuses `GENERATED` in any manifest; in-process argument only | group 1: `GENERATED` on each CSV, `FILE` on each non-portfolio file, CLI manifest with `GENERATED` | Resolved in text (requirement 2) |
| B3 2.2 rules not carried into 3.0 | §2.1, §2.3, §8 | every 2.2 rule kept except those named; rules chosen by exact version; a fault covered by C01–C15 is reported under that rule; C08 in stage 4 (N-B3) | group 17: every 2.2 rejection relabelled 3.0.0 rejected by the same rule, or `INPUT_SET`; one expected list per case of `tests/test_rules_js_parity.py`; no `liquidityOpening` rejected | Resolved in text (requirement 3); corrected by N-B3 |
| B4 approval of an uncleared review | §3.4, §9 | `BLOCKED_DATA_QUALITY`, exit 3, `UNDATED`; `APPROVE` only on `DATA_QUALITY_CLEARED` and never on a 2.x review: `REVIEW_NOT_CLEARED` for every writer; three results (integrity, eligibility, effect); `APPROVED_NOT_CLEARED` on 3.0.0, `APPROVED_UNDER_2X` on 2.x, counted and named in every summary; remediation allowed (N-B2, directive C) | groups 15, 18, 20 (b), (c) | Resolved, owner-decided (L3-1, requirement 4, O-2, O-5); corrected by N-B2 and directive C |
| B5 states not closed | §4.1, §4.2 | precedence WITHHELD > NOT_CALCULATED > CALCULATED; recomputed (`EXPOSURE_STATUS`); exact keys per state | group 6: each status in each other situation, each extra key, the double-condition file | Resolved in text (requirement 5, block); whole file: O-3 decided, governance state |
| B6 no field table; `overlap`, `reason`, `totalUnknown` | §4.2, §4.3 | key tables by state; `overlap` null iff upper or concentration UNAVAILABLE; one `reason`, that of the limit operand; no absent market value or total | group 10: examples validate; each limit operand with each reason; group 9: `overlap` false for null | Resolved in text. Departure: `MISSING` and `totalUnknown` stay internal to the core and do not exist in the contract (R-B3) |
| B7 tolerance wording and two statuses | §4.4 | phrase per figure and its own status (`status` for upper/lower, `concentrationStatus` for concentration); at most 1e-9 point of the exact total; derived, not stored | group 14: 0.0001 case; 46/50/45 case shows the breach | Resolved in text (requirement 7) |
| M1 float sum not reproducible | §6.1 | exact sum of shortest round-trip texts of `policy[].marketValue`; `totalMarketValue` its nearest double, by equality, all states; `portfolioTotal` equal to it | group 8: 20,000 seeded books accepted; one ulp changed rejected | Resolved, owner-decided (L3-2, requirement 8) |
| M2 `NOT_CALCULATED` list incomplete | §4.1 | closed list `LABEL_TOO_LONG`, `TOO_MANY_CLASSES`, `VALUE_TOO_LONG`; other core failures stop the run | group 6: each bound and one past it | Resolved in text |
| M3 stale file: refused or marked | §3.4 | engine still refuses stale and future-dated files; those codes reached only by outside files | group 1: stale and future upload refused, nothing saved | Resolved in text (keeps today's stricter rule) |
| M4 history fixtures not makeable | §10 | 2.1.0 from tags; 2.2.0 from a named unreleased commit; 2.0.0 reconstructed; compare without `contract_version`, `file`, `file_sha256` | group 4 | Resolved in text. Departure: expected reports from the 2.2 validators at `21130b4`, not `1245955` (R3-10) |
| M5 other 2.x verdict changes | §2.1, §9 | listed differences: D2, strict versions, block in 2.x, non-finite numbers, integers too long, a required input of status `VALID` (O-2); missing or null version `UNSUPPORTED_VERSION` | groups 3, 4, 5: one case per difference, before and after | Resolved in text; item 6 added by N-B1 |
| M6 "closed under 2.2" overstated | §9 | exact scope stated, 2.2.0 server builds before `5db99c6` and `main` included; "date basis not recorded" for every 2.x file, "date not declared" for status VALID; a required input of status `VALID` blocks; no `APPROVE` on any 2.x review; files marked `VERIFIED` by earlier builds cannot be recognised (known limit) | groups 4, 15: the undated `5db99c6` fixture in EN and FR | Resolved, owner-decided (L3-4, O-2); corrected by N-B1 |
| M7 provenance of settings | §6.2 | one possible place per operand (table); settings have no date basis; DECLARED weaker than FILE | group 13: cap from form and YAML; a cap pointing to a CSV rejected (`POINTER`) | Resolved in text |
| M8 currency basis | §5 | `reporting.currencyBasis`; display by basis; pinned ISO list, `XXX`, `XTS` excluded; list change listed | groups 9, 15: both bases shown; mismatch, lower case, unknown code rejected | Resolved in text; its display phrase approved (O-1) |
| M9 file-backed mode undefined | §6.5 | Python only; `sourceCheck` in the report, never in the run file; MISMATCH rejects; loader's record counting and cell conversion; every record used once; the cap is not covered; storage of exact bytes listed as work | group 13: changed cell, changed file, missing file, wrong pointer, omitted record, blank line; Windows round trip | Resolved, owner-decided (L3-3, requirement 9) |
| M10 unproven INVALID | §4.2 | `error` and `lexeme`, or `lexemeOmitted: TOO_LONG`; closed `error` list; `REFUSAL_UNJUSTIFIED`; unchecked reasons give W10 | group 9: valid lexeme marked INVALID rejected; omitted gives W10 | Resolved in text |
| M11 `GENERATED` and day dates | §3.2 | `GENERATED`: `asOf` = `manifest.generated`, `freshness` null; a day is its end, capped at the cutoff | group 1: run two hours after the cutoff accepted, `meta.json` EXEMPT | Resolved in text |
| M12 text rules differ in Python and JS | §2.1, §2.2 | code points; whole-string ASCII patterns; canonical decimal pattern; version by exact equality; label rule with an explicit white-space set (N-m3) | group 9: shared vectors (150-emoji label, trailing newline, U+FEFF, non-ASCII digit), group 3 (trailing newline in the version) | Resolved in text; vectors placed in group 9 by N-m7 |
| M13 untestable criteria | §8, §11 | codes fixed in §8; figure bound 1,024; test 12 NOT_EXACT only; one normative order of stages, C08 in stage 4, stage 8 split into 8a, 8b, 8c; expected lists fixed in the shared cases; minimum counts in group 8 | groups 9 and 17: one expected list per case | Resolved in text; corrected by N-B3 and N-M1 |
| M14 "accepted" for decision and work | §12, §11 | decision and work told apart; test 4 exception stated | text check | Resolved in text |
| m1 schema file (= N1) | §2.4, §2.6 | `run_output.v3.schema.json` for 3.0.0, closed; 2.x schema unchanged for 2.x | group 16 | Resolved in text (requirement 6) |
| m2 unchecked blocks | §2.5, §7 | 3.0.0: unknown top-level key `UNKNOWN_BLOCK`; 2.x: warning W08 | group 3 | Resolved in text |
| m3 French words | §4.4 | seven phrases approved on 27 Dec; seven more approved as O-1 and the O-5 phrase on 28 Dec | group 15 | Resolved, owner-approved wording (O-1, O-5) |
| m4 LIQ-002b numbering (= N2) | §1 | 2.3.0 stays reserved; 3.1.0 would fit after 3.0 | none needed | Resolved in text: noted, no decision needed now |
| m5 fields compared per absence reason | §4.2, §8 | no MISSING; NOT_EXACT: pointer, W10; INVALID: pointer, `error`, `lexeme` re-read | group 9 | Resolved in text |
| M15 non-finite numbers (2nd ed.) | §2.5, §8, §9 | `NaN`, `Infinity`, overflow: `UNREADABLE` in both, every version; every number read as a double | group 3 | Resolved in text |
| M16 unknown top-level block (2nd ed.) | §2.5, §7, §8 | `UNKNOWN_BLOCK` in 3.0.0, the four other measures included; W08 in 2.x | group 3 | Resolved in text |
| M17 shortened amounts (2nd ed.) | §4.4 | a shortened amount says so and gives the exact text; non-zero never shown as zero | group 15: 0.004, 0.0001, 20 digits, EN and FR | Resolved in text |
| M18 2.x array selector (2nd ed.) | §3.3, §9 | every 2.x array `FRESHNESS_SELECTOR_INVALID` in both readers and the schema | group 2 | Resolved in text; 2.2 readers fixed by A-E1R (`6de8866`, evidence in `A-E1R-D2-EVIDENCE.md`) |
| N3 age limit printed (2nd ed.) | §3.4 | every verdict prints `freshnessMaxH` | group 15 | Resolved in text |
| N4 "none is weakened" (2nd ed.) | §11 | exception for test 4 stated | text check | Resolved in text |
| N5 "linked review" (2nd ed.) | §9 | link recorded outside the run file | text check | Resolved in text |
| N6 no model computes a figure (2nd ed.) | header | stated | text check | Resolved in text |
| A1 A-E1 array regression (2nd ed.) | — (2.2 code) | selector absent or `"all"` only | `contract/tests/test_freshness_selector.py`; `A-E1R-D2-EVIDENCE.md` | Outside this document: fixed by A-E1R, not accepted |
| A2 A-E1 disclosure (2nd ed.) | `CONTRACT-2.2-SECURITY-PATCH.md` §5; group 15 | disclosure corrected | browser test on a P3 file (group 15) | Disclosure corrected; the test rename and the browser test are code, not done in this docs-only lot |

### 14.2 Review L-3R of `44433eb`

| Finding | Revised section | Normative rule | Acceptance test | Status |
| --- | --- | --- | --- | --- |
| R-B1 a rejected review could be approved; no shared writer | §3.4, §8 | only `DATA_QUALITY_CLEARED` allows `APPROVE`, never on a 2.x review; one function for every writer; integrity, eligibility and effect separate (N-B2, directive C) | groups 18, 20 (b), (c) | Resolved in text; replay corrected by N-B2 and directive C |
| R-B2 weights and concentration status not compared with the money | §2.8, §4.4 | `WEIGHT_MISMATCH`, `CONCENTRATION_STATUS`, bound on the tolerance phrase | groups 9, 14 | Resolved in text |
| R-B3 a present amount could be declared absent | §2.7, §4.2 | `marketValue` required; no `MISSING`, no `totalUnknown` | group 9 | Resolved in text |
| R-M1 `error` list open, example wrong | §4.2, §4.3 | closed list, order, `LIMIT_ORDER`; example replaced | group 9 | Resolved in text |
| R-M2 channel of `GENERATED` | §3.2, §3.4 | no manifest; in-process argument; date rules not applied to `EXEMPT` | group 1 | Resolved in text; origin of `meta.json` not provable, stated |
| R-M3 formulas not stated | §4.2 | table of formulas; `overlap` defined | groups 7, 8, 9 | Resolved in text |
| R-M4 reasons and figures not matched | §4.2, §8 | UNAVAILABLE iff the limit has no text; same reason | groups 9, 10 | Resolved in text |
| R-M5 pointers loose | §6.2 | one place per operand; no record shared | group 13 | Resolved in text |
| R-M6 meaning of `MATCH` | §6.5 | conditions of `MATCH`; incomplete folder is `MISMATCH`; the cap is not covered | group 13 | Resolved in text |
| R-M7 keys outside the block | §2.7 | key table, `UNKNOWN_KEY` | group 3 | Resolved in text |
| R-M8 order of codes | §8 | one normative order: stages 1 to 9 with 8a, 8b, 8c; whole sorted list of the first failing stage; C08 in stage 4; a fault covered by C01–C15 under that rule | groups 9, 17 | Resolved in text; corrected by N-B3 and N-M1 |
| R-M9 facts on older 2.x files | §9 | facts corrected, `main` included; "incomplete input list"; a required input of status `VALID` blocks; no `APPROVE` on a 2.x review; earlier approvals kept without effect | groups 4, 15, 20 (b) | Resolved, owner-decided (O-2, O-5); corrected by N-B1 |
| R-M10 limit of 2.2 not printed by the command line and two screens | — (2.2 code) | "n of 6 required files listed" with the verdict and on both data-check screens | `contract/tests/test_completeness_and_listing.py`, `tests/test_listed_inputs_ui.py` | Settled in code: lot A-E1S (`21130b4`), not accepted (N-m4) |
| R-m1 large integers | §2.5, §9 | read as doubles; too long is `UNREADABLE` | group 3 | Resolved in text |
| R-m2 `completeness` text | §2.6, §3.4 | whole-string pattern; absent is "not measured" | group 15 | Resolved in text |
| R-m3 the word `VERIFIED` | §3.4 | fixed meaning, never displayed as "verified" | group 15 | Resolved in text |
| R-m4 "notes" as a remediation | §3.4, §13 | removed: the register has no note action | text check | Resolved in text |
| R-m5 validator not in the package | §3.4, §7 | shipped in the package | group 18 | Resolved in text |
| R-m6 stale texts in `export.py` and the patch note | — (2.2 lot) | texts corrected | text check | Settled in code: lot A-E1S (`21130b4`), not accepted (N-m4) |

### 14.3 Check L-3R2 of revision 4 (`edcd0a4`)

| Finding | Revised section | Normative rule | Acceptance test | Status |
| --- | --- | --- | --- | --- |
| N-B1 owner decisions O-1 to O-3 missing; §9 contradicted O-2 | §4.2, §4.4, §5, §6.5, §9, §10, §12 to §15 | O-2: a required 2.x input of status `VALID` gives `BLOCKED_DATA_QUALITY`, exit 3, `INPUT_DATE_UNKNOWN`; O-3: `WITHHELD` is a governance state; O-1: seven phrases approved, "source re-read" limited to the local checks | group 4: the undated `5db99c6` file blocked, the same file dated, the 2.1.0 fixtures and a `main` file unchanged, bytes unchanged; text search finds none of O-1 to O-3 open | Resolved in text (revision 5) |
| N-B2 integrity and eligibility mixed in the replay | §3.4, §8 | three results: integrity (the register's own rules on every line as written; only its `FAIL` blocks), eligibility (the approval gate on every `APPROVE`), effect (in force and counted only if both hold, then by the register's own rules; R3-B1); `CONTENT` and an unparsable file need a new run; no global result hides an ineligible approval (directive C) | group 18: Eve, Ann, Pam, Eve register; one byte added to a signed review; truncated file; `APPROVE` refused in all three; the effect registers of R3-B1; group 20 (b), (c) | Resolved in text (revision 5, amended by directive C and R3-B1) |
| N-B3 order of checks contradicted §2.3 and groups 9, 17 | §2.3, §8, §11 | one normative order (directive C); a fault covered by C01–C15 under that rule; stage 4 `INPUT_SET`, `BASIS_NOT_ALLOWED`, C08, then `CLEARANCE_MISMATCH`; stage 5 C01–C15 except C08; stage 8 split into 8a, 8b, 8c | groups 9 and 17: `["C08"]`, `["INPUT_SET"]`, `["C13"]`, `["WEIGHT_MISMATCH"]`, `["CROSS_CHECK"]`, `["EXPOSURE_CLASSES"]`, the same in both validators | Resolved in text (revision 5, amended by directive C) |
| O-4 exact weight (owner choice) | §2.3, §2.8, §4.4, §7, §8, §12 | named exception to requirement 3: C10 and C12 on the exact weight; thresholds, buffer, cap and the 1e-9 margin unchanged; engine and validators in the same lot; 2.x keeps 2.2; a 2.2 correction is a separate lot not defined here; the one-way breach warning of revision 4 removed | group 20 (a): independent tests below, at and above each threshold and the margin, expected values written by hand; mutations hiding breaches; group 8 | Resolved, owner-decided (28 Dec 2026, directive C) |
| O-5 earlier approvals (owner choice) | §3.4, §4.4, §8, §9 | kept, never rewritten or re-signed; `APPROVED_UNDER_2X`, not in force, not counted; reads "Approval recorded under contract 2.x — without effect under contract 3.0." / « Approbation enregistrée sous le contrat 2.x — sans effet sous le contrat 3.0. » with the verdict; `verify` does not fail for it alone but counts and names it | group 20 (b), (c) | Resolved, owner-decided (28 Dec 2026, directives C and D) |
| N-M1 stage 8 codes depend on each other | §8 | stage 8 split into 8a `EXPOSURE_CLASSES`, 8b operand checks, 8c replay; A is `policy[].marketValue` in every replay; necessary, not optional, for one list of codes (directive C) | group 9: `46000001` gives `["CROSS_CHECK"]`; class removed gives `["EXPOSURE_CLASSES"]` | Resolved in text |
| N-M2 small-breach defect wider than described | §2.8, §12 | closed under 3.0 by O-4; 2.x keeps the 2.2 comparison by decision | group 20 (a) | Left as a note: no 3.0 verdict can differ; its 2.2 correction is a separate lot (§2.3) |
| N-m1 exponent leading zeros | §4.2 | leading zeros of an exponent ignored for value and bound; `1e-00001` is 0.1 | group 9 | Resolved in text (directive C, point 7) |
| N-m2 `pandas` parse of long limits | §6.3 | the loader converts CSV limits with a correctly rounded parse of the written text | group 12 (`66.6666666666666667` exported as `float(text)`, operand with a `text`) | Resolved in text (directive C, point 7) |
| N-m3 label rule | §2.2, §9 | at least 1 code point; no Cc or Cf; no leading or trailing white space from an explicit set; else `TEXT_RULE`; refused at load for new runs | group 9 | Resolved in text (directive C, point 7) |
| N-m4 2.2 baseline | header, §9, §10, §14.2 | the 2.2 baseline is `21130b4` (A-E1S); R-M10 and R-m6 settled in code | group 4 (expected reports from `21130b4`) | Resolved in text (revision 5) |
| N-m5 one 2.x large-integer case | §9 | listed difference 7: a row floor `9007199254740993` against a policy floor `9007199254740992`: C07 no longer fires in Python (R3-7) | groups 3, 9 | Resolved in text (directive C, point 7) |
| N-m6 three summaries omitted 2.x | §13, §14.1, group 15 | `APPROVE` only on `DATA_QUALITY_CLEARED` and never on a 2.x review | group 15 | Resolved in text (revision 5) |
| N-m7 46 % example, two vectors, C11 | §2.2, §4.2, §4.4 | 46 % example states buffer 4; shared vectors placed in group 9; C11 removed from the list of rules reading exposure fields | groups 9, 14 | Resolved in text (directive C, point 7) |
| N-m8 two texts for an incomplete input list | §4.4 | the approved 3.0 phrase is kept; the 2.2 screen text is listed with the existing catalogue texts | group 15 | Resolved in text (revision 5) |
| N-m9 `completeness` pattern stricter than 2.2 | §2.3 | stated; 2.x files keep the 2.2 reading | groups 4, 9 | Resolved in text (revision 5) |
| N-m10 a non-zero deviation worded as zero | §4.4 | a non-zero deviation is shown to its first non-zero digit, never as zero | group 15: 0.0000833 pp shown "0.00008 pp" | Resolved in text (directive C, point 7) |

### 14.4 Check L-3R3 of revision 5 (`5e9cbd8`)

| Finding | Revised section | Normative rule | Acceptance test | Status |
| --- | --- | --- | --- | --- |
| R3-B1 effect ignored later decisions and the round | §3.4, §14.3 | both results necessary, not sufficient; then the register's own rules: latest unsigned line; a later `DEFER` or `ESCALATE` cancels earlier approvals; `REJECT` closes the round; approved when approvals since the latest proposal reach the quorum | group 18: four registers and the positive case | Resolved in text |
| R3-1 four definitions could give two code lists | §2.3, §2.8, §8, group 17 | undefined weight not judged by C10, C12; expected values in 8b and 8c from the replay and the fixed places; `WEIGHT_MISMATCH` when only an exported weight is wrong | groups 9, 17 | Resolved in text |
| R3-2 lot 1 and O-4-dependent cases | §12 | those cases tested in lot 3 | §12 exit tests | Resolved in text |
| R3-3 "other labels" | §2.2 | the label rule covers only the three asset-class fields named | group 9 | Resolved in text (narrow option) |
| R3-4 rounding of displayed deviations | §4.4 | half away from zero on the exact value | group 15 | Resolved in text |
| R3-5 eligibility code for an unreadable or unsupported version | §3.4, §8 | `APPROVED_NOT_CLEARED` on any review that is not 2.x | group 18 | Resolved in text |
| R3-6 where `INPUT_DATE_UNKNOWN` goes for a 2.x file | §9, group 4 | the report's `failing_inputs` and `computed_status: UNDATED` in its `inputs` list | group 4 | Resolved in text |
| R3-7 the C07 large-integer case | §9, §14.3 | a row floor `9007199254740993` against a policy floor `9007199254740992` | group 9 | Resolved in text |
| R3-8 unknown value of `asOfBasis` or `currencyBasis` | §8 | `STRUCTURE`, stage 3 | group 9 | Resolved in text |
| R3-9 "within" on a minimum breach; screens of group 20 (c) | group 20, §12 | "within" for cap breaches only; screen part in lot 4 | group 20 | Resolved in text |
| R3-10 stale words | §8, §12, §14.1 | three register codes; L-3R3 named; M4 row names `21130b4` | text check | Resolved in text |

## 15. Owner points

No owner point is open in this revision. The decisions, as confirmed by the owner on 28 December 2026 ("Oui, je
confirme") and amended the same day by directives C and D (`ADDENDUM-L3-DECISIONS.md`, last three sections), which take
precedence. Confirming them is not acceptance of this specification (gate G1).

| Id | Decision | Date | Where |
| --- | --- | --- | --- |
| O-1 | The seven phrases of §4.4, EN and FR, approved. "Source relue" / "source re-read" means only that the local re-read checks succeeded; it shows neither external authenticity nor the economic truth of the source | 28 Dec 2026 | §4.4, §5, §6.5 |
| O-2 | Cumulative: no new `APPROVE` on any 2.x review ("Oui, refuser", 27 Dec; directive C); in addition a required 2.x input of status `VALID` without an established date blocks the financial validation (`BLOCKED_DATA_QUALITY`, `INPUT_DATE_UNKNOWN`). An old `VERIFIED` status is not sufficient proof of where a date came from. Historical reading and remediation stay possible; original files are neither modified nor re-signed. **Known limit, accepted:** earlier builds, `main` included, wrote `VERIFIED` on undated files; these cannot be told apart and their verdict does not change | 27 and 28 Dec 2026 | §3.4, §9, §10 |
| O-3 | The historical fields needed for diagnosis and remediation are kept. `WITHHELD` is a financial governance state, not a confidentiality mechanism. No component computes for operational use, presents, exports or uses as a validated result an exposure amount tied to that state. No claim that an exposure is mathematically impossible to rebuild from the other accessible data | 28 Dec 2026 | §4.2, §4.4 |
| O-4 | Named exception to requirement 3 for C10 and C12: engine and validators judge the exact weight. Thresholds, watch buffer, cap and the authorised 1e-9 point margin unchanged. Engine and validators change in the same lot, with independent tests below, at and above each threshold and mutation tests aimed at hidden breaches. 2.2 files keep the 2.2 comparison; a 2.2 correction is a separate lot with its own non-regression check | 28 Dec 2026 (directive C) | §2.3, §2.8, §4.4, §11 (group 20 (a)), §12 |
| O-5 | An earlier approval is kept, without rewriting or re-signing, without effect under 3.0. Three separate results: cryptographic integrity of the register, financial eligibility of the decision, operational effect and count towards the quorum. Ineligibility is never corruption and never blocks an authorised remediation; real integrity faults still block; no global result hides an ineligible approval. Phrase approved: « Approbation enregistrée sous le contrat 2.x — sans effet sous le contrat 3.0. » / "Approval recorded under contract 2.x — without effect under contract 3.0.", with the review's verdict beside it | 28 Dec 2026 (directives C and D) | §3.4, §4.4, §8, §9, §11 (group 20 (b), (c)) |

CLE-D4 (Capital Liquidity Engine output) stays open and untouched; the engine is gated.

## 16. Amendment A1, 29 December 2026 (owner directive F)

Source: the owner's directive F of 29 December 2026, verbatim in `ADDENDUM-L3-DECISIONS.md` (outside this repository),
after the counter-review of lot 1 (`3d5ee07`). It completes the text accepted at gate G1 (commit `32b8c01e`, SHA-256
`444c30e751bc349c38f1a63b08f4bd0674b7b14460392209daac465ca4b1c9df`) and changes nothing else in it. **[owner-decided,
directive F]**

### 16.1 Seven readings, decided (directive F, point 2)
The text fixed no code for these situations; lot 1 chose the refusing reading, the same in both validators, and the owner
accepted the seven (report of lot 1, `docs/CONTRACT-3.0-LOT1-EVIDENCE.md`, §4).

| # | Situation | Code | Completes |
| --- | --- | --- | --- |
| 1 | A limit text above 100 whose double is 100 (`100.000000000000001`), given as `text` instead of `INVALID` | `CROSS_CHECK` | §4.2, §6.3 |
| 2 | `manifest.configSha256` absent with a `config:` pointer; present without one | `STRUCTURE`; `UNKNOWN_KEY` | §2.7, §6.2 |
| 3 | An omitted lexeme (`lexemeOmitted`) with another cause than `TOO_LONG` | `REFUSAL_UNJUSTIFIED` | §4.2 |
| 4 | An empty `inputs[]` | `INPUT_SET` | §3.1, §8 |
| 5 | JSON nested beyond 500 levels, or bytes that are not UTF-8 | `UNREADABLE` | §2.5 |
| 6 | An undated input whose hash also fails | computed status `UNDATED`; both clearance codes (`INPUT_DATE_UNKNOWN`, `INPUT_HASH_MISMATCH`) | §3.4 |
| 7 | `reporting.currencyList.published` not of the form `YYYY-MM-DD` | `TEXT_RULE` | §5 |

### 16.2 The market-value text (directive F, point 3; 3.0.0 only)
In a 3.0.0 file, `economicExposure.assets[].marketValue.text` MUST be the exact canonical writing (§2.2 pattern, no
exponent, no leading or trailing zero) of the number `policy[].marketValue` of the same class, that number being the
double the file holds (§2.5) and written as its shortest round-trip decimal (§6.1). Otherwise `CROSS_CHECK` (stage 8b).
A text that differs only by a decimal the double cannot hold (`30000000.000000001` for `30000000`) is refused, because
every amount is calculated from the number. A file that writes `30000000.000000001` or `3e7` in `policy[].marketValue`
holds the double 30,000,000, whose canonical text is `30000000`. Limits keep §6.3. 2.x files are not affected.

### 16.3 Values the schema refuses (directive F, point 4; 3.0.0 only)
In a 3.0.0 file, these values give `STRUCTURE` (stage 3), as `contract/run_output.v3.schema.json` refuses them. No rule
C01–C15 covers them (C08 reads the cutoff, `inputs[].asOf`, `manifest.generated` and `runs[].started`; C09 the
severities and statuses of exceptions, runs and allocations; C13 the manifest and input hashes), so §8's precedence of
C01–C15 does not apply.

| Field | Allowed |
| --- | --- |
| `exceptions[].category` | `Allocation`, `Concentration`, `Liquidity`, `Compliance`, `Manager Oversight` |
| `exceptions[].materiality` | `HIGH`, `MEDIUM`, `LOW`, or `null` |
| `exceptions[].detected` | the whole text matches `[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}(:[0-9]{2})?[ \t\n\r\f\v]*(UTC|Z)` (form only; nothing after `UTC` or `Z`, not even a newline) |
| `reviewQueue[].state` | `PROPOSED` only: a run file never holds a decided review item |
| `artifacts.briefingSha256` | 64 lower-case hexadecimal characters, nothing else |
| `inputs[].schema` | `VALID` or `INVALID`; `INVALID` stays a clearance matter (§3.4, `INPUT_SCHEMA_INVALID`), never `STRUCTURE` |

A value of the wrong JSON type was already `STRUCTURE`. 2.x files keep the 2.2 reading, which accepts these values.

### 16.4 Known 2.x limits (directive F, point 6)
2.x files are read with the 2.2 rules of `21130b4`, unchanged on both sides (§9). Their Python and browser sides differ
on a time with seconds above 59 (`C08` in Python, accepted by the browser), a severity named `toString` or `__proto__`
(`C09` in Python, accepted by the browser), and a boolean in place of a number in an exactly replayed stress path (2.2.0
files: read as 0 or 1 by Python, `C14` in the browser). These differences stay a documented limit; they are not
corrected under 3.0. The lot 1 report (`CONTRACT-3.0-LOT1-EVIDENCE.md`, section 5.1) lists them, with two more not named
in the directive.

**[owner-decided, 29 December 2026]** One of those two is a gap in the stress scenarios of 2.0.0 and 2.1.0 files: when
`inflows`, `outflows` or `netFlow` is missing from `liquidityStress[].path[]`, Python gives `C14` and the browser accepts
the file. 2.2.0 and 3.0.0 files are not affected. It is corrected in a small separate lot, before G4.

## 17. Amendment A2, 29 December 2026 (owner directive G)

Source: the owner's directive G of 29 December 2026, verbatim in `ADDENDUM-L3-DECISIONS.md` (outside this repository).
It records two readings the owner decided, and the acceptance of lot 1 and of amendment A1. It changes no rule of the
validators: both already behave as written here, and the shared cases named below pin it. Sections 1 to 16 are left as
they are.

### 17.1 Acceptance recorded

**[owner-decided, directive G]** Lot 1 is ACCEPTED at commit `a8adf6de5f708e456c161adcb67c42fd5686c052`. Amendment A1
(section 16) is accepted as it stood in this file at that commit, SHA-256
`29fc3dff00baf1bc79eb81fecc96ec7281726211f34fe82a5b03471aa8fad1d4`. The last paragraph of section 16.4 (the stress
scenario gap of 2.0.0 and 2.1.0 files, marked owner-decided on 29 December 2026) was added later, in `ba1a460`. It is
the owner's decision of that day, but it is not part of the text that directive G accepts as A1.

### 17.2 Byte order mark

**[owner-decided, directive G]** A single byte order mark (U+FEFF, the bytes EF BB BF) at the start of a file is
accepted, in every version: the file is read as if the mark were absent. Two marks are refused as `UNREADABLE`.
Section 2.5's "non-standard JSON" does not include one leading mark. This settles question (b) of the lot 1 report.
Pinned by the shared cases "A2 readings: one leading BOM is accepted" and "A2 readings: two leading BOMs are refused"
(3.0.0), and `a2-2.2-one-leading-bom-accepted`, `a2-2.2-two-leading-boms-refused` and `a2-2.2-o2-undated-with-one-bom`
(2.x files), in both validators.

### 17.3 W04 on an undated input

**[owner-decided, directive G]** In a 3.0.0 file, W04 ("declared status differs from computed") is still emitted when
an input whose computed status is `UNDATED` declares any other status, `VALID` and `VERIFIED` included. An input that
declares `UNDATED` gets no W04. W04 is a warning: it never changes the verdict, which stays `BLOCKED_DATA_QUALITY` with
`INPUT_DATE_UNKNOWN`. This is the reading of section 2.3 that applies, and it settles question (c) of the lot 1 report.
Pinned by the shared cases "A2 readings: undated input declared …" (`VALID`, `VERIFIED`, `INVALID`, `STALE`, `PARTIAL`,
`UNDATED`), in both validators.

**[coordinating session's reading, reported to the owner; not owner-decided]** In a 2.x file, the 2.2 rules apply
unchanged (section 9). An input declared `VALID` that O-2 makes undated gets no W04, on both sides, as today. The file is
already `BLOCKED_DATA_QUALITY`, with that input named in `failing_inputs` and shown as "date not declared". Pinned by
`a2-2.2-o2-undated-valid-inputs-no-w04` and `a2-2.1-o2-undated-valid-inputs-no-w04`.

## 18. Amendment A3, 30 December 2026 (owner decision)

Written with lot 3, in its commit, as the owner asked. It changes no validator rule and no code of §8.

### 18.1 Acceptance recorded

**[owner-decided, 30 December 2026]** The owner accepts this specification with amendment A2, at SHA-256
`557042fc408a14998dfeefbb834fb648d94906574af947dde6b8dc5ae0061bae` (this file at commit `e507d14`). The owner accepts
lot 2 at commit `f7b9615045edf31e29d0c180de3fd63df30af21a`, on condition that every CI job of that commit is green.
That condition is met: in the push run of that commit (52719821999) the macOS installed-package job got no runner and
was cancelled once, with no step run; it was re-run with the owner's authorisation, and attempt 2 is green (5 of 5 jobs,
16:53:09Z); the pull-request run (52719829081) is 5 of 5. **Lot 2 is ACCEPTED at commit
`f7b9615045edf31e29d0c180de3fd63df30af21a`.** (Recorded in the lot 3 corrective commit, as the coordinating session
asked: lot 3 had already been pushed when the job turned green.)

### 18.2 W04 on a 2.x file

**[owner-decided, 30 December 2026]** The 2.x reading of §17.3, first written as the coordinating session's, is now the
owner's decision (« La lecture W04 pour les fichiers 2.x (§17.3) devient ma décision. »): in a 2.x file the 2.2
rules apply unchanged, and an input declared `VALID` that O-2 makes undated gets
no W04, on both sides. The file is already `BLOCKED_DATA_QUALITY`, so the verdict is right. It is recorded with the
other 2.x differences in section 5.1 of `docs/CONTRACT-3.0-LOT1-EVIDENCE.md`.

### 18.3 Two register codes

**[owner-decided, 30 December 2026]** Two codes of the decision register, proposed with lot 2, join `REVIEW_NOT_CLEARED`,
`APPROVED_NOT_CLEARED` and `APPROVED_UNDER_2X`. Like them they are not validator verdicts, so the table of §8 and its
count of codes do not change.

| Code | Kind | Meaning |
| --- | --- | --- |
| `RUN_FILE_UNREADABLE` | register refusal | §3.4, N-B2: the saved run file cannot be parsed (`UNREADABLE`). Every decision is refused, `DEFER`, `REJECT` and `ESCALATE` included, and nothing is written; a new run is needed. The local server answers HTTP 409. |
| `VERDICT_NOT_COMPUTED` | register refusal, `APPROVE` only | §3.4: the installed validator failed (a fault of the installation, not of the file). `APPROVE` is refused as `REVIEW_NOT_CLEARED (VERDICT_NOT_COMPUTED)`; `DEFER`, `REJECT` and `ESCALATE` stay open; the file is never called unreadable. The failure is written to the error log. |

### 18.4 Lot 3 corrective commit

**[owner-decided, 31 December 2026]** Asked « Autorisez-vous un commit correctif du lot 3 où le moteur refuse un
plancher à 0 ? », the owner answered « Oui, corrige-le ». The counter-review of lot 3 found three inputs on which the
engine of `f7ec3b5` wrote a file that its own validator refuses, or failed with a trace. The corrective commit changes
the engine and the Python source re-read only; no validator rule of §8 changes:

- a liquidity floor of 0 is refused before anything is written (loader: command line and local server; setup page),
  since C07 asks for a floor above 0; a negative or absent floor keeps its refusal;
- the source re-read of §6.5 reads one leading byte order mark as absent, as §17.2 and the loader do, so the verdict is
  the same with and without the data folder; two marks are refused by the loader, as before;
- a book whose total, or whose cash path (base or stressed, funding gap included), leaves the range of a double is
  refused by the loader with its existing message for an infinite number, instead of failing with a trace.

### 18.5 Lot 3 accepted

**[owner-decided, 1 January 2027]** Asked « Acceptez-vous le lot 3 au commit 5f590da1d83a8f0b2004b0411e55348d2ded18ec ? »,
the owner answered « Oui, j'accepte ». **Lot 3 is ACCEPTED at commit `5f590da1d83a8f0b2004b0411e55348d2ded18ec`.** The
acceptance also confirms this specification with sections 18.1 to 18.4 (SHA-256
`dd9196a25b3ab9713623106135f0a1efd375c522fb9f737434f9afa470ab8838`, this file at that commit); that no weight is judged
when a class is duplicated or the total is zero or overflows, the file still being refused for that fault; and the
messages reused by the corrective commit. Known at acceptance: the pull-request run 52965283994 concluded failure, its
macOS installed-package job cancelled with no step run and not re-run (the same job is green in the push run
52965277089); and one missing test, for the stressed paths of `check_double_range`. That test and one on the input
hashes of the source re-read are added in the next commit, tests and documentation only (owner, 1 January 2027,
« Oui, reprends »); no code and no rule of §8 change.
