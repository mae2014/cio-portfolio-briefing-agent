# LIQ-001-SPEC — Opening liquidity position and exact floor comparison

Systelia Systems · G01–P01 CIO Capital Decision Infrastructure · CIO-003 / LIQ-001A
Baseline: `fix/ledger-anchor` = `95927ef4604485b35c7ba3b61c60174cb9ae54b7` (1.0.0rc3). Scope: GAP-01 (FIN-002) and GAP-02 (FIN-004) only.

Where this text says "today" it means the baseline code, read at 95927ef (`rules.liquidity_outlook`, `stress.run_scenario`).

## 1. Notation

| Symbol | Meaning | Source |
| --- | --- | --- |
| `t₀`, `d₀` | data cutoff (timestamp with zone) and its local calendar date | `report.data_cutoff` |
| `F` | required reserve (liquidity floor), `F ≥ 0` | `monitoring.liquidity_floor` (loader refuses `F < 0`) |
| `C₀` | opening cash | market value of the cash asset class in `portfolio.csv` |
| `dᵢ`, `Iᵢ`, `Oᵢ` | i-th forecast date (ascending, unique, `dᵢ ≥ d₀`), its inflows and outflows, `i = 1…n` | `liquidity.csv` |
| `Cᵢ` | projected cash after the flows of date `dᵢ` | computed |
| `m`, `h` | stress outflow multiplier and inflow haircut in % | `stress.scenarios` |

Every amount is a decimal number in the single configured currency. GAP-05 (no currency validation) is unchanged.

## 2. Definitions

**D1. Opening cash.** `C₀` is the market value of the configured cash class, as valued at `valuation_asof ≤ t₀`. It is the cash
position at the data cutoff, before any forecast flow.

**D2. Effective date of the floor.** The floor applies from the data cutoff. `F` constrains `C₀` exactly as it constrains every
later point. A review describes the position at `t₀`, and a reserve that applied only after the first forecast flow would leave
the opening position ungoverned (GAP-01).

**D3. Trajectory.** The base trajectory is the sequence of points `P = ((d₀, C₀), (d₁, C₁), …, (dₙ, Cₙ))` with
`Cᵢ = Cᵢ₋₁ + Iᵢ − Oᵢ`. The opening point comes first. When a forecast row is dated `d₀`, it comes after the opening point,
because the opening is the position before any flow. A stress scenario has the trajectory
`Cᵢˢ = Cᵢ₋₁ˢ + Iᵢ·(1 − h/100) − Oᵢ·m`, with `C₀ˢ = C₀`. The opening is never stressed: it is reported cash, not a forecast.

**D4. Reserve breach.** A point is in breach exactly when `C < F` (CONSTRAINT); otherwise it is OK. Equality `C = F` is not a breach.

**D5. Minimum cash.** `C_min = min over P of C`. The point that reaches it is the earliest point carrying that minimum value
(ties go to the earlier date, and to the opening before a row dated `d₀`).

**D6. First breach.** The date of the first point of `P`, in trajectory order, with `C < F`. If there is none, the value is "none".
A later inflow does not erase an earlier breach: every point keeps its own status.

**D7. Reserve shortfall.** At a point: `S = F − C` if `C < F`, else `0`. For a trajectory, the funding gap is
`G = F − C_min` if `C_min < F`, else `0`. At the opening: `S₀ = F − C₀` if `C₀ < F`, else `0`.

**D8. Reserve breach and negative cash.** A reserve breach is `C < F`. Negative cash (an overdraft) is `C < 0`. With `F > 0`,
every negative point is a breach, and its shortfall `F − C = F + |C|` contains the overdraft `|C|`. With `F = 0`, breach and
negative cash coincide. A breach with `C ≥ 0` is cash that exists but sits below the reserve. LIQ-001 adds no separate
overdraft flag (out of scope). The distinction can be read from the exported `projectedCash` (`< 0`) and is stated here.

**D9. Zero cash.** `C = 0` is a breach when `F > 0`, with shortfall `F`. It is not a breach when `F = 0`.

## 3. Monetary precision and comparison semantics

**P1. Values.** Each input amount is taken as the decimal number written in the file, `x = Decimal(repr(float(x_file)))`.
For a decimal with at most 15 significant digits, the double that the loader produces is the nearest one (measured: 0 failures
in 500,000 values; see §6). Python's shortest `repr` then returns exactly the written decimal (round-trip of 15 digits is
guaranteed by IEEE 754 binary64).

**P2. Arithmetic.** Sums, differences and the stress products `I·(1 − h/100)` and `O·m` are computed in exact decimal
arithmetic: Python `decimal`, precision 2,000 digits, with the `Inexact` trap set. No intermediate value is rounded. If an
operation ever needed rounding, the run would stop with an error rather than round silently. No input reachable through the
loader comes near that limit.

**P3. Comparison.** `C < F` is evaluated on the exact decimal values. There is **no tolerance and no rounding to cents**:
- equality is equality;
- one cent below is a breach, and so is 10⁻¹⁰ below.

**P4. Output.** The exported amounts (`projectedCash`, `netFlow`, `lowestCash`, `fundingGap`, `liquidityOpening.cash`,
`shortfall`) are the exact values converted once to the nearest double, at the boundary. The status is the status of the exact
value.

**P5. Rounding convention**, stated explicitly. Values come from `logs/rounding-conventions.json`.
- **Calculation: no rounding.** No liquidity amount is rounded before or during a decision.
  - A half-cent tie cannot affect a status, because nothing is rounded.
  - Negative values are exact: −1.005 stays −1.005.
  - A sub-cent input is kept as written. A shortfall of 0.001 or 0.005 is a breach, and its shortfall is exactly 0.001 or
    0.005.
- **Export boundary:** each exact result is converted once to IEEE 754 binary64, rounding to nearest with ties to even
  (`float(Decimal)`). This happens after the status is decided.
- **Display (existing code, unchanged, presentation only):** 2 decimals, half up applied to the magnitude of the *binary*
  value, with the sign added separately; Python `formats._fixed` and JS `toFixed` behave identically. A written tie therefore
  shows as its binary value rounds:
  - 1.005 → "1.00", 2.675 → "2.67", 10.075 → "10.07", −1.005 → "−1.00";
  - 0.125 (exact in binary) → "0.13".

  The display decides no status, but a sub-cent breach can show two equal figures (GAP-12).
- **Draft formula `floor(x·100 + 0.5)`, rejected and absent from the code:** it follows no convention.

  | Written | Draft | Half away from zero | Half toward +∞ | Half even |
  | --- | --- | --- | --- | --- |
  | 1.005 | 100 | 101 | 101 | 100 |
  | 2.675 | 268 | 268 | 268 | 268 |
  | 10.075 | **1007** | 1008 | 1008 | 1008 |
  | −1.005 | −100 | −101 | −100 | −100 |
  | −2.675 | −267 | −268 | −267 | −268 |
  | 9,999,999,999,999.995 | **999,999,999,999,999** | 10¹⁵ | 10¹⁵ | 10¹⁵ |

**P6. Decimal arithmetic or integer minor units.**
- With every input in whole minor units, integer minor units and exact decimals give identical results. Decimal arithmetic
  computes exactly the same sums.
- Integer minor units need more:
  - a known minor unit per currency, which requires a validated ISO 4217 code (GAP-05 is open);
  - a rule for sub-unit inputs, which can only be refused or rounded, and rounding is concealment.
- Exact decimals are therefore at least as strong, and they stay exact for sub-unit amounts.
- Recommended model: keep exact decimals for computation, and add minor-unit *validation* of inputs once the currency is
  validated (a refusal, never a rounding). That belongs with GAP-05 and GAP-09, not LIQ-001.

**P7. Exact replay by the contract validators (2.2+).** The engine starts from doubles and converts each exact result to a
double once. So for a 2.2 file the validators (Python and the browser, identical) can redo the computation instead of
estimating it:
- they read each exported input as the decimal of its shortest round-trip text: Python `repr`, JavaScript `String`, the
  same digits (tested);
- they replay the opening, every forecast row and every stress path in exact decimal arithmetic (Python `decimal`,
  JavaScript `BigInt`);
- every exported figure must be **exactly** the double the engine had to produce: `netFlow`, `projectedCash`, the stress
  flows, `lowestCash`, `fundingGap`, `liquidityOpening.shortfall`;
- every status must follow the exact comparison;
- the opening floor and each row floor must equal `validationPolicy.liquidityFloor`;
- every `startingCash` must equal the opening cash;
- the opening cash must equal the market value of the cash sleeve that `liquidityOpening.assetClass` names in the
  policy table.

There is **no tolerance**: a contradiction of any size, a tenth of a cent included, is an error (C07, C14, C15).

Why the 0.01 tolerances had to go for 2.2, measured in `logs/tolerance-*.json`: in both earlier packages a coherent
falsification hid a genuine breach of 0.005 (cash raised by 0.005, status set to OK, finding removed) and the file was
accepted as usable. Package A also accepted an opening floor lowered by any amount when no stress scenario was configured.

Files older than 2.2 come from the float engine, whose last bits drift. They keep the legacy checks (±0.01) and carry W07.

A fully coherent change of every figure, the cash sleeve included, is a change of the input data. That is not a
contradiction, so no consistency check can see it. It is the job of provenance: the input SHA-256 fingerprints in
`inputs[]`, re-running from the saved inputs, and the rc3 register receipts.

**Arithmetic limits (P2):**
- The context has 2,000 digits with the `Inexact`, `InvalidOperation` and `Overflow` traps.
- Any two finite doubles span at most about 1,300 decimal digits: 10³⁰⁸ × 10 against (5·10⁻³²⁴)².
- So no sum or product of doubles can need rounding, and the trap cannot fire on real inputs. If it ever did, the run would
  stop with an error instead of rounding (tested with 1/3).
- Package A's 80-digit context is exact for realistic amounts. It would refuse inputs whose magnitudes differ by more than
  about 60 orders, by raising an error, which is also fail-closed.

**Approaches evaluated:**

| Approach | False alerts at an exact floor | Conceals a genuine breach | Verdict |
| --- | --- | --- | --- |
| Today: binary float, strict `<` | yes (3 of 17 audit cases) | yes, for a shortfall smaller than the accumulated error (about 10⁻⁹ at 10⁷) | rejected |
| Float with a tolerance `ε` | no, if `ε` exceeds the error | yes, every shortfall below `ε` | rejected (arbitrary, conceals by design) |
| Round to cents, then compare (the first draft) | no | yes: 9,999,999.996 against 10,000,000 rounds to equal. It also assumes 2 decimals for every currency, while the currency is not validated (3-decimal currencies exist) | rejected |
| Integer minor units | no | no, if the minor unit is known | needs a validated currency model (GAP-05); out of scope |
| **Exact decimal on the written values** | **no** | **no** within the domain of L1 | **selected** |

**Limitations:**
- **L1. Domain.** The policy is exact for amounts written with at most 15 significant digits, for example up to
  9,999,999,999,999.99 with cents, or 999,999,999,999,999 without. For more digits, the CSV parser has already replaced the
  amount with a double before the engine sees it (pandas 2.3.3 is not even correctly rounded there: 31% of 16 to 18 digit
  values were off by at least one unit in the last place). The engine then compares the decimal value of that double exactly.
  The input approximation is not a comparison tolerance, but the engine cannot see a difference that the loader has already
  discarded. Proposed follow-up: GAP-09.
- **L2. A shortfall below the double's resolution.** Closed for 2.2 files by P7.
  - Case: 9,999,999.99 + 0.0099999999 against 10,000,000. The exact shortfall is 10⁻¹⁰, and the exported double equals the
    floor.
  - The engine reports CONSTRAINT, with its finding.
  - The validators replay the exact cash, agree with CONSTRAINT, and accept the file. (Before P7 they rejected it with C07:
    fail-closed, but a false rejection.)
  - The display still shows two equal figures (GAP-12, presentation only).
- **L3. Scope.** Allocation and concentration rules still use their tolerance of 10⁻⁹ percentage points. They are untouched.

## 4. Impact on contracts and historical results

**Why contract 2.2.0.**
- The meaning of existing fields changes. From LIQ-001, `liquidityStress[].lowestCash`, `lowestPeriod`, `firstBreach` and
  `fundingGap` may designate the opening point (the cutoff date), which is not in `path`.
- A 2.1 consumer re-checking C14 the 2.1 way would reject a correct new file, or misread it.
- A new block, `liquidityOpening`, and a new finding id, `LIQ-OPENING`, appear.
- The version therefore has to tell a consumer which semantics apply. The change is additive and keeps the major version
  (consumers check the major), so it is a minor bump.

**Rules:**
- `liquidityOpening` is **required from 2.2**: schema `allOf` if/then, plus a structure check in both validators.
- It is **optional below 2.2**, and such a file carries warning **W07**: "the opening cash was not tested against the
  floor". The interface shows "opening not checked" next to the lowest cash. An older file is accepted, but it is never
  presented as having passed the opening check.
- C14 counts the opening only when the block is present (old files keep their old semantics). C15 checks the block itself.

**Compatibility matrix** (tested in `tests/test_liquidity_opening.py` and `tests/test_rules_js_parity.py`, Python and the
browser giving the same verdict; the browser case in `tests/test_frontend_parity.py`):

| Input file | Verdict | Findings | Shown as |
| --- | --- | --- | --- |
| 2.0.0, no stress, no opening | accepted | W07 | "opening not checked" |
| 2.1.x, no opening | accepted | W07 | "opening not checked" |
| 2.2.0 from the engine, opening OK | accepted | none | normal |
| 2.2.0 from the engine, opening in breach | accepted | `LIQ-OPENING`, review item | critical cash state, finding |
| 2.2+ (2.2.0, 2.3.0, 2.10.1) without the block | **rejected** | structure `liquidityOpening` | import refused |
| Block of the wrong type (array, string) or a field of the wrong type or missing | **rejected** | structure | import refused |
| `asOf` not a date, or not the cutoff date | **rejected** | C15 | import refused |
| `status` unknown, or contradicting cash against floor | **rejected** | C15 | import refused |
| `shortfall` negative, or not `floor − cash` when in breach, or not 0 when OK | **rejected** | C15 | import refused |
| `cash` not the start of `liquidity[]`; `floor` not the policy floor | **rejected** | C15 | import refused |
| `assetClass` not in the policy table, or `cash` ≠ that sleeve's `marketValue` | **rejected** | C15 | import refused |
| 2.2: any figure of the trajectory or of a stress path off by any amount (0.001 included) | **rejected** | C07 / C14 / C15 | import refused |
| 2.0 / 2.1: the same off by less than 0.01 | accepted (legacy float engine) | W07 | "opening not checked" |
| Stress ignoring an opening breach | **rejected** | C14 | import refused |
| Opening breach without a Liquidity finding | accepted | W02 | warning |
| 1.x | **rejected** | structure `contractVersion` | import refused (unchanged) |

**Other outputs:**
- **`liquidity[]`:** shape unchanged. A status can change only in the exact-equality class (CONSTRAINT → OK). Amounts can
  change in their last bits only (now correctly rounded).
- **Briefing:** the liquidity table opens with "Start, at the data cutoff". The summary line and the decision use the opening
  when it is the lowest point or the first breach.
- **Interface:** the lowest projected cash and the cash-floor state count the opening.
- **Historical results:** saved reviews are not recomputed. Their exports stay as written, and on import they show W07 and
  "opening not checked". Re-running the same inputs can:
  - add `LIQ-OPENING` and one liquidity decision, when `C₀ < F`;
  - in stress, lower `lowestCash`, move `firstBreach` to `d₀` and raise `fundingGap`, when the opening is the lowest point;
  - turn an exact-equality CONSTRAINT into OK.

  The sample data gives identical figures, plus the opening row.

## 5. Reference values (derived by hand, then checked with an independent Decimal script)

| Case | Inputs | Expected |
| --- | --- | --- |
| R1 (FIN-002, mandatory) | `C₀` 5,000,000; `F` 10,000,000; +10,000,000 on `d₁` | opening CONSTRAINT, `S₀` 5,000,000; `C₁` 15,000,000 OK; `C_min` 5,000,000 at `d₀`; first breach `d₀`; base and every stress `G` = 5,000,000 (outflows are 0, so stress never goes lower); one finding `LIQ-OPENING` |
| R2 | `C₀` 5,000,000; `F` 10,000,000; −3,000,000 on `d₁` | `C₁` 2,000,000; `C_min` 2,000,000 at `d₁`; first breach `d₀`; `G` 8,000,000 |
| R3 (FIN-004b) | `C₀` 0.3; `F` 0.2; −0.1 | `C₁` = 0.2 exactly; OK |
| R4 (equality) | `C₀` 4,000,267.77; `F` 4,000,267.67; −0.10 | `C₁` = `F`; OK; no finding |
| R5 (one cent below) | `C₀` 4,000,267.77; `F` 4,000,267.67; −0.11 | `C₁` 4,000,267.66; CONSTRAINT; `S` 0.01 |
| R6 (one cent above) | `C₀` 4,000,267.77; `F` 4,000,267.67; −0.09 | `C₁` 4,000,267.68; OK |
| R7 (sub-cent below) | `C₀` 10,000,000; `F` 10,000,000; −0.001 | `C₁` 9,999,999.999; CONSTRAINT; `S` 0.001 (a cent rounding would hide it) |
| R8 (repeated fractions) | `C₀` 1,000,100.00; `F` 1,000,000.00; 1,000 daily rows of −0.10, then one row of −0.01 | after 1,000 rows `C` = `F` exactly, OK (float: 999,999.99999… or 1,000,000.0000…1); the last row is CONSTRAINT, `S` 0.01 |
| R9 (large values) | `C₀` 9,999,999,999,999.99; `F` 9,999,999,999,000.00; −999.99 | `C₁` = `F`, OK; with −1,000.00: CONSTRAINT, `S` 0.01 |
| R10 (long trajectory) | 3,650 daily rows of cent amounts that sum to 0, `C₀ = F` | every partial sum exact against an independent Decimal path; closing = `F`, OK |
| R11 (negative cash) | `C₀` 1,000,000; `F` 500,000; −1,250,000 | `C₁` −250,000; CONSTRAINT; `S` 750,000 = `F` + overdraft 250,000 |
| R12 (zero cash) | `C₀` 0; `F` 0 → OK; `C₀` 0; `F` 1 → CONSTRAINT, `S₀` 1 | as stated |
| R13 (opening equal, dated row on `d₀`) | `C₀ = F` = 10,000,000; −0.01 dated `d₀` | opening OK; row CONSTRAINT at `d₀`; first breach `d₀` from the row |
| T01–T17 | the 17 CIO-001B draws (`random.Random(7)`), each ending exactly on `F` | all OK (today: T04, T15, T17 CONSTRAINT) |

## 6. Root cause of the three false alerts (FIN-004)

The amounts are cent decimals that a double cannot hold exactly (0.1 = 0.1000000000000000055…). Each subtraction rounds again,
and the closing double of T04 is `4000267.669999999…`, one or more units in the last place below `4000267.67`, the double nearest
the floor. The strict `<` then flips. In 3 of 17 cases the error went down (false alert). In 8 it went up, which is the
dangerous direction: an exact shortfall smaller than the upward error would have been reported OK.
