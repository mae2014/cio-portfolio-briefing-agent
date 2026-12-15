# CIO Capital Decision Infrastructure

## Product identity

- Product: CIO Control.
- Company: Systelia Systems.
- Portfolio project: G01-P01.
- Doctrine: PERFORM - MAXIMIZE - PRESERVE.
- Target: Professional Evaluation Release, 30 December 2026.
- Standard: international institutional decision-support quality.
- Delivery: independently usable software, not a portfolio demonstration.

## Intended users

Chief Investment Officers, Investment Directors, Portfolio Managers,
Operating Partners, Chief Risk Officers, Treasury Directors, CFOs,
investment committees, asset owners and internal auditors.

Target institutions include private equity funds, family offices,
investment holdings, pension funds and institutional asset managers.

Institutional adoption and production certification are not established.

## Product principles

- Local-first operation.
- No Systelia accounts, data collection or automatic telemetry.
- No mandatory external AI.
- Optional AI requires explicit consent and a customer-provided API key.
- Deterministic financial computations.
- Financial integrity is distinct from source truth.
- Human authority remains final.
- No autonomous trading, payments or investment approvals.
- No unsupported claims of certainty, economic value or readiness.
- Missing critical evidence must prevent a ready-to-decide status.

## 1. Existing functional foundation

### Workspace and user experience

- Local browser application.
- English and French interfaces.
- Responsive layouts and keyboard accessibility.
- New reviews, saved reviews and reopening the latest review.
- Historical review listing.
- Public synthetic demonstration and downloadable CSV templates.
- Technical details, explanatory guides and financial visualizations.
- Autonomous Python packaging: locally validated on macOS.

### Institutional configuration

- Institution, reporting period and data cutoff.
- Committee date and reporting currency.
- Cash asset class and minimum cash reserve.
- Concentration limits and allocation watch buffers.
- Maximum valuation age.
- Decision owner and stress settings.
- Some advanced settings require configuration files.

### Financial data infrastructure

- Portfolio valuations and asset-class returns.
- Investment policy targets and allocation limits.
- Liquidity forecasts.
- Manager oversight information.
- Compliance exceptions and source references.
- Metadata, classifications and input fingerprints.
- Required fields, schema and business-invariant validation.
- Duplicate detection and portfolio-policy consistency.
- Valuation freshness and cutoff checks.
- Fail-closed processing.
- Versioned output contracts and Python/JavaScript validators.
- Client-supplied values are explicitly unverified.

### Portfolio and performance intelligence

- Total portfolio market value.
- Market values and allocations by asset class.
- Allocation targets, drift and policy limits.
- Overweight and underweight findings.
- Near-limit monitoring.
- Asset-class concentration monitoring.
- Declared performance and benchmark comparison.
- Relative performance in percentage points.
- No consolidated portfolio return or advanced fund metrics yet.

### Liquidity monitoring

- Opening cash at the data cutoff.
- Expected inflows and outflows.
- Cumulative dated cash forecasts.
- Minimum projected cash and funding gaps.
- First breach of the cash floor.
- Opening-balance breaches.
- Exact floor classification within current ingestion limits.
- Interactive cash trajectories and finding links.
- LIQ-001R contract 2.2.0 and exact validator replay.
- Historical contract compatibility with explicit limitations.

### Scenario and stress testing

- Base forecast.
- Increased forecast outflows.
- Reduced or withheld forecast inflows.
- Combined stress.
- Configurable deterministic stress scenarios.
- Minimum liquidity, first breach and funding gap per scenario.
- Current stress scales aggregated flow categories.

### Manager and compliance oversight

- Manager status and watchlist.
- Updates, actions, owners and deadlines.
- Open compliance exceptions.
- Declared materiality, limits and observed values.
- Source references and exception prioritization.
- No independent legal or regulatory determination.

### Exception and committee workspace

- Consolidated exception register.
- Observed figures, limits, deviations and rule references.
- Review items, owners and deadlines.
- Decision recording: APPROVE, REJECT, DEFER, ESCALATE.
- Self-declared author, timestamp and comments.
- Append-only decision corrections.
- Decision queue and completion tracking.
- Draft committee briefing in English or French.
- Markdown briefing and machine-readable JSON.
- Original financial outputs remain unchanged by decisions.

### Control and optional Analyst

- Financial figures linked to allowed source fields.
- Refusal of unsupported numerical claims.
- Controlled wording and prohibited categories.
- Fail-closed text acceptance and control journal.
- Optional model-assisted selection of approved sentence templates.
- Review summaries and finding explanations.
- Consent preview, explicit consent and revocation.
- Customer API key, token reporting and call limits.
- No guarantee of reasoning quality merely from text acceptance.

### Audit, privacy and continuity of storage

- SHA-256 input and output fingerprints.
- Versioned rules and run identifiers.
- Hash-chained decision, Control and Analyst journals.
- External receipts and journal anchors.
- Full fingerprint verification supported.
- Backup, restoration and integrity checks.
- Local operational logs without financial file contents.
- Local storage and loopback-only server.
- No native encryption, authenticated identity or digital signatures.
- External receipts are required for certain tamper detections.

## 2. Active reliability and delivery work

### Packaging and installation

- Non-editable wheel installation.
- Embedded frontend and runtime configurations.
- User workspace outside the installed package.
- Independent financial review and decision workflow.
- Restart and integrity acceptance.
- Permanent macOS, Windows and Linux installation checks.
- User documentation and troubleshooting.

### LIQ-002: exact financial ingestion

- Preserve the meaning of original monetary input text.
- Reject amounts that cannot be represented without alteration.
- Validate CSV, configuration and interface monetary inputs.
- Prevent silent float conversion errors.
- Improve exact amount presentation where required.
- Direct Decimal architecture and contract evolution subject to review.
- See LIQ-002-SPEC.md.

## 3. Target engines

These are approved product directions, not implemented capabilities
or guarantees that every listed function will ship in December.

### Capital Liquidity Engine

- Capital position and available liquidity.
- Capital commitments and unfunded commitments.
- Capital calls and dated obligations.
- Contractual obligations versus expected flows.
- Confirmed versus uncertain distributions.
- Explicit cash-flow categories and timing granularity.
- Funding gaps, duration and coverage alternatives.
- Distinct stress treatment of obligation categories.
- Evidence-linked financing availability.
- No assumption that modeled funding is actually accessible.
- No full legal-rights or autonomous execution engine.

### Evidence Intelligence Engine

- Source identification and evidence lineage.
- Source dependency and shared upstream origins.
- Independent corroboration.
- Freshness and contradiction checks.
- Missing evidence and assumption register.
- Facts versus source claims versus assumptions.
- Evidence strength E0-E3.
- Critical-evidence readiness gates.
- Evidence requests and decision-source traceability.
- No invented probability or independent verification claim.

### Decision Challenge Engine

- Decision intake and objective definition.
- Alternatives including the status quo.
- Financial consequences and liquidity impact.
- Constraint and assumption challenges.
- Feasibility assessment F0-F2.
- Scenario and downside comparison.
- Evidence sufficiency and readiness assessment.
- Decision Evidence Card.
- Distinguish gross exposure, potential recovery,
  expected outcomes and realized outcomes.
- Realization assessment R0-R2.
- Probabilities only when independently supportable.
- Record uncertainty rather than invent confidence.
- Human authority over all decisions.

## 4. Professional workflow extensions

- Compare successive reporting periods.
- Identify new, persistent and absent exceptions.
- Distinguish missing observations from verified resolution.
- Carry forward relevant decision context.
- Track financial changes and prior decisions.
- Executive dashboard combining portfolio, liquidity,
  commitments, evidence and decision indicators.
- Separate sample discovery from real-data workspaces.
- Clear onboarding, templates and actionable input errors.
- Voluntary feedback without automatic financial data collection.
- Repeatable reporting cycles and independent usability validation.

## 5. Later extensions, not December commitments

- IRR, MOIC, DPI, TVPI and time-weighted returns.
- Advanced performance attribution and valuation intelligence.
- Fund, instrument, sector, geography and counterparty exposures.
- Look-through concentration and market-risk metrics.
- Advanced covenant monitoring and capital planning.
- Multi-currency valuation and FX stress.
- Controlled PMS, ERP and custody integrations.
- Institutional PDF and committee-pack generation.
- Controlled interoperability and additional exchange formats.

P02, P03, company operating intelligence, process mining,
bank reconciliation and revenue assurance remain outside P01.

No hosted Systelia service that centralizes client financial data.

## 6. Evaluation release deliverables

- Installable software.
- Installation and troubleshooting guide.
- User manual.
- Synthetic example datasets.
- Financial data templates.
- Calculation methodology.
- Security and privacy documentation.
- Reproducible validation evidence.
- Known limitations.
- Voluntary evaluation feedback channel.

## 7. Release acceptance

- Independent installation and first-use workflow.
- Synthetic discovery and authorized own-data workflow.
- Correct financial calculations against independent references.
- No known critical financial regressions.
- Critical evidence traceability and no false-ready critical cases.
- Review generation and human decision recording.
- Repeat-period workflow.
- No unintended financial data transmission.
- Clear errors and explicit limitations.
- External evaluator can use the software without its developer.

First-use target: under 10 minutes in a prepared environment.

Additional engineering targets, not yet demonstrated:
- 100% critical evidence traceability.
- Zero false-ready cases in the critical validation suite.
- At least 95% anomaly detection and at most 5% false positives,
  measured on a defined benchmark.
- At least 70% workflow time reduction on comparable tasks.

## 8. Product assurance boundaries

Passing tests does not establish institutional certification,
source authenticity, regulatory compliance, competitive superiority
or actual economic benefit.

Current public status remains reference MVP / evaluation software
until a separately approved release changes that status.

Prioritize validated core capabilities over unsupported breadth.
Do not silently remove or expand the approved product scope.
