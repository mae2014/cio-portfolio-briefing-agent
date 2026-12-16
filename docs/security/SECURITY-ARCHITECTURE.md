# Security architecture — current state and proposed target (15 Dec 2026)

Principles kept: local-first; no Systelia server, account, telemetry or client-data collection; human decision authority;
deterministic and exact financial computation; optional AI off by default; established cryptographic libraries only.

## 1. Current architecture (as built, `main` at `69581bb`)

| Layer | Mechanism | Verified by |
| --- | --- | --- |
| Network exposure | HTTP server bound to `127.0.0.1` only; Host allow-list; Origin check; JSON-only POST; CSP by script hash; frame, sniffing and referrer headers | `test_local_only.py`, `test_server.py`, `test_security_baseline.py` |
| Identity | none: names are free text marked *self-declared* | probe 1, 12 |
| Integrity of records | per-file SHA-256 hash chains; decisions anchor the Control and Analyst journals; 12-hex receipts verifiable by CLI and screen | `test_decisions.py`, `test_anchors.py`, `test_receipt*.py` |
| Financial integrity | fail-closed input validation; exact decimal classification; contract 2.2 with exact replay in two independent validators (Python, browser) | LIQ-001R evidence; `test_liq001_reconciled.py` |
| Storage | plain files in `workspace/`; journals 0600 with fsync; other files follow the umask; review save not atomic | probes 4, 5, 6 |
| Backup | ZIP + SHA-256 manifest; verified, all-or-nothing restore; symlinks refused | `test_backup.py` |
| AI | opt-in Analyst; recorded consent bound to provider, model and fields; template-only output through the Control gate | `test_analyst*.py`, `test_control*.py` |
| Secrets | provider key read from the environment at call time; never stored or logged | `test_providers.py`, probe 11 |
| Supply chain | pre-push `make check` (tests, Ruff, pip-audit); CI on 3.11/3.12 and installed package on 3 OS; secret scanning + push protection; Dependabot; ruleset forbids deleting or force-pushing `main` | GitHub API, CI runs |

## 2. Target architecture (proposal for review; nothing below is implemented)

### 2.1 Local API credential (SR-01, P0, no migration)
- At start-up the server draws 32 random bytes (`secrets.token_urlsafe`), keeps them in memory only, and opens the
  browser on `http://127.0.0.1:<port>/#k=<token>`; the page moves the token to `sessionStorage` and removes it from the
  address bar.
- Every `/api/*` call must carry `Authorization: Bearer <token>`, compared with `hmac.compare_digest`. Missing or wrong
  → 401, nothing done. CLI commands do not use HTTP and are unaffected.
- Effect: closes B2 for **other** processes and users; a process running as the same user can still read the workspace
  files directly (T-19, customer-managed).
- Recovery: none needed; a restart issues a new token.

### 2.2 Private files and atomic review save (SR-02, SR-06, P0, no migration)
- Create `workspace/` 0700 and every file 0600 (POSIX); at start-up, report (not silently change) looser modes on
  existing files. Windows: document NTFS inheritance from the user profile; no ACL rewrite.
- Save a review into `reviews/.incoming-<id>/`, fsync each file and the folder, then `os.replace` to `reviews/<id>/`;
  `list_reviews` ignores dot-folders; start-up reports leftovers without deleting them.

### 2.3 Request hardening (SR-03..05, P1)
- `Handler.timeout = 30`; a bounded thread pool or semaphore for concurrent requests.
- `RecursionError` → 400 on every JSON route.
- Restore: refuse when the manifest's total exceeds a cap (default 2 GiB, configurable) or free disk space; stop
  extraction at the declared size (already done per file).

### 2.4 Reviewer identity and decision signatures (SR-10, P1 — architecture decision required first)
- Each reviewer holds an Ed25519 key pair generated locally (`cryptography` library), private key in the OS keychain
  (macOS Keychain, Windows DPAPI/Credential Manager, Secret Service on Linux) via a maintained library.
- A decision line carries the signer's public-key fingerprint and a signature over the canonical line; a reviewer list
  (public keys, roles, validity dates, revocations) is itself an append-only, chained, signed register.
- Roles: proposer, approver, observer; an approver cannot approve an item they proposed (maker-checker).
- Migration: existing registers stay valid as *self-declared* history; signing starts at a dated register line; the
  receipt format is unchanged.
- Key loss: a lost key is revoked by another approver; past signatures remain verifiable with the public key. Needs an
  explicit owner decision on who administers the reviewer register.

### 2.5 Encryption at rest (SR-12, P1 — architecture decision required first)
- Option A (recommended first step): encrypted backups only, AES-256-GCM via `cryptography`, key derived from a
  passphrase with scrypt or Argon2id, or held in the OS keychain; the manifest stays inside the encrypted envelope.
- Option B: encrypted workspace files with a per-workspace data key wrapped by an OS-keychain key.
- Both need a documented recovery procedure: a lost passphrase or keychain means permanent loss of the encrypted data.
  Until decided, full-disk encryption is a stated customer requirement (CUST-01).

### 2.6 Supply chain (SR-07..09, P1)
- Pin GitHub Actions by commit SHA; hash-locked `requirements.lock` for CI and release builds.
- CodeQL (or Bandit) in CI; CycloneDX SBOM per release.
- Signed tags; GitHub artifact attestations (build provenance) for the wheel and sdist; SHA-256 checksums published.
- Ruleset: require CI status checks and pull requests on `main`.
