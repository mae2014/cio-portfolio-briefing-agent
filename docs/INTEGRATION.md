# Engine → contract → interface

```mermaid
flowchart LR
    A["data/sample CSV + manifest"] --> B["Engine: loader + manifest checks"]
    B -- "fail" --> X["BLOCKED_DATA_QUALITY audit record · no briefing · no export · exit 2"]
    B -- "pass" --> C["Rules"]
    C --> D["briefing.md"]
    C --> E["audit/<run>.json"]
    C --> F["run_output.json (export.py)"]
    F --> G["validate_contract.py"]
    G -- "exit 1" --> R["REJECTED"]
    G -- "exit 3" --> K["BLOCKED_DATA_QUALITY · inspect only"]
    G -- "exit 0" --> H["DATA_QUALITY_CLEARED · listed inputs passed · not proof of a complete review (2.2 does not require all six files)"]
    F --> I["CIO Control (frontend/index.html), same rules in the browser"]
```

## Division of responsibilities

| Layer | Owns | Does not |
| --- | --- | --- |
| Engine (`src/cio_agent`) | Input validation (primary, fail closed), every financial calculation, the briefing, the audit record | Know anything about the interface |
| Export (`export.py`) | Serializing what the engine computed into the contract; refusing if the recomputed exceptions differ from the audit record | Add, infer or rate anything. Fields the engine does not produce are `null` (e.g. `severity` of an allocation breach) |
| Contract (`contract/`) | Structure, 14 hard rules and 6 warnings; input age recomputed from timestamps against the run's own freshness limit | Prove provenance; recompute input hashes (it never sees the CSVs); prove that every required source file is listed (2.2) |
| Interface (`frontend/`) | Display, the same 22 rules re-run in the browser (`src/contract_rules.js`), import of another `run_output.json` | Compute financial results; approve, trade or edit anything |

## Mapping from engine results

| Engine result | Export | Notes |
| --- | --- | --- |
| `rules.allocations` | `policy[]`, `concentration[]` | Weights unrounded (6 decimals); status and drift exactly as computed |
| `rules.liquidity_outlook` | `liquidity[]` | Cumulative projected cash in the configured currency against `liquidity_floor`, added and compared in exact decimals |
| `rules.opening_position` | `liquidityOpening` (required from 2.2) | Cash at the data cutoff against the floor; C15 checks it is the start of `liquidity[]` and the cash sleeve's market value; C07/C14 replay 2.2 trajectories exactly |
| `rules.collect_exceptions` (= audit `exceptions`) | `exceptions[]`, same order | One record per audit entry; IDs `ALLOC-*`, `CONC-*`, `LIQ-OPENING`, `LIQ-<date>`, compliance IDs as supplied, `MGR-*` |
| `briefing.decision_items` (§7 of the briefing) | `reviewQueue[]` | Each item linked to the finding it concerns |
| `stress.liquidity_stress` | `liquidityStress[]` (2.1, optional) | Full path per scenario; C14 re-derives it from `liquidity[]`, the opening point included from 2.2 |
| Manifest + audit hashes | `inputs[]`, `manifest` | `sha256Verified` is true only because the engine matched each file to its declaration |
| Audit folder | `runs[]` | All records, newest first, including blocked runs |

Severity is reported only where the source supplies it (`compliance.csv` materiality). The engine ranks nothing else, so neither does the export.

## Changes made to the engine for the integration

Behaviour-preserving extractions plus one opt-in flag; no rule changed. The test suite proves the briefing is byte-identical and the audit exception list identical before and after.

- `rules.collect_exceptions(inputs)`: the exception list previously built inline in `cli.main`.
- `briefing.decision_items(inputs)`: the decision rows previously built inline in `generate_briefing`, with a `ref` to their finding.
- `cli --run-output PATH`: after a successful run, writes the export atomically. A previous export at that path is deleted when a run starts, so a blocked run never leaves stale results behind.

## Freshness

The limit comes from the run: `validationPolicy.freshnessMaxH = monitoring.max_valuation_age_days × 24` (168 h for the sample config), applied to every input, as the engine applies it. The engine refuses older inputs; the browser and validator re-check imported files, which is the only way a stale input can reach them.

## Known limits

- No attestation: any program can write a file that passes the contract. A signed export (key managed outside this repository) would be required to prove origin.
- Rules exist twice (Python validator, `frontend/src/contract_rules.js`). `tests/test_rules_js_parity.py` runs the JavaScript module under Node on 27 cases and compares every verdict with Python; a change to one side must be made to the other.
- The interface's briefing view is a rendition of the run output. The authoritative draft is `briefing.md`, whose SHA-256 the interface displays.
