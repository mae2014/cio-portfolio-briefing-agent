# LIQ-002 — Exact amount ingestion: minimal specification (not implemented)

Status: step 1 (LIQ-002a) implemented on `fix/liq-002`, 15 Dec 2026, after LIQ-001 reached `main` (`69581bb`). Closes GAP-09 for
every amount the engine reads (CSV, configuration, setup form). Step 2 not started.

## 1. Problem

`loader._numeric` reads every CSV cell as text (`pd.read_csv(..., dtype=str)`), then converts it with
`pd.to_numeric`. That conversion is correctly rounded only up to 15 significant digits: on 50,000 amounts with 16 to 18
digits, 15,332 came out as a neighbouring double (GAP-09 measurement). The rules then work exactly on that double
(`rules.exact` = `Decimal(repr(float))`). A long amount can therefore be classified on a value that is not the one written.

This is a property of one parser. It is not a financial requirement.

## 2. What the investigation shows

1. **The written text is already available**, before any conversion, in `_numeric`. No change to the CSV reader is needed.
2. **Ingestion and serialization are separate steps:**
   - ingestion: text → value used by the rules;
   - serialization: value → JSON double.

   Each can be made exact on its own.
3. **The exact replay of contract 2.2 (P7)** recomputes every status from the exported doubles. The engine's statuses
   and the replay agree only if the value the rules use is exactly a double. So:
   - an amount whose written decimal is exactly the double it converts to can be used exactly **today**, with no
     contract change;
   - an amount whose written decimal is not a double can be used exactly only if the contract also carries its decimal
     text. That is an additive change (2.3), not a breaking one.

## 3. Step 1 (LIQ-002a): exact or refused. No contract change

For each amount column (`market_value`, `expected_inflows`, `expected_outflows`; percentages keep their current path,
GAP-16):

1. Parse the cell text with `Decimal(text)`. Accept plain decimal notation only: sign, digits, optional point. Refuse
   exponents, thousands separators, `NaN` and `Infinity` with the existing message style.
2. Convert with Python `float(text)`, which is correctly rounded at any length, instead of `pd.to_numeric`.
3. **Accept the amount only if `Decimal(repr(float(text))) == Decimal(text)`**, compared numerically: the written decimal
   survives the round trip, so the double carries the written value exactly.
4. Otherwise, refuse the file with a named error and change nothing, for example:
   `portfolio.market_value, row 3: 12345678901234567.89 cannot be used exactly (more than 15 significant digits). Round
   it to cents or fewer digits and add the file again.`

Properties:
- Every amount of at most 15 significant digits passes, so no current file is refused. That holds for every realistic
  amount: cents up to about 10¹³ (10 trillion). Some longer amounts that happen to be exact also pass.
- No amount is ever silently altered. This is the temporary safety mechanism accepted by the owner.
- Nothing changes in the rules, the export, the contract or the validators. The P7 replay holds unchanged.
- Cost: loader only, plus messages (EN/FR), the template help text and tests:
  - 15, 16 and 17 significant digits;
  - values just under and over the limit;
  - negative, `1e3` and `1,000`;
  - the GAP-09 random sample, with 0 silent alterations;
  - one end-to-end refusal through the server.

## 3a. Scope extension, approved by the owner on 15 Dec 2026: every monetary boundary

The first version of this specification covered the CSV amounts only. The cash floor reaches the engine by three other
paths, each with its own lossy conversion. They follow the same rule (the written decimal is carried exactly or the
input is refused by name), and nothing else changes: contract 2.2, the rules, the export and the validators are untouched.

| Boundary | Lossy step before LIQ-002 | Now | Code |
| --- | --- | --- | --- |
| CSV amounts (`market_value`, `expected_inflows`, `expected_outflows`) | `pd.to_numeric` (not correctly rounded above 15 digits) | `exact_money` on the cell text; row-specific message | `loader._numeric` |
| YAML `monitoring.liquidity_floor` | `yaml.safe_load` gives a float before any check | the scalar's text is read from the composed document, for this key only (YAML spellings `1_000_000` and `1.0e+7` kept when exact; `.inf`, `.nan`, hex, booleans refused); other keys keep YAML's meaning | `loader._yaml_money` |
| `/api/run` `settings.liquidity_floor` | `json.loads` gives a float | the body is read with `parse_float=Decimal`; the floor is checked as written, a JSON number or decimal text; other numbers become floats as before. Non-finite, malformed, negative and non-preservable values are refused (400) before anything is written | `server._money`, `server.json_settings` |
| Browser setup form (unit: units, millions, billions) | `+amount * unit`: 2.007 × 10⁶ = 2007000.0000000002 | `decScale` moves the decimal point on the written digits; the form sends decimal text (`"2007000"`); reopening a saved review scales down the same way (2007000 in millions is 2.007) | `frontend/src/setup.js` |
| Saved `settings.json` | the request's value | the exact float the engine used, so reopening shows what was classified | `server.run_engine` |

Classification is unchanged and exact: cash equal to the floor is OK; one cent below is CONSTRAINT; no epsilon.
Tests: `tests/test_liq002_ingestion.py` (CSV, 53) and `tests/test_liq002_boundaries.py` (YAML, HTTP end to end with
refusal and persistence, browser scaling and reopening, 45).

## 4. Step 2 (LIQ-002b): direct `Decimal` ingestion. Target architecture

1. The loader keeps the `Decimal` from the text, and the rules and stress take `Decimal` amounts. `rules.exact` is then
   given a `Decimal`, so no float is involved at classification.
2. **Contract 2.3.0 (additive):** each exported amount whose decimal is not exactly its double gains a decimal-text
   companion, for example `projectedCashText`, `cashText` or `lowestCashText`. The numeric field stays: a 2.2 reader is
   unaffected.
3. The validators replay from the `…Text` value when it is present. They check that the double is its correctly rounded
   conversion, and fall back to the double when it is absent. The browser already replays in `BigInt` from decimal text.
4. The screen and the briefing show the exact text, which also resolves GAP-12 for such amounts.

Cost: loader, rules, stress, export, schema, both validators, display, examples and docs. A full LIQ-sized package. It
needs its own review.

## 5. Decision asked of the owner
- Approve LIQ-002a now, after LIQ-001 is merged.
- Schedule LIQ-002b only if real portfolios need more than 15 significant digits.

Option A of the earlier comparison (reject above 15 digits) is LIQ-002a, made more precise: it rejects only amounts that
cannot be carried exactly, not every amount above 15 digits. Option B is LIQ-002b.

## 6. Out of scope
- Currency and minor units (GAP-05).
- Percentage tolerances (GAP-16).
- Event-level flows (GAP-04).
- Any change to receipts, decisions or anchors.
