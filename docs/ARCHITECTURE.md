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

## v1.0 scope: thirteen dimensions

CIO Control v1.0 is a **local tool for one institution and one user**: a Python process on the user's own computer,
bound to `127.0.0.1`, serving one page and saving reviews in a folder of that computer. It is not a hosted service.
For each dimension: what v1.0 does, what is outside v1.0, and the condition to meet **before any hosting**
(any deployment reachable by another person or another computer, including a shared network drive or a cloud VM).

### 1. Front-end
- **Done:** one self-contained page (`frontend/index.html`, built by `scripts/build_frontend.py` from `frontend/src`):
  no framework, no external request, fonts embedded, English and French catalogues, WCAG AA contrast tested, phone to
  desktop widths tested in a headless browser.
- **Outside v1.0:** user accounts in the interface, several users editing at once, offline installation as an app.
- **Before hosting:** the page assumes one trusted user; every screen that records a decision needs an authenticated
  identity instead of the self-declared author name.

### 2. API
- **Done:** a small JSON API in `src/cio_agent/server.py` (standard library `http.server`): run a review, list and open
  reviews, read and append decisions, Analyst status, consent and generation. JSON only, size limits per request
  (16 KB for a decision, 30 MB for a run), `Host` and `Origin` must be the local address, no request logging.
- **Outside v1.0:** a versioned public API, API keys for other systems, webhooks.
- **Before hosting:** replace the standard-library server by a production server behind TLS; add authentication and
  authorization to every endpoint; keep the `Host`/`Origin` checks for the real domain; add CSRF protection.

### 3. Storage
- **Done:** plain files in the workspace folder (default `./workspace`, ignored by Git): one folder per review with
  `run_output.json`, `briefing.md`, `settings.json` and a copy of the input files; `decisions.jsonl`,
  `controls.jsonl`, `analyst_consent.jsonl` and `analyst_calls.jsonl` are append-only and hash-chained
  (`ledger.py`), written with `fsync` under a lock. A saved review is never overwritten.
- **Outside v1.0:** a database, encryption at rest by the tool, retention rules, several institutions in one folder.
- **Before hosting:** encrypted storage with access control and backups; the chain heads recorded outside the server
  (minutes or a WORM store), since a complete rewrite of a journal is detectable only against a head kept elsewhere.

### 4. Authentication
- **Done:** none, by design: the only user is the person at the computer. A decision records a self-declared author.
- **Outside v1.0:** accounts, single sign-on, roles, segregation of duties.
- **Before hosting:** authentication for every request (institution SSO preferred), roles that separate who prepares,
  who decides and who administers, and decision records bound to the authenticated identity.

### 5. Hosting
- **Done:** runs only on the user's computer (`cio-control serve`, `127.0.0.1`). A separate public demo
  (`scripts/build_demo.py`, `dist/demo`) is a static page for Vercel or GitHub Pages: one fictitious review, no server,
  no request (`connect-src 'none'`), files, new review, Analyst and decisions off; the build refuses a run that is not
  synthetic. The GitHub Pages workflow publishes it by manual trigger only; nothing is deployed from this repository.
- **Outside v1.0:** any hosted deployment.
- **Before hosting:** every condition of this section met and reviewed by the institution's security function.

### 6. Cloud
- **Done:** nothing runs in a cloud. The only outbound call is the optional Analyst (Anthropic API), off until
  consent, sending only the listed fields, with the key read from the environment of the local process.
- **Outside v1.0:** cloud storage, cloud compute, other model providers.
- **Before hosting:** a data-processing agreement and data-residency decision for every provider; the Analyst key held
  in a secret manager, never in files.

### 7. CI/CD
- **Done:** GitHub Actions on every push and pull request (Python 3.11 and 3.12): engine run on the sample, page build,
  full test suite with a headless browser, `ruff`, `pip-audit`. A pre-push hook (`make hooks`) refuses a push unless
  `make check` passes on exactly the commit pushed. No automatic deployment.
- **Outside v1.0:** release automation, signed releases, deployment pipelines.
- **Before hosting:** a deployment pipeline with protected branches, required reviews, pinned and verified
  dependencies, and a rollback procedure.

### 8. Security
- **Done:** local binding and `Host`/`Origin` checks; a strict Content-Security-Policy (only the page's own inline
  script by hash, no external source), `X-Frame-Options: DENY`, `nosniff`, `no-referrer`, `no-store`; the engine fails
  closed on any invalid input; every text shown to the committee goes through the Control; no trading or transfer
  capability; dependency advisories checked in CI; the whole Git history (every branch) scanned for keys, tokens,
  passwords, e-mail addresses and large or workspace files before v1.0.
- **Outside v1.0:** penetration testing, threat model sign-off, encryption of the workspace.
- **Before hosting:** TLS, authentication (4), a threat model and an external security review; workspace encrypted.

### 9. Rate limiting
- **Done:** only where a cost or an outside party is involved: the Analyst is capped per review (20 calls) and per day
  (40 calls, UTC), counted in `analyst_calls.jsonl`; request bodies are size-limited.
- **Outside v1.0:** per-client rate limits on the API (one local user does not need them).
- **Before hosting:** per-user and per-address limits on every endpoint, at the proxy and in the application.

### 10. Cache and CDN
- **Done:** none needed: one page served from the local process, every response `Cache-Control: no-store` so no review
  data is cached by the browser.
- **Outside v1.0:** a CDN or any shared cache.
- **Before hosting:** keep review data out of every shared cache (`no-store` on all API responses); only the static
  page may be cached, and only once it carries no data.

### 11. Scaling
- **Done:** one user, one institution, one process (`ThreadingHTTPServer`); a run takes seconds on files of up to 5 MB
  each; journals are capped at 5 MB.
- **Outside v1.0:** several users, several institutions, horizontal scaling.
- **Before hosting:** storage that supports concurrent writers (the journal lock is per process), and tenant isolation
  if more than one institution is ever served.

### 12. Logs
- **Done:** no request log, by design (nothing about client data is written outside the review folder). What matters is
  journaled: decisions, Control verdicts (codes and positions, not the text), consent, Analyst calls (without client
  data); each journal is hash-chained and verifiable.
- **Outside v1.0:** operational logs, metrics, alerting.
- **Before hosting:** access and error logs without client data, kept under the institution's retention policy, and
  alerts on failed authentication and on chain verification failures.

### 13. Recovery
- **Done:** a review is a folder: copying the workspace folder is a complete backup, and copying it back restores it;
  journals are verified when read, so a damaged or altered line is reported instead of being trusted; a failed run
  saves nothing.
- **Outside v1.0:** automatic backups, point-in-time restore, a recovery runbook tested by the institution.
- **Before hosting:** scheduled encrypted backups with a tested restore, defined recovery time and recovery point
  objectives, and the chain heads kept outside the server so that a restore can be checked against them.
