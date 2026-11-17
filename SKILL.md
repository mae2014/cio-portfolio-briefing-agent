# Weekly Portfolio Monitoring & Investment-Committee Briefing

## Purpose

Turn validated weekly portfolio, policy, liquidity, manager and compliance inputs into a **reviewable** investment-committee briefing. This is a reproducible procedure, not a financial adviser, a trading agent or a substitute for institutional controls.

## When to use

Use for a supervised weekly portfolio exception-review demonstration or as a starting point for a governed institutional implementation. The bundled sample is synthetic.

## Required inputs

- `portfolio.csv`: asset classes, market values, reported returns, benchmark returns and valuation dates.
- `policy.csv`: targets and permitted allocation ranges.
- `liquidity.csv`: dated forecast inflows/outflows.
- `managers.csv`: status, watch-list indicators, owners and due dates.
- `compliance.csv`: explicit exception severity and source references.
- `meta.json`: origin, policy version and verification metadata.
- `config/example.yaml`: reporting dates, thresholds and governance constraints.

See [data contract](docs/data-contract.md) for exact schemas and assumptions.

## Procedure

1. Confirm the reporting period, source cutoff, policy version and investment-committee date.
2. Validate the inputs with `cio-briefing --config config/example.yaml --data-dir data/sample --check-only`.
3. If validation fails, **stop** and request corrected inputs. Never fill gaps silently.
4. Run `cio-briefing --config config/example.yaml --data-dir data/sample --output output/briefing.md`.
5. Review every allocation breach, liquidity projection, manager watch item and compliance exception against original source records.
6. Confirm the institution's actual delegated authorities. Every proposed action is subject to human review and any required approvals.
7. Resolve unknown risk information, unreconciled values and missing prior-week actions before circulation.
8. Circulate the document only after authorized institutional review.

## Standard output sections

1. Executive summary
2. Asset allocation
3. Performance and risk limitations
4. Liquidity outlook
5. Manager and operational updates
6. Compliance and risk exceptions
7. Decisions and human review required
8. Open items from prior week
9. Data lineage and limitations

## Non-negotiables

1. Never execute trades, manager changes, payments or policy waivers; never infer delegated authority.
2. Never represent source data as independently verified or claim a calculated portfolio TWR that has not been measured.
3. Never suppress exceptions, data gaps, liquidity constraints or material adverse information.

## Example operator request

> Validate this week's governed input files. If they pass, generate the standard IC briefing, flag exceptions, rank provided severities, identify decisions requiring human review and retain source references. Do not authorize or execute anything.
