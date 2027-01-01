# CIO Portfolio Briefing Agent

**From portfolio data to a traceable investment-committee draft, and an interface that shows exactly what the engine computed.**

**Demo (fictitious data, nothing to install):** <https://mae2014.github.io/cio-portfolio-briefing-agent/>

> **Systelia receives, stores and sees none of your data.** CIO Control runs on your computer: no account, no sign-in, no server that receives data. The optional Analyst, off until you consent, sends listed fields of a review to the model provider you configure, with your own key, never to Systelia.
>
> **Systelia ne reçoit, ne stocke et ne voit aucune de vos données.** CIO Control fonctionne sur votre ordinateur : ni compte, ni connexion, aucun serveur qui reçoive des données. L’Analyste facultatif, désactivé tant que vous n’y consentez pas, envoie les champs listés d’une revue au fournisseur de modèle que vous configurez, avec votre propre clé, jamais à Systelia.

A small, testable decision-support reference implementation for weekly monitoring of asset allocation, cash liquidity, liquidity stress, manager watch lists and compliance exceptions. Financial calculations and exception detection run in deterministic Python; no language model, transaction API or external portfolio connection is required. An optional Analyst, off by default, can arrange pre-written sentences with a language model.

> **STATUS: REFERENCE MVP — NOT PRODUCTION-CERTIFIED.** Every briefing is a **DRAFT requiring authorized human review**. All included investment data are synthetic. Do not use this project for live investment decisions without independent controls, institutional approvals and data reconciliation.

**Data safety:** By default the CLI rejects non-synthetic data. The local workspace (`cio-control serve`) processes a user's own files only on their computer (the optional [Analyst](#the-analyst-optional), once consented to, sends listed fields of a run to a model provider): it listens on 127.0.0.1, refuses other origins, loads nothing from the internet (fonts are embedded), saves reviews only in a local folder you can see, and labels every result *client data, source values unverified*.

![CIO Control: portfolio overview of the sample run](docs/img/overview.png)

| | |
| --- | --- |
| ![Exception register](docs/img/exceptions.png) | ![Investment Committee briefing](docs/img/briefing.png) |

<sub>CIO Control on the bundled engine run of `data/sample`. Every figure on screen comes from `run_output.json`; a browser test checks them against the Python results.</sub>

**What makes it trustworthy, in one line each**

- **Fails closed.** Stale, altered or inconsistent inputs stop the run: no briefing, no export, a `BLOCKED_DATA_QUALITY` audit record.
- **One source of truth.** The interface computes nothing financial; it displays the engine's export and re-checks it against 20 contract rules shared with the Python validator.
- **Proven, not claimed.** 1,353 tests: rules, stress, decision register, Control, Analyst, public demo, backup and restore, integrity, error log, contract, end-to-end (CSV → engine → JSON → validator), Python/JavaScript rule parity, browser display parity, WCAG AA contrast. 379 of them drive a headless browser and are skipped unless Chromium is installed (`make install-ui-test`); CI installs it.
- **Honest about limits.** Accepted, cleared and authentic are reported as three different guarantees.

Short films, synthetic sample: [Overview](docs/media/overview.webm) · [a run](docs/media/run.webm) · [a decision](docs/media/decision.webm). Recorded by `scripts/film.py`.

## Languages and wording

English and French, complete and equal: the selector in the header (EN / FR) changes words and formats, never a figure, and is remembered on the device. Every visible text comes from the catalogues `src/cio_agent/locales/en.json` and `fr.json`, shared by the engine and the screen; the engine writes the briefing in the language chosen for the review. Amounts, percentages and dates go through one formatter (`src/cio_agent/formats.py`, mirrored in `frontend/src/i18n.js`). Texts from your files are quoted in labelled fields, never put inside a sentence. The rules are in [docs/EDITORIAL.md](docs/EDITORIAL.md); `tests/test_editorial.py` checks them on every screen.

## Reading at a glance

Each screen answers one question; the overview answers "what is to be decided, and by when?" in two screen heights. Every state is followed by its action, a state most rows share is said once above the list, and detail opens in a side panel. Rules, checks and before/after captures: [docs/CLARITY.md](docs/CLARITY.md).

## Why this exists

Investment committees need repeatable answers to practical questions:

1. **Are allocations inside policy?** Identify overweight/underweight breaches and near-boundary exposure.
2. **Can planned cash needs be met?** Project cumulative cash against a configurable minimum, then stress the forecast with deterministic scenarios.
3. **What demands attention?** Surface open compliance exceptions, manager watch items and asset-class concentration.
4. **Who must decide?** Turn exceptions into review items with explicit owners and **no automatic action**.

The output is a consistent Markdown briefing accompanied by a timestamped JSON audit-evidence file. Source hashes help detect changed files; they do **not** establish the truth of the underlying valuations.

Each run can also be exported as `run_output.json` and explored in **CIO Control**, a single-file browser interface that reads the export locally (no server, nothing uploaded).

## Quick start

Python 3.11+ required. Not a developer? Follow [docs/INSTALL.md](docs/INSTALL.md): macOS and Windows, step by step, with troubleshooting.

```bash
cd cio-portfolio-briefing-agent
python -m venv .venv
source .venv/bin/activate
make install        # engine, contract validator, developer tools
make test           # unit, contract and end-to-end tests
make run            # engine run + run_output.json + contract validation
```

### Use it on your own data

```bash
cio-control serve   # or: make serve
```

This opens the workspace at `http://127.0.0.1:8765`. A new workspace is **empty**: describe the review (institution, period, cutoff, cash floor, concentration cap), add the five CSV files (templates are downloadable from the screen; columns are checked as each file is added), then **Run**. The engine validates first; if a check fails, nothing is drafted and the screen says what to fix. Each successful review is saved on your computer in `workspace/reviews/<run id>/` (results, briefing, settings and a copy of the five files); the workspace reopens on your latest review and lists the others in the left bar. Failed runs leave nothing behind. Use `--workspace PATH` to keep reviews elsewhere.

### Reading the screens

Main screens use committee language. **Details** (top bar) holds everything technical: run and finding identifiers, data state, fingerprints, rules, sources, the decision register's control code, and links to *Runs and audit*, *Technical checks* and *How it works*. On the liquidity chart, move over a date or use the arrow keys to read the forecast, each scenario and the gap to the floor (a subtraction done on screen: value minus floor); use the legend to hide a scenario; select a point below the floor, or press Enter, to open its finding. A scenario has no finding of its own: it opens the liquidity finding of the same date, if there is one.

### Record the committee's decisions

On a saved review, **Record decision** (decision queue on the Overview, or the detail of an exception) records Approve, Reject, Defer or Escalate for each review item. The name is free text and shown as *self-declared*, because there are no accounts; a comment is mandatory except to approve; the server sets the time (UTC). The Overview shows *x of y decided*.

- **Storage:** `workspace/reviews/<run id>/decisions.jsonl`, append-only. Nothing is edited or deleted: a correction is a new line that replaces the earlier decision for that item. `run_output.json` and `briefing.md` are never modified; the draft stays `DRAFT_UNAPPROVED`.
- **Verifiable chain:** each line holds the SHA-256 of the previous line. The chain is checked on every read and before every write; if it fails, the interface says so, no decision is counted and recording stops.
- **What the chain proves, and what it does not:** a change to any line that another line already follows is detected. The *last* line, and the removal of the final lines, are not: a person with access to the folder can change the last decision (Defer into Approve, say) or drop the last ones, and the shorter file is still a valid chain. Only a receipt kept elsewhere reveals that.
- **Receipt:** after each recorded decision the panel shows the register receipt, the first 12 characters of the fingerprint of the register's last line and the time of that decision, with **Copy receipt** (which copies `<review>=<fingerprint>`). The committee note prints it at its foot: *Register fingerprint: 3f9a0c1d2e4b at 14 Dec 2026, 10:32 UTC+03:00 (review …)* / *Empreinte du registre : … au …*. Keep it in the minutes or an e-mail, outside this computer. To check it later: **Data checks → Check a receipt**, or `cio-control verify --expect <review>=<fingerprint>` (also `restore ARCHIVE --expect …`). Decisions recorded after the receipt are normal and are counted; if no entry of the register ends with the receipt's fingerprint, the answer is *Lines removed or rewritten after this receipt*. The same receipt covers the review's Control journal and the Analyst call journal up to that decision: each decision records where both stood, so their last lines cannot be changed or removed afterwards unnoticed. Twelve characters catch any change made by hand or by a program that does not aim at them; a forger with large computing means could search for a rewrite matching 12 characters, so the full 64-character fingerprint (Details) is accepted wherever the short one is.
- A recorded decision is a statement, not an authenticated signature, a formal approval or an instruction to trade.

### How amounts are written

One rule (`src/cio_agent/amounts.py`) for the screen, the briefing and sourced text; tests compare the three. Below one billion, in full: `2,200,000 USD`. From one billion, abbreviated: `1.50B XAF`, `1.23T XAF`; when the abbreviation loses information the exact amount follows, `1.50B XAF (1,504,999,999)`, so that an amount just above a limit never reads like the limit. Headlines and labels use the short form alone: `5.00M`, `1.50B`.

### The Control

`cio_agent.control.control_text(text, review, agent)` is the one function any future writing agent must call before displaying a text. It calls no language model. It returns the text only if it is accepted **and** the verdict is recorded; a refused text comes back with its reasons and positions, uncorrected, and with no text to display.

```text
{{text:/policy/0/asset}} is at {{pct:/policy/0/current}}; cash falls to {{money:/liquidity/0/projectedCash}}.
```

| Format | Displayed | Format | Displayed |
| --- | --- | --- | --- |
| `pct` | `25.00%` | `date` | `2026-11-17` |
| `pct.pp` | `+5.00 pp` | `date.day` | `17 Nov` |
| `money` | `2,200,000 USD`, `1.50B XAF`, `1.50B XAF (1,504,999,999)` | `count` | list length or whole number; filters allowed on lists: `{{count:/exceptions?category=Compliance}}` |
| `money.m` | `5.00M`, `1.50B`, `1.23T` | `text`, `text.cap` | names and identifiers only |

- **Refused:** references that do not exist or are not listed for that format; numbers, percentages, amounts and dates written directly, in digits or words; advice, direct or indirect (`advice`: "recommend", "should", "might want to", « il serait prudent de »); buying or selling wording (`buy_sell`), approval or validation (`approval`), guarantees (`guarantee`) and promised returns (`return_promise`), in English and French; invisible characters and look-alike letters; empty or over-long text. Rules: `config/control.yaml`; without valid rules nothing is displayed.
- **Journal:** `workspace/reviews/<run id>/controls.jsonl`, same chain and same limits as `decisions.jsonl`. It keeps fingerprints, reasons and excerpts of at most 40 source characters, not the whole text.
- **Limits:** acceptance proves where a figure comes from, not that the sentence uses the right field or reasons correctly. The word list is a floor, not a guarantee: it cannot recognise every paraphrase, and it refuses in excess ("not approved", "the report should arrive"). See [governance](docs/GOVERNANCE.md). Values rounded differently by the engine and the interface (exact ties) are refused. The gate binds only code that calls it.

### The Analyst (optional)

Off by default. It drafts a weekly summary (150 words at most) or the explanation of one finding. The language model **does not write prose**: it picks and orders sentences from `config/analyst.yaml`, whose figures are references to the run. The program builds the sourced text and the Control decides; a refused draft is never displayed (one retry, then abandoned).

**Enable it**

```bash
pip install -e '.[llm]'
export ANTHROPIC_API_KEY=...     # in the terminal that starts the server, never in a file of this project
cio-control serve
```

Then, on the Overview of a saved review: *See what would be sent* → your name → *I consent*. Consent is recorded in `workspace/analyst_consent.jsonl` (who, when; self-declared), is bound to the provider, the model and the list of fields, and can be revoked on the same card. Enabling sends nothing; each click on a button does.

**What is sent**: figures, dates and statuses of `run_output.json`, listed field by field on the consent screen with the exact message, plus our fixed instructions and templates; a retry adds reason codes. **Never sent**: the CSV files, the institution, names of assets, scenarios, managers or items, comments and descriptions. Figures of a portfolio remain sensitive even without names. The SDK also sends technical headers (its version, the operating system, the Python version). What the provider keeps depends on your agreement with it.

**Cost**: the configured model, `claude-haiku-5-5`, was listed from $0.10 per million input tokens and from $0.50 per million output tokens on 2026-11-25. Estimate, not measured: about 2,500 input tokens for the sample summary, and at most 4,000 output tokens (`max_tokens`), so under $0.003 a call and under $0.006 a click at that price. Changing the model asks for consent again. Caps: 20 calls per review, 40 per UTC day; retries and failures count. Tokens actually used are shown and journaled.

**Journal**: `workspace/analyst_calls.jsonl` holds model, tokens, prompt fingerprint and outcome, no text. Drafts are not saved. **Limits**: implicit proxies are not used, and `ANTHROPIC_LOG` or `ANTHROPIC_CUSTOM_HEADERS` block the Analyst; if the model declines there is no fallback to another model; a run with very many breaches cannot fit in 150 words and is refused; provider-side retention and the quality of the model's choices are not verified by this project.

Without the server, `frontend/index.html` opens as a file: it can open a saved `run_output.json`, but it cannot process CSV files or keep reviews. (`?sample` in the address shows the bundled demo run, for documentation only.)

On Windows, activate `.venv` with your shell's standard activation command. Without `make`:

```bash
python -m pip install -e '.[dev]'
cio-briefing --config config/example.yaml --data-dir data/sample --output output/briefing.md --run-output output/run_output.json
python contract/validate_contract.py output/run_output.json --report output/validation_report.json
```

### What a run produces

All generated files are Git-ignored.

| File | Produced by | Content |
| --- | --- | --- |
| `output/briefing.md` | engine | The standardized **DRAFT** briefing: exceptions, pending decisions and unknowns |
| `output/audit/<UTC-timestamp>-<run-id>.json` | engine | SHA-256 input fingerprints, rule version, findings, briefing digest, non-approved status |
| `output/run_output.json` | engine (`--run-output`) | Everything the interface shows, in the shared contract (`contract/run_output.schema.json`) |
| `output/validation_report.json` | `contract/validate_contract.py` | Contract and consistency checks C01–C15 / W01–W07, input re-checks, verdict |

### Validation outcomes

The engine **fails closed**: invalid, stale or altered inputs stop the run, write a `BLOCKED_DATA_QUALITY` audit record and produce no briefing and no export (exit code 2). The contract validator is a second line of checks on the exported JSON:

| Exit | State | Meaning |
| --- | --- | --- |
| 0 | `DATA_QUALITY_CLEARED` | Contract accepted, every listed input passes; the draft may go to human review (still `DRAFT_UNAPPROVED`) |
| 3 | `BLOCKED_DATA_QUALITY` | Contract accepted for inspection only; an input fails, nothing may be presented as verified |
| 1 | `REJECTED` | Structure or a hard consistency rule is violated |
| 2 | `UNREADABLE` | File missing or not JSON |

Accepted, cleared and *authentic* are three different guarantees. Contract 2.2 does not require every source file to be listed in `inputs[]`: a file that lists fewer can still be `DATA_QUALITY_CLEARED`, so that state is not proof of a complete review. The engine always lists all six. Passing the contract does not prove that the engine produced a file; re-running the engine on the same inputs and comparing the briefing SHA-256 does.

Explore the [full sample briefing](docs/example-briefing.md) without running anything. Validate inputs without generating a briefing with `make check-data`.

## Back up your reviews

*Sauvegarder vos revues : la version française suit.*

Everything CIO Control keeps is in the `workspace` folder on your computer: saved reviews, their settings and the five files, decision registers, Control journals and the Analyst journals. Back it up with:

```bash
cio-control backup                        # writes backups/cio-control-backup-<UTC time>.zip beside the workspace
cio-control backup --out /Volumes/Safe    # or into a folder you choose
```

The archive holds every file of the workspace (the error log excepted) and `MANIFEST.json`, with the size and SHA-256 of each file. It holds client data: store it as you store the workspace. Nothing is sent anywhere.

```bash
cio-control restore backups/cio-control-backup-20261208T090000Z.zip
```

Restore checks the manifest, extracts every file into a temporary folder beside the workspace and checks its fingerprint, then verifies every decision register and journal of the copy; only then does the copy replace the workspace, in one rename. It never writes half a workspace. An altered archive is refused with the file named, and nothing is changed. A workspace that already holds files is never replaced without `--force`; with it, the current workspace is kept aside as `workspace.before-restore-<time>`, not deleted. The manifest is not signed: a person able to rewrite a file and its fingerprint is still caught by the hash chain of an edited register, not by the manifest.

`cio-control verify` checks every chain (decision registers, Control journals, Analyst journals) and names the review of any one that fails, with its line; it exits with 1 if one does. `cio-control serve` runs the same check at start-up: a band on every screen names the review concerned, in English or French, and every other review opens as usual. A limit to know: changing only the last line of a register, or removing final lines, is detected only against a receipt kept elsewhere. Give the receipts you kept, one per review, and they are compared too; restore refuses the archive if one does not match, and nothing is written:

```bash
cio-control verify --expect 20261126T090000Z-0123456789ab=3f9a0c1d2e4b
cio-control restore backups/cio-control-backup-20261208T090000Z.zip --expect 20261126T090000Z-0123456789ab=3f9a0c1d2e4b
```

**En français.** Tout ce que CIO Control conserve est dans le dossier `workspace` de votre ordinateur. `cio-control backup` en écrit une archive horodatée avec un manifeste SHA-256 (dans `backups/`, ou `--out` pour un autre dossier) ; rien n’est envoyé nulle part. `cio-control restore <archive>` vérifie le manifeste, chaque fichier et chaque registre dans un dossier temporaire avant de remplacer l’espace de travail en une seule fois ; il refuse une archive altérée en nommant le fichier, et ne remplace jamais un espace qui contient des fichiers sans `--force` (l’ancien est alors conservé à côté, pas supprimé). `cio-control verify` vérifie toutes les chaînes et nomme la revue concernée ; la même vérification a lieu à l’ouverture, avec un bandeau sur chaque écran, et les autres revues restent lisibles. Limite à connaître : la chaîne détecte toute modification d’une ligne déjà suivie par une autre, mais la dernière ligne et la suppression des dernières lignes ne sont détectées que face à un reçu gardé ailleurs. Après chaque décision, le panneau affiche le reçu du registre (12 caractères de l’empreinte et l’heure, bouton « Copier le reçu ») et la note au comité l’imprime en pied de page ; gardez-le au procès-verbal ou dans un e-mail, puis vérifiez-le dans Contrôles des données → Vérifier un reçu, ou avec `cio-control verify --expect <revue>=<empreinte>` (et `restore … --expect …`). Si l’empreinte ne correspond à aucune entrée du registre : « Lignes supprimées ou réécrites après ce reçu ». Le même reçu couvre le journal des contrôles de la revue et le journal des appels à l’Analyste jusqu’à cette décision : chaque décision enregistre où en étaient ces deux journaux.

Errors are written to `workspace/logs/cio-control.log` (five files of 1 MB at most, then the oldest is dropped): event codes, routes, status codes, exception class names and `file.py:line` frames only; never a message, a file's content, an amount, an institution or a person's name, or a key.

## Controls demonstrated

| Control | Implementation | Explicit limitation |
| --- | --- | --- |
| Fail-closed data quality | Required columns, typed Pydantic row models, policy sums and freshness checks | No independent reconciliation with a custodian |
| Provenance | Manifest with source, owner, timestamp, classification and expected SHA-256 for every input | A source can still be inaccurate or malicious |
| Asset allocation | Deterministic weights, drift, limits and watch bands | No derivatives, look-through or currency conversion |
| Liquidity | Dated cumulative inflow/outflow forecast and minimum cash floor | Forecast inputs are not settled cash |
| Liquidity stress | Configurable scenarios scale every forecast flow (outflow multiplier, inflow haircut); lowest cash, first breach, funding gap | Deterministic, not probabilistic; no market liquidity of non-cash assets |
| Concentration | Configurable maximum by top-level asset class | No issuer, counterparty or correlated exposure check |
| Governance | `DRAFT_UNAPPROVED`; no order placement or settlement; committee decisions recorded as self-declared statements, never as approval of the engine output | No RBAC/signature service in this repository |
| Audit evidence | Exclusive-creation JSON file with content hashes | **Not truly immutable**; production needs WORM/append-only storage |
| Export contract | `run_output.json` checked by a stdlib validator and the same rules in the browser | Proves structure and consistency, **not** provenance |

**Important performance distinction:** The demonstration shows supplied asset-class returns and arithmetic excess returns. It **does not calculate a portfolio TWR, IRR, attribution, drawdown, market or multi-asset portfolio stress test, or manager composite**. These would require additional governed data and methodologies. The only stress computed is the deterministic cash-flow stress of the liquidity forecast (see *Liquidity stress* above).

## Example behavior

Synthetic demo inputs deliberately include:

- Private Equity at **25%** against a **22%** permitted maximum.
- An expected **17 November 2026** outflow leaving projected cash **below** the sample liquidity floor.
- Under the combined stress scenario (outflows ×1.5, no inflows), projected cash falls to **−750,000 USD**: a 5.75M funding gap to the floor.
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
├── config/analyst.yaml         # Model, caps and controlled templates of the Analyst
├── config/control.yaml         # Rules of the Control (citable fields, refused wording)
├── config/example.yaml         # Reporting, monitoring, governance and stress settings
├── data/sample/                # Fully synthetic CSV, JSON and input manifest
├── contract/
│   ├── run_output.schema.json   # JSON Schema of the export (contract v2)
│   ├── validate_contract.py     # Stdlib validator: structure, C01–C15, W01–W07, exit codes
│   ├── examples/                # Reference outputs generated from real engine runs (+ regenerate.py)
│   └── tests/                   # Contract tests
├── frontend/
│   ├── index.html               # CIO Control, single self-contained file (built)
│   └── src/                     # shell.html, contract_rules.js (pure, Node-tested), decisions.js, analyst.js, details.js, liqchart.js, setup.js, guide.js, systemmap.js, app.js
├── scripts/build_frontend.py    # Embeds a validated engine run into frontend/index.html
├── docs/
│   ├── ARCHITECTURE.md          # Data flow and trust boundaries
│   ├── GOVERNANCE.md            # Responsible operation and approval policy
│   ├── data-contract.md         # Input schema and calculation conventions
│   └── INTEGRATION.md           # Engine → contract → interface: states, trust boundaries
├── src/cio_agent/
│   ├── cli.py                   # Command entry and failure handling
│   ├── loader.py                # CSV, config and cross-file validation
│   ├── schemas.py               # Pydantic models
│   ├── validation.py            # Manifest and source hashes
│   ├── rules.py                 # Deterministic calculations
│   ├── stress.py                # Deterministic liquidity stress scenarios
│   ├── briefing.py              # Markdown output
│   ├── amounts.py               # How amounts are written
│   ├── audit.py                 # Local audit evidence
│   ├── server.py                # Local workspace server (127.0.0.1 only)
│   ├── decisions.py             # Append-only, hash-chained committee decisions
│   ├── ledger.py                # Shared hash-chained file
│   ├── control.py               # The Control: blocking gate for committee texts
│   ├── sourced.py               # Sourced text: references and formats
│   ├── analyst.py               # The Analyst: templates, caps, journal of calls
│   ├── consent.py               # Consent register of the Analyst
│   ├── providers.py             # Model provider interface and Anthropic adapter
│   ├── overview_summary.py      # Overview headline as sourced text
│   └── export.py                # run_output.json for the interface (reads results, adds no logic)
└── tests/                       # Rule, data-quality, governance, CLI, export, end-to-end, frontend parity
```

## Developer commands

| Command | What it does |
| --- | --- |
| `make install` | Install project plus developer tools |
| `make test` | Run unit, contract, end-to-end and (if Playwright is installed) frontend parity tests |
| `make hooks` | Refuse any push unless `make check` passes (pre-push hook). Refused too when the folder has changes not committed (new files included), or when a commit pushed is not the folder's HEAD (`git push origin main` while on another branch): both would test something other than what is pushed. A push that only deletes remote refs (`git push origin --delete …`) sends no code and passes without the check. Interpreter: `CIO_PY` when set; otherwise `.venv/bin/python` when `.venv` exists; otherwise `python3`. It must have pytest (`uv pip install --python .venv/bin/python -e ".[dev,ui-test]"`), or the push is refused with the reason |
| `make install-ui-test` | Optional: Playwright + Chromium for the frontend parity tests |
| `make e2e` | Only the integration chain: engine → export → contract → interface |
| `make lint` | Run Ruff static lint checks |
| `make audit` | Check dependency advisories with pip-audit (network required) |
| `make check` | All quality checks: pytest, ruff and pip-audit (network required) |
| `make check-data` | Validate the sample data without a briefing |
| `make run` | Draft, audit evidence, `run_output.json` and validation report (fails if verification is blocked) |
| `cio-control backup` / `restore ARCHIVE [--force]` / `verify` | Back up the workspace, put an archive back, check every chain (see [Back up your reviews](#back-up-your-reviews)) |
| `make frontend` | Re-run the engine and rebuild `frontend/index.html` around that run |
| `make public-demo` | Re-run the engine and build the public demo in `dist/demo/` (see Demo hosting); deploys nothing |
| `make examples` | Regenerate `contract/examples/` from real engine runs |

CI checks supported Python versions, runs the engine and the contract validator on the sample data, rebuilds the interface, runs all tests including browser parity, lint and dependency advisories on pushes and pull requests. Passing CI proves only those checks passed, **not** institutional compliance or production suitability.

## Demo hosting

The public demo is a separate build: `make public-demo` (or `python scripts/build_demo.py` after `make run`) writes `dist/demo/index.html`, its three fonts with their licences, and `vercel.json`. `frontend/index.html`, the local tool, is not part of it.

- **What it shows:** one fictitious review already open (the synthetic sample, "Illustrative Investment Office (synthetic)"): overview, findings register, policy and limits, committee briefing, data checks, in English and French. A band on every screen says "Demo · fictitious data" / "Démo · données fictives" and links to this README.
- **What is off, with a note on screen:** opening a file, starting a new review, the Analyst, recording decisions (nothing is recorded, not even in the page's memory). Each note says "For your data, install CIO Control locally" and links here.
- **No request:** no server, no `/api`, no other host, no tracker, no external font. The content policy has `connect-src 'none'`; `tests/test_public_demo.py` fails if the page calls anything but its own page and fonts.
- **Refused data:** the build refuses a run that is not cleared by the contract or does not come from a synthetic data set (`dataset_type: synthetic_demo` in `meta.json`), so client data cannot end up in the demo.
- **Vercel:** deploy the folder `dist/demo` as the project root (`vercel deploy dist/demo`); `vercel.json` sends the headers of the local server: content policy with the script's hash and `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `X-Content-Type-Options: nosniff`.
- **GitHub Pages:** `.github/workflows/pages.yml` builds the demo and publishes `dist/demo` **only when run manually** (Actions → Pages → Run workflow), after Pages is enabled (Settings → Pages → Source: GitHub Actions). Pages sends no custom header: the content policy is in a meta tag, which cannot carry `frame-ancestors`, so the page hides itself when shown in a frame. Nothing is deployed on push.
- **The guide link** points to `https://github.com/mae2014/cio-portfolio-briefing-agent#readme` (`--readme` to change it); visitors can open it only if that repository is public.

## Boundaries and roadmap

Read [architecture](docs/ARCHITECTURE.md), [governance](docs/GOVERNANCE.md) and [data contract](docs/data-contract.md). Before any real institutional deployment, add authenticated data connectors, instrument-level holdings and FX treatment, reconciliation, user identity, independent approvers, immutable evidence retention, key management, threat modeling, controlled distribution and approved investment-performance methodology.

For investment offices working across African markets, multi-currency valuation, intermittent source delivery and inconsistent identifiers are especially relevant integration research areas — **not currently implemented features**.

## Authorship and AI assistance

- **v0.1.0** (first commit): original reference implementation by Maé Mpah, imported unchanged.
- **v0.2.x**: integration of the CIO Control interface, the run-output contract, the liquidity stress module and the test suite, implemented with Claude (Anthropic) as an AI coding assistant, under the direction of Maé Mpah: requirements, financial and governance constraints (fail closed, no fabricated results, local-only processing, human approval outside the tool), acceptance criteria and independent reviews.
- **v1.0.0-rc3**: receipts of the decision register (shown after each decision, printed on the committee note, checked with `verify --expect` and in Data checks).
- **v1.0.0-rc1**: first release candidate of v1.0, a local tool for one institution and one user; its limits and the conditions before any hosting are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#v10-scope-thirteen-dimensions).
- Commits keep their real authorship; AI-assisted commits carry a `Co-Authored-By` trailer.

## License

MIT © 2026 Maé Mpah. See [LICENSE](LICENSE). The embedded fonts keep their own licence, the SIL Open Font License 1.1 (see [frontend/fonts](frontend/fonts/README.md)). Contributions are welcome via pull requests that include tests and update the documentation for changed assumptions.
