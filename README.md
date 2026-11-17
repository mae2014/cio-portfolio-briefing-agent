# CIO Portfolio Briefing Agent

**From portfolio data to a traceable investment-committee draft.**

A small, testable decision-support reference implementation for weekly monitoring of asset allocation, cash liquidity, manager watch lists and compliance exceptions. Financial calculations and exception detection run in deterministic Python; no language model, transaction API or external portfolio connection is required.

> **STATUS: REFERENCE MVP — NOT PRODUCTION-CERTIFIED.** Every briefing is a **DRAFT requiring authorized human review**. All included investment data are synthetic. Do not use this project for live investment decisions without independent controls, institutional approvals and data reconciliation.

**Data safety:** The CLI deliberately rejects non-synthetic classifications. Production portfolio data are out of scope.

## Why this exists

Investment committees need repeatable answers to practical questions:

1. **Are allocations inside policy?** Identify overweight/underweight breaches and near-boundary exposure.
2. **Can planned cash needs be met?** Project cumulative cash against a configurable minimum.
3. **What demands attention?** Surface open compliance exceptions, manager watch items and asset-class concentration.
4. **Who must decide?** Turn exceptions into review items with explicit owners and **no automatic action**.

The output is a consistent Markdown briefing accompanied by a timestamped JSON audit-evidence file. Source hashes help detect changed files; they do **not** establish the truth of the underlying valuations.

## Quick start

Python 3.10+ required.

```bash
cd cio-portfolio-briefing-agent
python -m venv .venv
source .venv/bin/activate
make install
make test
make run
```

On Windows, activate `.venv` with your shell's standard activation command. To run without `make`:

```bash
python -m pip install -e '.[dev]'
cio-briefing --config config/example.yaml --data-dir data/sample --output output/briefing.md
```

Generated files (intentionally Git-ignored):

- `output/briefing.md` — standardized **DRAFT** with exceptions, pending decisions and unknowns.
- `output/audit/<UTC-timestamp>-<run-id>.json` — SHA-256 input fingerprints, rule version, findings, briefing digest and non-approved status.

Explore the [full sample briefing](docs/example-briefing.md) without running anything.

Try validation without generating a briefing:

```bash
make check
```

## Controls demonstrated

| Control | Implementation | Explicit limitation |
| --- | --- | --- |
| Fail-closed data quality | Required columns, typed Pydantic row models, policy sums and freshness checks | No independent reconciliation with a custodian |
| Provenance | Manifest with source, owner, timestamp, classification and expected SHA-256 for every input | A source can still be inaccurate or malicious |
| Asset allocation | Deterministic weights, drift, limits and watch bands | No derivatives, look-through or currency conversion |
| Liquidity | Dated cumulative inflow/outflow forecast and minimum cash floor | Forecast inputs are not settled cash |
| Concentration | Configurable maximum by top-level asset class | No issuer, counterparty or correlated exposure check |
| Governance | `DRAFT_UNAPPROVED`; no order placement, settlement or approval function | No RBAC/signature service in this repository |
| Audit evidence | Exclusive-creation JSON file with content hashes | **Not truly immutable**; production needs WORM/append-only storage |

**Important performance distinction:** The demonstration shows supplied asset-class returns and arithmetic excess returns. It **does not calculate a portfolio TWR, IRR, attribution, drawdown, stress test or manager composite**. These would require additional governed data and methodologies.

## Example behavior

Synthetic demo inputs deliberately include:

- Private Equity at **25%** against a **22%** permitted maximum.
- An expected **17 November 2026** outflow leaving projected cash **below** the sample liquidity floor.
- A **Credit Fund Alpha** manager watch-list item.
- Open compliance items ranked according to *supplied*, not inferred, severity.

The program never converts these signals into trades or approvals.

## Repository map

```text
cio-portfolio-briefing-agent/
├── README.md                    # Purpose, demo and limitations
├── SKILL.md                     # Operator procedure and boundaries
├── LICENSE                      # MIT
├── Makefile                     # Developer commands
├── pyproject.toml               # Installable CLI and tool configuration
├── requirements.txt             # Compatible dependency ranges
├── config/example.yaml         # Reporting, monitoring and governance settings
├── data/sample/                # Fully synthetic CSV, JSON and input manifest
├── docs/
│   ├── ARCHITECTURE.md          # Data flow and trust boundaries
│   ├── GOVERNANCE.md            # Responsible operation and approval policy
│   └── data-contract.md         # Input schema and calculation conventions
├── src/cio_agent/
│   ├── cli.py                   # Command entry and failure handling
│   ├── loader.py                # CSV, config and cross-file validation
│   ├── schemas.py               # Pydantic models
│   ├── validation.py            # Manifest and source hashes
│   ├── rules.py                 # Deterministic calculations
│   ├── briefing.py              # Markdown output
│   └── audit.py                 # Local audit evidence
└── tests/                       # Rule, data-quality, governance and CLI tests
```

## Developer commands

| Command | What it does |
| --- | --- |
| `make install` | Install project plus developer tools |
| `make test` | Run unit and integration tests |
| `make lint` | Run Ruff static lint checks |
| `make audit` | Check dependency advisories with pip-audit (network required) |
| `make check` | Validate the sample data without a briefing |
| `make run` | Produce sample draft and audit evidence |

CI checks supported Python versions, tests, lint and dependency advisories on pushes and pull requests. Passing CI proves only those checks passed, **not** institutional compliance or production suitability.

## Boundaries and roadmap

Read [architecture](docs/ARCHITECTURE.md), [governance](docs/GOVERNANCE.md) and [data contract](docs/data-contract.md). Before any real institutional deployment, add authenticated data connectors, instrument-level holdings and FX treatment, reconciliation, user identity, independent approvers, immutable evidence retention, key management, threat modeling, controlled distribution and approved investment-performance methodology.

For investment offices working across African markets, multi-currency valuation, intermittent source delivery and inconsistent identifiers are especially relevant integration research areas — **not currently implemented features**.

## License

MIT © 2026 Maé Mpah. See [LICENSE](LICENSE). Contributions are welcome via pull requests that include tests and update the documentation for changed assumptions.
