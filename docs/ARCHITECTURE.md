# Architecture and trust boundaries

```mermaid
flowchart TD
    A["Synthetic governed exports"] --> B["Manifest + schemas"]
    B --> C["Deterministic monitoring rules"]
    C --> D["Draft briefing"]
    C --> E["Local audit evidence"]
    C --> G["run_output.json (optional export)"]
    G --> H["Contract validator + CIO Control interface"]
    D --> F["Authorized human review"]
```

## Components

1. **Ingestion (`loader.py`)** reads local, prescribed filenames. Inputs are not fetched from live accounts.
2. **Validation (`schemas.py`, `validation.py`)** checks Pydantic row models, business invariants, file provenance, SHA-256, classification, timestamps and freshness. A failure blocks output.
3. **Rules (`rules.py`)** compute allocation drift, global asset-class concentration, projected cash and exception ordering without a model call.
4. **Briefing (`briefing.py`)** renders human-readable Markdown. It always identifies itself as a draft and calls out absent risk/performance data.
5. **Audit evidence (`audit.py`)** saves local records of hashes, exceptions, run version and approval state. Output is not an authorization or transaction.
6. **Export (`export.py`)** serializes a completed run for the CIO Control interface. It reads results only and refuses to export if they disagree with the audit record. See [INTEGRATION.md](INTEGRATION.md).

## Failure sequence

`bad input → validation exception → no briefing → BLOCKED_DATA_QUALITY audit record → non-zero exit`

Input hashes are computed independently of the source's claimed `verified` metadata; checksums detect alteration since the manifest was created, **not whether the original source was accurate**. Both input files and the manifest must therefore come through a trusted controlled process in a real deployment.

## Security and assurance limits

- No live integrations, authentication, access control or distribution mechanisms are provided.
- No access to broker, custodian or cash-transfer operations exists.
- Files in `output/` are local and ignored by Git, but they are **not encrypted by this project**.
- Exclusive-create JSON protects against filename collisions, not administrator modification or deletion. Use a WORM/append-only external system with retention controls to substantiate immutability.
- A stronger design would pin policy versions, approvals and source identities to institution-managed trusted keys and storage.
- Configuration and policy files themselves must be reviewed; the current tool does not verify signatures or entitlement to edit them.

## Extension points

- Replace export files with authenticated PMS, custody, risk and compliance adapters.
- Introduce reconciliation and currency valuation before computing weights.
- Use security identity and segregation-of-duties controls before any approval service.
- Add instrument-level concentration, duration, asset-liquidation stresses and exposure aggregation (today only the cash-flow forecast is stressed).
- Add controlled narrative generation, if desired, only after deterministic facts are computed.
