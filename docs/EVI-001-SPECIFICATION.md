# EVI-001 — Economic exposure: specification

21 December 2026. Base: `a3798fe`. Status of each part: section 9. Nothing here is accepted; acceptance belongs to the owner.

## 1. What it answers
A breach is reported today as a percentage. This specification states the same fact as money: how much of the portfolio
lies above a maximum, below a minimum, or above the concentration limit, at the current total.

For total T, asset value A and limits in percent:

| Figure | Formula |
| --- | --- |
| Upper exposure | `max(0, A - T x maximum / 100)` |
| Lower exposure | `max(0, T x minimum / 100 - A)` |
| Concentration exposure | `max(0, A - T x concentration limit / 100)` |

## 2. What the figures are not
- Not a loss, a realized value, or cash that can be raised.
- Not the size of a trade. T is held fixed: selling an excess for cash inside the portfolio leaves T unchanged, but money
  leaving or entering the portfolio changes T and every limit. Costs, taxes and lock-ups are not considered.
- Not a probability, a priority or a score.

## 3. Exact operands
| Operand | Written in | What the engine keeps today | Exact text recoverable from the engine's number |
| --- | --- | --- | --- |
| Value A | `portfolio.csv`, `market_value` | `exact_money`: the written decimal, or refusal (LIQ-002a) | Yes |
| Total T | not written; sum of A | float sum | **No.** Recomputed as the exact sum |
| Minimum, maximum | `policy.csv`, `min_pct`, `max_pct` | `pd.to_numeric` | Up to 15 significant digits only |
| Concentration limit | YAML `max_asset_class_concentration_pct`, or `/api/run` settings | YAML or JSON float | Up to 15 significant digits only |
| Weight | not written; computed | float, rounded to 6 decimals at export | **Never an operand** |

Measured on 21 December 2026 (seed 20261221):
- 20,000 random percentages per length: all kept at 15 digits or fewer; 16,709 kept at 16; 1,310 at 17; none at 18.
- 20,000 random books in cents: the float total differed from the exact total in 7,419 of them, by at most 0.001.
- 20,000 float calculations with six-decimal limits: 3,992 differed from the exact amount, by at most 0.00000288.

The amounts are small, but they are enough to make an independent replay disagree. Hence the rule: **take the operand from
the written text, never from a number that has been through a float, unless the round trip is proven for that value.**

## 4. Canonical decimal text
`(0|[1-9][0-9]*)(\.[0-9]*[1-9])?`, ASCII digits, at most 256 characters. One value has one text: no sign, exponent, leading
zero, trailing zero or separator. This is narrower than the EVI-001A oracle, which also reads `1.0` and `-0.005`; every
canonical text is valid for the oracle.

`written(text)` converts the plain spellings the loader accepts for an amount (`+5`, `05`, `5.`, `.50`, `-0`) without
changing the value. It refuses the rest.

Transport is a JSON **string**. The precision laboratory (EVI-001B) showed 8 of 10 vectors changed by a binary number and
none by a string.

## 5. Validation
- 0 <= A; 0 <= minimum <= maximum <= 100; 0 <= concentration limit <= 100; T > 0.
- One currency and one complete portfolio per report; asset names unique; 1 to 10,000 classes.
- A total given by a caller is not accepted.
- A violation raises `ExposureError` with a stable code. There is no partial report on invalid input.

## 6. Missing is not zero
An operand is a text or a reason for absence:
- `MISSING`: nothing was written;
- `NOT_EXACT`: a number was written, but its exact text is no longer available.

A figure that needs an absent operand is `UNAVAILABLE`, carries no amount and names its own absent sources.
- An absent limit affects only its own figure.
- An absent value makes the total unknown, so **every** figure of the book is unavailable
  (`totalUnknown`). The missing values are named once, by the total.

## 7. Aggregation
No sum of exposures is offered, and the report says `"additive": false`.
- Upper and concentration exposure of one class count the same money twice (vector `overlap`: 100 and 150 of 600).
- One class's excess and another's shortfall may be closed by one movement.

`overlap` is true when a class has both; null when unknown.

## 8. Relation with the existing classification
Unchanged. `rules.allocations` decides BREACH, WATCH and OK with its tolerance of 1e-9 percentage point (GAP-16). So a
positive exact amount can stand beside a class that is not reported as a breach: 0.0001 above a 26,400,000 maximum is
stated, and the status stays WATCH. A presentation must show this as "within the rule's tolerance", never as a new breach.

## 9. Status
| Part | Status |
| --- | --- |
| Reference oracle and precision laboratory | REPRODUCED here (macOS, Python 3.12.8, Node 24.18.0) |
| Exposure core `src/cio_agent/exposure.py` | IMPLEMENTED, TESTED |
| JavaScript recalculation of the serialized report | IMPLEMENTED, TESTED (test instrument) |
| Reading the operands from the user's files | IMPLEMENTED, TESTED (EVI-001D; `EVI-001D-IMPLEMENTATION.md`) |
| Contract, product validators, export, screens | Proposal in section 11; not implemented |
| Any acceptance | None |

**End-to-end exactness is not claimed.** It is shown from canonical text to serialized report, not from the user's file to
the screen.

## 10. EVI-001D: reading the operands (implemented 21 Dec 2026; owner decisions applied)
1. The loader keeps the text of `min_pct`, `max_pct` and the concentration limit beside today's floats. It changes
   neither what is accepted nor what the rules use.
2. Source pointers: file, row (header is row 1) and column; or the YAML key.
3. **No file accepted today may be refused because of exposures.** Known cases accepted today that the core refuses:
   - `1e1` as a percentage: converted exactly to `10` (owner's decision of 21 Dec 2026);
   - a maximum such as `100.00000000000000001`, or a minimum above its maximum beyond the 16th digit: the float hides it.
     The exposures become unavailable with the error code; the review continues as today.
4. A saved review reopened without its text gives `NOT_EXACT`, or a round trip proven value by value.

## 11. EVI-001F: contract 2.3 (proposal, needs the owner's approval)
One optional block, `economicExposure`: the report of `ExposureReport.as_dict()`, all amounts as strings.

| File | Reader 2.2 | Reader 2.3 |
| --- | --- | --- |
| 2.0, 2.1, 2.2, without the block | as today | accepted; "exposure not calculated" |
| 2.3 with the block | accepted by its version pattern and open schema, **block ignored, not checked** | recalculated from its operands; any difference rejects the file |
| 2.3 without the block | accepted | rejected: incomplete |
| 2.2 with the block | accepted, block ignored | proposed: rejected, since a 2.2 engine never writes it |

- An old reader that tolerates a new field has not validated it. No screen may present the block as verified there.
- The validator must also compare the operands with `policy[]`: `Number(text)` must equal the exported `min`, `max` and
  `marketValue`. It must not start from `current` or `totalMarketValue`.
- Python and JavaScript validators change together, with the shared mutation cases.
