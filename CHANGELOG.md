# Changelog

All notable changes to this project. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [SemVer](https://semver.org/).

## [Unreleased]

### Security (branch `sec/b2-c1`; not released)
- SEC-B2 activated (owner decisions B-D1 to B-D6): reviewers sign decisions with their own key in their own OS keychain,
  through signed envelopes (`cio-control signing`). Each envelope has an expiry, a nonce, and a binding to the exact
  line, review and reviewer-register state. Enrolment needs proof of key possession, and shared OS accounts are refused.
  The switch is one way, after a backup. After it, self-declared decisions are refused.
- SEC-C stage 1: opt-in encrypted backups (`cio-control encryption`). AES-256-GCM in 1 MiB chunks, data keys wrapped by a
  keychain key, and a recovery code held by the institution. Recovery drill and rotation included. If the key is
  unavailable, no backup is written, and no plaintext copy is written instead. The live workspace is not encrypted
  (stage 2 is not authorised).
- New optional extra `[secure]`: `cryptography` and `keyring`, hash-locked. Insecure key stores are refused by name.
- Corrections after the independent review: a reviewer-register line dated before a written decision is refused (it
  used to break that review's register for good), and a signed decision holds the register's lock until written (F-01).
  `new-code` now also replaces the workspace key, so an exposed code opens no later archive (F-02).
- Found by CI on Windows and macOS: re-wrapping an archive failed on Windows (file replaced while open), and the real
  keychain was refused when `keyring` chained several stores. Both corrected; only the chain's first store is used, and
  only if it is an accepted OS keychain.
- Lot A-S1 (owner decisions of 22 Dec 2026): a signed decision now covers the exact saved review and the item decided;
  any later change to `run_output.json` voids the review's signed decisions, and the signer reads the item and checks it
  before signing (F-04). Distinct OS accounts are reported as declared separation (`DECLARED_SEPARATE`), not enforced
  (F-07). A key store is accepted by class identity, not by name (F-09).
- Lot A-S2: a signed workspace stays signed when its reviewer register is deleted or replaced, and refuses
  self-declared lines from GENESIS on (F-05); a missing encryption marker stops backups instead of turning them plain,
  `cio-control encryption repair-marker` restores it, and a restore keeps the encryption marker, the signed state and the
  newer reviewer register (F-06); a revocation seals each review's decision register, so a stolen key's later lines are
  refused whatever date they give (F-03, with limits stated in the implementation record).
- Before release: independent cryptographic review, and recovery tests on every platform.

### Security
- Reviewer identity, roles and separation of duties (Package B2; SEC-008) are prepared in `cio_agent.reviewers` and
  **not active**: nothing calls the module, no format and no dependency changes. Decisions stay SELF_DECLARED until the
  owner authorises the upgrade (`docs/security/SEC-B2-IDENTITY.md`). The encryption design is submitted for approval
  (`docs/security/SEC-C-ENCRYPTION-ARCHITECTURE.md`); none of it is implemented.
- Two defects found by CodeQL are fixed (`docs/security/SAST-TRIAGE.md`). A crafted run file could put markup, and
  from disk a script, in the cash chart's tooltip through its currency. A link to a name every object inherits
  (`#constructor`) broke the view. No visible change otherwise; `tests/test_security_page_input.py` tries every text field.
- Local API sessions (Package B1; SEC-001). Binding to 127.0.0.1 and the Host and Origin checks are not
  authentication; every `/api/` route now needs a session, and `test_local_api_requires_a_credential` lost its
  strict-xfail marker.
  - `cio-control serve` opens a one-time link (`/#c=…`, 128-bit code, 2 minutes, spent on first use). The page
    exchanges it for a session token kept in that tab only and sent as `X-CIO-Session`.
  - The server ends a session after 30 minutes without use or 12 hours in all, when it is ended
    (`cio-control end-sessions`), and at every restart (the token key exists only in memory).
  - `cio-control open` prints and opens a new link for the running workspace. It finds the server through
    `.server/control.json`, private to the OS user and never archived.
  - Without a session the page shows a notice and calls nothing else. The bundled sample run is byte-identical.
  - The time limits count the hours the computer sleeps (`time.monotonic` does not on macOS and Linux: a laptop
    closed overnight would have come back with its session still live).
  - A new link opened in a tab that already shows CIO Control renews that tab's session; a spent link changes nothing.
  - Tests reach the server through a real session (`tests/live_session.py`); refusals are tested without one.
- Runtime and persistence hardening (Package A; SEC-002 to SEC-006). Five strict-xfail weaknesses now pass and lost
  their markers; the credential and encryption weaknesses (SEC-001, SEC-007) are unchanged and still xfail.
  - `safeio`: one module for every workspace read, write and append. Files 0600 and folders 0700 from creation,
    whatever the umask; Windows ACL limited to the user, SYSTEM and Administrators; links and reparse points inside
    the workspace refused; `cio-control verify --fix-permissions` (reports each change, stays inside the workspace).
  - A review is published all or nothing: unique staging folder, fsync (F_FULLFSYNC on macOS), rename under a lock,
    never over an existing folder. Incomplete saves are reported by `verify` and at start-up, never deleted.
  - HTTP: idle timeout 30 s, header deadline 4 s, body deadline 120 s (408), 32 connections at once (503 beyond).
    Processing time is not limited.
  - One JSON parser for every route: duplicate keys, NaN/Infinity, overflow and nesting deeper than 64 are refused
    with 400; amounts stay `Decimal` exactly as written (LIQ-002).
  - Restore: limits checked before anything is written (2 GiB, `--max-size`; 200:1; free space + 10 %); entry sizes
    checked against the archive headers; case, Unicode and file/folder collisions and Windows reserved names refused;
    extraction into a private staging folder. Backup archives are 0600.
  - CI runs the security tests against the installed package on Ubuntu, macOS and Windows.
- Trusted supply chain, first part (Package D1-D3; SEC-009). Nothing is published and no repository setting changes.
  - Every GitHub Action is pinned to a full commit SHA (signed commit, verified), the tag kept as a comment;
    Dependabot proposes updates of the pins and of Python packages as ordinary pull requests.
  - `requirements.lock`: universal, hash-locked (`uv pip compile --universal --generate-hashes`, Python 3.11+, every
    platform). CI installs with `--require-hashes` and audits the lock with `pip-audit`.
  - Static analysis: Bandit in `make check` and CI (medium or high fails); CodeQL for Python and JavaScript. Findings
    are triaged in `docs/security/SAST-TRIAGE.md`, none suppressed in code. The one medium finding (a fixed `/tmp`
    path in the demo recorder) is fixed.
  - `tests/test_supply_chain.py`: pins, hashes and the gate are checked on every run.
- Security foundation (baseline of 15 Dec 2026, documentation and tests only; no behaviour change):
  - `SECURITY.md`: vulnerability disclosure and known limitations;
  - `docs/security/`: threat model, risk register, SOC 2 control matrix (five Trust Services Criteria), data flows,
    security architecture with the proposed target, roadmap, validation results and SOC 2 readiness statement.
    CIO Control is not SOC 2 compliant or attested.
  - `tests/test_security_baseline.py`: 8 passing protection tests. Seven confirmed weaknesses are recorded as strict xfail
    tests: the local API has no credential; files follow the umask; a review save is not atomic; there is no request
    timeout; nested JSON returns 500; restore has no total size cap; data at rest is not encrypted. Each one passes the
    day its fix lands.
  - `docs/security/SECURITY-FINDINGS.md`: a versioned register of findings SEC-001 to SEC-012, with observations and
    accepted limitations.
  - `TRUST-BOUNDARIES.md`: what each party is trusted for, and the limits against compromised endpoints.
  - `REMEDIATION-ARCHITECTURE.md`: designs for SEC-001 to SEC-007, separating hardening from migration.
  - `tests/test_security_concurrency.py`: 4 concurrency protection tests (simultaneous decisions, two server processes,
    simultaneous runs, backup during writes).

### Fixed
- LIQ-002 / GAP-09: an amount that a float cannot carry exactly was silently replaced by a neighbouring value before any
  check (pandas above 15 significant digits; YAML and JSON parsing of the cash floor; the setup form's unit multiplication,
  2.007 million becoming 2007000.0000000002). Every monetary boundary now keeps the written decimal or refuses the input by
  name: CSV amounts, `monitoring.liquidity_floor` in YAML, `liquidity_floor` of `/api/run` (read with exact decimals) and the
  browser's units, applied to the written digits and undone the same way on reopening. A refused run saves nothing; the
  floor saved for reopening is the one the engine used. Contract 2.2 unchanged. Tests: `test_liq002_ingestion.py`,
  `test_liq002_boundaries.py`.
- LIQ-001 / GAP-01 (audit CIO-001B, FIN-002): cash already below the floor at the data cutoff raised no finding, and stress
  gave it a funding gap of 0, because only the dated forecast rows were compared with the floor. The floor now applies
  from the data cutoff (`rules.opening_position`, `docs/LIQ-001-SPEC.md`). Below it, the opening is:
  - a CONSTRAINT;
  - a Liquidity finding `LIQ-OPENING`;
  - the single liquidity decision for the committee;
  - the first point of every stress trajectory (lowest cash, first breach, funding gap).

  A later inflow does not erase the breach. The briefing's liquidity table opens with a row *Start, at the data cutoff*.
  The interface counts the opening in the lowest projected cash and in the cash-floor state.
- LIQ-001 / GAP-02 (FIN-004): binary floating point reported a balance ending exactly on the floor as below it (3 of the 17
  audited cases, for example 4,000,267.669999999 against 4,000,267.67). Liquidity amounts are now added, scaled and
  compared in exact decimal arithmetic, on the decimals written in the files. There is no tolerance and no rounding to
  cents: equality is OK, and one cent or 0.001 below is a CONSTRAINT. Exact for amounts of up to 15 significant digits;
  limits are stated in the specification.

### Changed
- Run-output contract 2.2.0 (additive):
  - block `liquidityOpening` (`asOf`, `cash`, `floor`, `status`, `shortfall`, `assetClass`), required from 2.2 (schema
    and both validators);
  - for a 2.2 file, C07, C14 and C15 replay the trajectory exactly (Python `decimal`, browser `BigInt`):
    - every exported liquidity figure must be the exact double the engine had to produce, so a contradiction of any
      size is rejected;
    - the opening cash must equal the market value of its cash sleeve;
    - the ±0.01 tolerances let a coherent falsification hide a 0.005 breach; they remain for 2.0/2.1 files only;
  - new rule C15 (the opening is the start of the forecast, and its status and shortfall agree with the floor);
  - from 2.2, C14 counts the opening point;
  - W02 also expects a finding for an opening breach;
  - 2.0 and 2.1 files are still accepted, with the new warning W07 ("the opening cash was not tested against the floor"),
    and the interface marks their cash figure "opening not checked": an older output is never read as having passed the
    opening check.

  Reference examples: the `liquidityOpening` block and the version added. In `zero_exceptions.json`, the *Capital calls
  +50%* scenario now has its lowest point at the opening (6,000,000 on 13 Nov 2026, instead of 6,050,000 on 17 Nov).
- Tests:
  - `tests/test_liquidity_opening.py`: reference cases R1–R13, the 17 audited threshold cases T01–T17, end to end,
    tampered exports;
  - new Python and JavaScript parity cases;
  - a browser test importing a run whose opening is below the floor;
  - `tests/test_liq001_reconciled.py` (LIQ-001R):
    - the independent threshold and opening cases of the second LIQ-001 package (T01–T17, O01–O05, `tests/liq001_cases.py`);
    - its sweep of 280 base and 191 stress trajectories, plus the same trajectories one cent and 0.001 below the floor;
    - the exact replay accepting every engine output and rejecting every falsification, in Python and in the browser;
  - `tests/test_decisions_api.py`: a corrupted Control or Analyst call journal answers 409 and records nothing (AUD-020,
    audit CIO-001B).
- Liquidity chart: the start point (the opening position) leads to the `LIQ-OPENING` finding when it is below the floor,
  like any dated point.

  Golden briefing `tests/golden/briefing_sample_no_stress.md`: one row added (the opening, 6.00, above the floor);
  nothing else changes.

## [1.0.0-rc3] — 2026-12-14

Third release candidate of v1.0 (package version `1.0.0rc3`; not tagged). It closes a gap found by an external check
of rc2: the last line of a decision register could be changed (*DEFER* into *APPROVE*), or its last lines removed,
without detection, even in a backup archive with its manifest recomputed, which restored without complaint.

### Added
- Register receipts (`src/cio_agent/receipt.py`): after each recorded decision the panel shows the first 12
  characters of the register's head fingerprint and the time of that decision, in English and French, with **Copy
  receipt** (`<review>=<fingerprint>`); the committee note prints it at its foot (*Register fingerprint: … at …* /
  *Empreinte du registre : … au …*), on screen and in the exported text.
- `cio-control verify --expect <review>=<fingerprint>` (repeatable) and `cio-control restore ARCHIVE --expect …`:
  each receipt is compared with the decision register of its review. A receipt holds if the head after some entry
  matches it (entries recorded since are counted); otherwise *Lines removed or rewritten after this receipt*, exit
  code 1, and restore writes nothing. The full 64-character fingerprint and capitals are accepted.
- Data checks → **Check a receipt**: the same comparison from the interface (`/api/integrity?expect=…`), in English
  and French; a mismatch is named even when every chain holds. Off in the public demo.
- Anchors: each decision now records the heads of its review's Control journal and of the Analyst call journal
  (`anchors`), and integrity checks that both journals still pass through them. A changed last line or removed final
  lines in either journal is caught (by the anchor alone, or by the receipt when the decisions were rewritten to
  re-anchor them), in the workspace and in an archive; `cio-control verify`, `serve` and `restore` report it. A
  decision is refused (409, nothing recorded) while either journal fails verification. Records written before rc3 have
  no anchors and stay valid. Tests: `tests/test_anchors.py`.
- Tests: `tests/test_receipt.py` (last line rewritten and last two lines removed, caught against the receipt in the
  workspace and in an archive with its manifest recomputed; later decisions accepted; malformed receipts; API) and
  `tests/test_receipt_ui.py` (receipt after each decision, note footer, Data checks EN/FR, phone width).

### Changed
- README, `docs/GOVERNANCE.md` and `docs/ARCHITECTURE.md` state what the chain proves and what it does not: any change
  to a line that another line already follows is detected; the last line and a truncation only against a receipt
  kept elsewhere (minutes, e-mail). The receipt covers the Control and Analyst call journals up to the last decision;
  what is recorded after it, and the consent register, are not covered: those limits are stated.
- `/api/reviews/<id>/decisions` returns the current `receipt`; `/api/integrity` and `check_workspace` return
  `receipts` (empty without `expect`).

## [1.0.0-rc2] — 2026-12-08

Second release candidate of v1.0 (package version `1.0.0rc2`; not tagged). Founder's decision, applied everywhere: no
account, no sign-in, no server that receives data; Systelia receives, stores and sees none of anyone's data.

### Added
- `cio-control backup`: a time-stamped zip of the workspace (reviews, settings, decision registers, Control and Analyst
  journals; not the error log) with `MANIFEST.json` (size and SHA-256 of every file), written in `backups/` beside the
  workspace or `--out`. `cio-control restore ARCHIVE`: checks the manifest, extracts into a temporary folder beside the
  workspace, checks every fingerprint and every chain, then replaces the workspace in one rename; refuses an altered
  archive, naming the file; never replaces a workspace that holds files without `--force`, and then keeps it aside
  as `workspace.before-restore-<time>` (`src/cio_agent/backup.py`, `tests/test_backup.py`).
- Integrity at start-up: `cio-control serve` verifies every chain (decision registers, Control journals, Analyst call
  and consent journals); a band on every screen, in English or French, names the review whose register was altered, and
  every other review opens as usual. `cio-control verify` does the same on the command line, with file and line, and
  exits with 1 on a failure (`src/cio_agent/integrity.py`, `frontend/src/integrity.js`, `/api/integrity`;
  `tests/test_integrity.py`, `tests/test_integrity_ui.py`).
- A local error log, `workspace/logs/cio-control.log`, rotated at five files of 1 MB: event codes, routes, status codes,
  exception class names and `file.py:line` frames only, each field with a closed shape, so no client file content,
  amount, institution or person's name, or key can be written (`src/cio_agent/errorlog.py`, `tests/test_errorlog.py`).
  An unexpected failure answers 500 without detail.
- `docs/INSTALL.md`: installation for a person who does not write code, macOS and Windows, step by step, in English and
  French, with troubleshooting (Python too old, port in use, and the rest).
- README: the demo link (<https://mae2014.github.io/cio-portfolio-briefing-agent/>) and "Systelia receives, stores and
  sees none of your data." / "Systelia ne reçoit, ne stocke et ne voit aucune de vos données." at the top; a section
  "Back up your reviews / Sauvegarder vos revues".
- Public demo, a build separate from the local tool: `scripts/build_demo.py` (`make public-demo`) writes
  `dist/demo/index.html`, its fonts and licences, and `vercel.json`. One fictitious review already open, in English and
  French, with a band "Demo · fictitious data" / "Démo · données fictives" on every screen. Opening a file, a new
  review, the Analyst and recording decisions are off, each with a note "For your data, install CIO Control locally"
  and a link to the README. No request to anybody (`connect-src 'none'`); the headers of the local server in
  `vercel.json`, the content policy in a meta tag for GitHub Pages, and the page hides itself inside a frame. The build
  refuses a run not cleared or not synthetic. Tests: `tests/test_public_demo.py` (EN/FR, 360 and 1440 px, served as
  Vercel and as GitHub Pages).
- The demo carries its tab icon inside the page (an SVG in a `data:` address, allowed by `img-src`): browsers no longer
  ask the host for `/favicon.ico`, which answered 404. Nothing is requested and the content policy is unchanged.

### Changed
- `cio-control serve` explains a port already in use (CIO Control already open, or choose `--port`) and exits with 2;
  it still opens the browser unless `--no-browser` (`tests/test_install.py`).
- Python 3.11 or later is required (`requires-python`), the versions CI tests; 3.10 was declared but never tested.
- GitHub Actions on Node 24: `actions/checkout@v7`, `actions/setup-python@v7`, `actions/upload-artifact@v7`,
  `actions/upload-pages-artifact@v5`, `actions/deploy-pages@v5` (no more "Node.js 20 is deprecated" warning;
  `tests/test_release_docs.py`).
- `docs/ARCHITECTURE.md`: the founder's decision; accounts, sign-in and hosting are excluded, not postponed; logs and
  recovery updated.
- `scripts/build_frontend.py`: the page is assembled by `assemble()`, shared with the demo build. `frontend/index.html`
  gains `const DEMO = null;` and the branches that the demo uses; the local tool behaves as before.
- The GitHub Pages workflow (manual) publishes the public demo instead of `frontend/index.html`, which opened on the
  empty setup screen.

### Fixed
- The pre-push hook refused `git push origin --delete …` when the folder held work not committed, and ran `make check` for it, though a deletion sends no code. A push whose refs are all deletions now passes at once; a push that also sends a commit is checked as before (`tests/test_hooks.py`).
- `tests/test_hooks.py` ran `git init` and `git commit` with the environment of the process that started it. Pushed from a linked worktree, the hook exports `GIT_DIR` to `make check`, so these calls reached the real repository: `core.bare` was set to true and a commit "start" landed on the branch being pushed. Every git call in these tests now runs without the parent's `GIT_*` variables; a regression test points `GIT_DIR` at another repository and checks it is left untouched.

## [1.0.0-rc1] — 2026-12-03

First release candidate of CIO Control v1.0: a local tool for one institution and one user (package version
`1.0.0rc1`, the PEP 440 spelling of 1.0.0-rc1; not tagged yet).

### Added
- `docs/ARCHITECTURE.md`, section "v1.0 scope: thirteen dimensions": for front-end, API, storage, authentication,
  hosting, cloud, CI/CD, security, rate limiting, cache and CDN, scaling, logs and recovery, what v1.0 does, what is
  outside v1.0 and the condition to meet before any hosting.

### Fixed
- A review is drawn once when it opens. The overview used to be drawn three times within a few milliseconds (then again when the decision register answered, then again when the Analyst state answered); each redraw replaced every row, which could leave a row just pointed at out of the page ("Element is not attached to the DOM" in `test_row_rises_and_its_bar_thickens_on_hover`). Both answers are now read before the first drawing (`openReview`, `frontend/src/setup.js`); tests in `tests/test_stable_render.py`.
- The pre-push hook called the system `python3` although the project's `.venv` existed (with only the `[llm]` extra), and failed without saying why. It now uses `CIO_PY` when set, otherwise `.venv/bin/python` when `.venv` exists, otherwise `python3`; the one chosen must import pytest, or the push is refused with the reason and the install command (no silent fallback). It also refuses to run when the folder has changes not committed, new files included: `make check` would test them instead of what is pushed (`tests/test_hooks.py`). It reads the refs pushed on its standard input and refuses when a commit sent is not HEAD (pushing another branch than the one checked out, a tag elsewhere), and says to `git checkout` it first; deleting a remote branch is not checked.

### Changed
- **Editorial standard** (`docs/EDITORIAL.md`): English and French catalogues for every visible text, language selector in the header, briefing written in the language of the review; Analyst sentences and Overview headline in both languages, checked by the Control in both. One formatter for amounts (1.50 bn XAF · 1,50 Md XAF), percentages, points, ranges and dates; ISO dates, UTC and offsets only in Details. One term per concept; limits said once (footer, briefing section “Scope and limits”, Analyst line). Texts from the files quoted in labelled fields.
- Amounts no longer carry the exact figure in brackets; a figure that would read like a limit it does not equal takes more decimals. The full amount is in Details and exports.
- Every date says what it is: “Committee · 28 Nov”, “Data cutoff · 25 Nov”, each from one field.
- The cash floor is the full amount by default; millions or billions can be chosen, and the converted value is shown next to the field (“= 1.50 bn XAF”). A floor below 0.1 % of the portfolio must be confirmed before the review starts.
- `make hooks`: a pre-push hook refuses any push unless `make check` passes.
- The guide opens by itself only right after the first review is created, at once and never over an open panel; reopening a review, the sample or a file never opens it (Help does). Its veil could catch a click made about a second after a saved review reopened.
- A cash floor above the whole portfolio is flagged and must be confirmed, like one below 0.1 %; the unit is chosen before the amount.
- Control: refuses "consider"/"envisager", "disposal"/"dispose", "divest"/"désinvestir", "sale"/"vente" and other pairs, so that each term has its equivalent in the other language (tests/test_control_symmetry.py); new category "false assurance" ("no action needed", "tout est conforme"…), applied when the run holds an open finding.
- Consent to the Analyst is asked again: the text shown before consenting changed.
- **Clarity** (`docs/CLARITY.md`): the overview answers "what is to be decided, and by when?" in two screen heights at 1440×900 (3,757 px before): the alert lists each decision requested with its due date and its action; three figures, each with one "state · action" line; allocation shows the class, its place in the range and its state (target and drift on hover and in the panel); liquidity shows the chart alone, its lowest point and first date below the floor written on it; findings and decision requests are one list, "To decide"; data checks, managers and the Analyst when off fold into one line each. Detail opens in a side panel (allocation, liquidity rows, stress table — which no longer cuts its last column). A state most rows share is said once above the list. Findings register: filters open from a *Filter* button. Policy: the concentration table only when a class is above the cap. New review: the drawing names only the slot waiting for the next file (the names overlapped). Briefing, run output and journals are unchanged.
- Only a compliant state (within range, above the cash floor, below the cap, passed, closed) is said once above a list. An alert state (breach, watch, below the floor, open, rated or not rated) stays on every row with its *View* button, even when every row shares it: on B_tensions the three classes in breach had lost their badge and button under "Unless stated: Breach". Checked with 100 %, 60 % and 0 % of rows in alert, in English and French, for allocation, liquidity and the register. The *View* button beside a breach is no longer cut by the allocation card, and in "To decide" the state badges and the action stay on one line from 900 px.
- Control: "Everything looks good.", "All is well." and their French pairs « Tout semble en ordre. », « Tout va bien. » are refused as false assurance when a finding is open, like « Rien à signaler. ».
- Motion serves attention only: the next decision is outlined and a recorded decision is lit once; the alert's slow light, the light following the pointer and the alert shrinking on scroll are removed.


### Added
- **Living interface**: key figures arrive one after another, policy bars fill and the current weight lands at its place, liquidity curves are drawn and a line follows the pointer, the zone below the floor pulses once. Three original drawings (files falling into place, files crossing the layers during a run, a block stacked and chained when a decision is recorded). Short directional page transitions. Only transform and opacity move, no displayed figure changes, everything stops with reduced motion; only the run drawing loops (the alert's slow light was removed with Clarity).
- `scripts/film.py` records the films of `docs/media/` (synthetic sample, neutral folder).
- **Analyst** (optional extra `[llm]`, off by default): weekly summary (150 words at most) and explanation of each finding. The model only chooses and orders controlled templates (`config/analyst.yaml`); every text goes through the Control before display. Consent per workspace, recorded and revocable; button only; caps per review and per day; journal of calls without client data. No free questions.
- `providers.py`: provider interface and Anthropic adapter. The key is read from `ANTHROPIC_API_KEY` on the server only.
- `control_text(..., journal_excerpts=False)`: verdicts journaled with codes and positions only.
- **Control** (`control.py`): a blocking gate for any text meant for the committee. Figures are cited as references to run fields (`{{pct:/policy/2/current}}`); hard-coded numbers and dates, unknown references, forbidden wording (EN/FR, `config/control.yaml`) and unusual characters are refused with the reason and position. No language model, no new dependency, not yet called by the interface.
- `controls.jsonl`: every verdict, append-only and hash-chained beside the review; if it cannot be written, nothing is displayed.
- `overview_summary.py`: the Overview headline as sourced text; tests show it passes the Control and equals the displayed text.
- **Committee decisions.** Approve, Reject, Defer or Escalate on each review item of a saved review, with self-declared author, server time and a comment (mandatory except to approve). Panel and history in the decision queue and in the exception detail; "x of y decided" on the Overview.
- `decisions.jsonl`: append-only, each line carries the SHA-256 of the previous one; a correction is a new line. Alterations are reported and stop recording. `run_output.json` and `briefing.md` are never modified. Removal of the last lines needs the fingerprint noted elsewhere (`?head=`).
- API: `GET` and `POST /api/reviews/<id>/decisions`, same local-only checks, 16 KB body limit.
- Local server security headers: Content-Security-Policy that allows only the page's own inline script (by SHA-256 hash), its fonts and same-origin calls; `frame-ancestors 'none'` and `X-Frame-Options: DENY`; no Python version in the `Server` header. External scan (benavlabs/vibe-check): 0 failed, 0 warnings, 15 passed.
- **Reviews are kept on the user's computer** (`workspace/reviews/<run id>/`: results, briefing, settings, input copies). The workspace reopens on the latest review, lists saved reviews in the left bar, and shows where they are stored. A new review is prefilled with the last institution and limits.
- The sample run is no longer offered in the workspace; it stays reachable only through `?sample` for documentation and tests.
- **Empty workspace for new users.** The interface now opens empty: describe the review, add the five files (column checks on add, downloadable templates), run. The sample becomes an option.
- **Local workspace server** `cio-control serve` (stdlib only): serves the interface and runs the real engine on the user's files; 127.0.0.1 only, foreign Host/Origin refused, nothing stored or logged, temporary folder deleted after each run.
- Engine: `--allow-client-data` opt-in for CONFIDENTIAL files declared `client_unverified`; the default still refuses non-synthetic data, and classification and dataset type must agree.
- Tests: API, security checks, and a browser test from empty workspace to drafted review (149 tests).
- First-visit guide: four steps with animated drawings driven by the run (what it is, where to look, why to trust it, who decides); keyboard, focus trap, reduced motion, mobile sheet. Reopen from the overview or the command palette.
- "Prepare the committee" path on the overview, ticked as each step is visited (per run, on this device).
- Liquidity chart: forecast, stress scenarios and floor on one axis, below-floor area shaded.
- docs/AUDIT.md: product audit and prioritised gaps.
- "How it works" page: an original, animated axonometric map of the pipeline (source data → validation gate → rules engine → decision layer). Every figure on it is read from the run output; parts are clickable; motion stops under prefers-reduced-motion.

### Changed
- **More present motion**: pages travel in the direction of the menu, cards arrive when reached (once), light follows the pointer on the alert, which steps back as it leaves; the page steps back behind a drawer. Figures are never animated; reduced motion and printing show everything at once.
- **Amounts**: from one billion, `1.50B XAF` (and `T` for trillions), with the exact amount in brackets when it differs; one rule for screen, briefing and Control. Amounts under one billion are unchanged.
- A figure never leaves its box, whatever its length.
- The next step of an allocation breach reads "Assess options. The system does not authorise any trade." Contract examples regenerated from real engine runs.
- The Analyst uses `claude-haiku-5-5`; consent is asked again.
- **Nothing is loaded from the internet.** Urbanist, Geist and Geist Mono (SIL OFL 1.1) are embedded; the page no longer contacts Google Fonts and the content policy allows no external host.
- **Motion and scroll.** The whole alert fits the first screen from 1024 px up; one short arrival sequence, then movement only answers gestures. Content passes under a translucent header, the alert condenses into a pill that brings back to it, the chart draws when reached, overlays open and close with motion, the browser's Back restores page, finding and place, choosing a finding shows it on narrow screens, wide tables show that they continue. Refreshing replays nothing. Reduced motion keeps every function.
- **Visual system.** Light studio canvas, white rounded cards, black pills, very large light figures, tick scales; one accent panel reserved for what requires attention. Fonts: Urbanist and Geist (with system fallbacks). Tests measure the contrast of every text on every screen, overflow from 390 to 1920 px, focus and the reserved accent. The liquidity readout no longer covers the chart, and small buttons are no longer stretched.
- **Plain screens.** Main screens show what serves a decision, in plain words; identifiers, states, fingerprints, sources and engine facts moved to a **Details** drawer, with "Runs and audit", "Technical checks" (the former Data quality page) and "How it works" behind it. A **Help** menu holds the guide. Sample data, failed checks and "figures not independently checked · Draft, not approved" stay visible everywhere.
- **Interactive liquidity chart**: value of every series and gap to the floor for each date (pointer or arrow keys), scenarios shown or hidden from the legend, points below the floor open their finding. No library, no interpolation, no animated text.
- The Control lets finding titles be cited (`/exceptions/*/title`); Analyst sentences use titles instead of identifiers.
- `make audit` and CI also check `requirements-llm.txt`.
- The hash chain of `decisions.jsonl` is now the shared module `ledger.py`; its format is unchanged.
- `make check` now runs pytest, ruff and pip-audit; the previous input-only check is `make check-data`.
- A saved review is never overwritten. The "Read-only" badge now reads "No execution".
- Browser tests no longer depend on web fonts being reachable.
- Allocation breaches now state the distance outside the permitted band first ("3.00 pp above max 22.00%"), then the drift vs target. Contract examples regenerated from real engine runs.
- Findings without an engine rating are labelled "Severity pending" instead of "Not rated": severity is a committee decision, not a missing value.
- Policy page: allocation and concentration tables use the full width (the Status column was clipped at 1440 px); the repeated "Asset-class concentration cap" label is removed from each row.
- The briefing and data-quality headers no longer repeat the sample-run badge twice.
- The ⌘K hint is hidden on touch devices.

## [0.2.1] — 2026-11-17

### Fixed
- Reopening no longer flashes the empty setup before the saved review: a neutral loading state is shown until the saved reviews are known.
- The whole frame could shift after a decision was recorded; finding titles were squeezed at 1280 px; reduced motion did not stop pseudo-elements.
- The briefing no longer says stress tests are "not provided" when the cash-flow stress of section 4 was computed; it now names what is missing (market or multi-asset portfolio stress). Same correction in the interface and README. Unchanged when no scenario is configured.
- GitHub Pages deploys only on manual trigger; nothing is published on push.

### Added
- README: authorship and AI-assistance section; note on the six browser tests skipped without Chromium.

## [0.2.0] — 2026-11-17

### Added
- **Liquidity stress** (`stress.py`): optional, configurable deterministic scenarios (outflow multiplier, inflow haircut) with lowest projected cash, first floor breach and funding gap, rendered in the briefing. Without a `stress` block the briefing is byte-identical to 0.1.0 (golden test).
- **Run export** (`export.py`, `cio-briefing --run-output`): `run_output.json` built only from engine results; refuses to export if recomputed findings differ from the audit record. A blocked run removes any previous export.
- **Contract 2.1** (`contract/`): JSON Schema, stdlib validator with 14 hard rules (C01–C14) and 6 warnings (W01–W06), separate exit codes for contract acceptance (1) and data-quality blocking (3), reference examples regenerated from real engine runs.
- **CIO Control** (`frontend/`): single-file interface for the export; contract rules in a pure module (`contract_rules.js`) shared with Node tests; import of other run outputs, local only.
- Tests: end-to-end chain, Python/JavaScript rule parity on 27 cases (4 references, 23 targeted mutations), headless-browser display parity, WCAG AA contrast of colour tokens. 25 → 134 tests.
- `make run | frontend | e2e | examples`, CI pipeline running engine → validator → build → all tests, GitHub Pages workflow (manual trigger).

### Changed
- `rules.collect_exceptions` and `briefing.decision_items` extracted from `cli.main` and `generate_briefing`, without behaviour change.
- Audit records now carry `rule_version` 0.2.0 (new stress rule).

## [0.1.0]

Initial reference implementation: validated inputs, manifest hashes, allocation, concentration, liquidity, compliance and manager rules, Markdown draft and audit evidence.
