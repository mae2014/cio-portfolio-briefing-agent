# Threat model — CIO Control 1.0.0rc3 (`main` at `69581bb`, 15 Dec 2026)

Method: STRIDE over the components and trust boundaries actually present in the code. Every "observed" statement was
checked against the code or by a probe (`SECURITY-VALIDATION.md`). Threat IDs (T-xx) are used by the risk register and
the control matrix.

## 1. What is protected

| Asset | Where | Classification (`DATA-FLOW.md`) |
| --- | --- | --- |
| Client positions, cash flows, manager notes, compliance items | `workspace/reviews/<run>/inputs/*.csv`, `run_output.json`, `briefing.md` | Confidential (client) |
| Committee decisions and comments | `workspace/reviews/<run>/decisions.jsonl` | Confidential, integrity-critical |
| Control and Analyst journals, consent register | `controls.jsonl`, `analyst_calls.jsonl`, `analyst_consent.jsonl` | Integrity-critical |
| Backups | `backups/*.zip` | Confidential (client) |
| Provider API key (optional Analyst) | environment of the server process only | Secret |
| Financial correctness of findings | engine, contract, validators | Integrity-critical |
| Source code and releases | GitHub `mae2014/cio-portfolio-briefing-agent` (public) | Public; integrity-critical |

## 2. Components and trust boundaries

```
  [Browser tab]  --HTTP 127.0.0.1:8765-->  [cio-control server, one OS user]  -->  [workspace folder on disk]
        ^                                        |            |                         |
        | same-origin only (Host/Origin/CSP)     |            +--> engine (in-process) --+--> backups/*.zip
  [Other local processes] --HTTP (no credential)-+            |
                                                              +--opt-in, per click--> [Model provider API] (Analyst)
  [CLI: cio-briefing, cio-control backup/restore/verify] ---------------------------> workspace, archives
  [GitHub: source, CI, Pages demo]  --> [pip install / Download ZIP on the user's machine]
```

| Boundary | Crossing | Present control |
| --- | --- | --- |
| B1 Web origin → local server | browser pages of other sites | Host allow-list (DNS rebinding), Origin check, JSON-only POST, CSP with script hash, `X-Frame-Options: DENY`, `nosniff`, `no-referrer` |
| B2 Local process → local server | any program of any user able to reach 127.0.0.1 | **none** (no token, no session) |
| B3 Server → disk | files written under the workspace | journals 0600 + `O_NOFOLLOW` + `fsync`; **reviews written with the process umask, non-atomically** |
| B4 Files → engine | CSV, YAML, JSON from the user | strict schema, size caps (5 MB per CSV, 30 MB body), fail-closed validation, exact amounts (LIQ-002) |
| B5 Archive → workspace | `restore` of a ZIP | manifest, per-file SHA-256 and size, path allow-list, symlink refusal, atomic swap; **no total size cap** |
| B6 Server → model provider | Analyst calls | off by default, recorded consent per provider/model/field list, fixed sentence templates, Control gate, call caps, key from environment only |
| B7 Repository → user machine | install, update | GitHub secret scanning + push protection, Dependabot, CI; **no signed artifacts, no SBOM, actions pinned by tag** |

## 3. Threats (STRIDE)

| ID | STRIDE | Threat | Boundary | Observed today | Risk ID |
| --- | --- | --- | --- | --- | --- |
| T-01 | Spoofing | A local process records or replaces a committee decision under any name | B2 | Confirmed (probe 1, 12): 201, `authorStatus: SELF_DECLARED` | R-01 |
| T-02 | Spoofing | A web page drives the local API (CSRF, DNS rebinding) | B1 | Refused (probe 2): 403 / 403 / 415 | R-02 |
| T-03 | Tampering | A person with folder access edits or truncates a decision register | B3 | Middle lines detected by the hash chain; the last line and truncation only against a receipt kept elsewhere (documented, tested) | R-03 |
| T-04 | Tampering | Forged figures in a run output presented as genuine | B4 | Exact replay rejects any inconsistency (LIQ-001R); a fully coherent forgery is an input change, covered only by re-running from saved inputs | R-04 |
| T-05 | Tampering | Wrong amount through a lossy number conversion | B4 | Closed on `fix/liq-002` (CSV, YAML, HTTP, browser); open on `main` until merged | R-05 |
| T-06 | Repudiation | A reviewer denies a decision | B2 | Names are self-declared; no signature | R-01 |
| T-07 | Information disclosure | Another OS user or a backup reader reads client data | B3, B5 | Confirmed (probe 4, 5): 0644/0755 under a default umask; workspace and backups in plaintext | R-06, R-07 |
| T-08 | Information disclosure | Client data sent to a model provider without authority | B6 | Off by default; consent recorded and bound to fields; tests in `test_analyst*.py`, `test_providers.py` | R-08 |
| T-09 | Information disclosure | Key, amounts or names written to logs | B3 | Closed log schema; probe 11: key never persisted | R-09 |
| T-10 | Denial of service | A connection that never completes its request holds a thread indefinitely | B2 | Confirmed (probe 7): `Handler.timeout = None` | R-10 |
| T-11 | Denial of service | Deeply nested JSON crashes the request handler | B2 | Confirmed (probe 8): HTTP 500 (`RecursionError` not handled); nothing saved | R-11 |
| T-12 | Denial of service | Decompression bomb at restore fills the disk | B5 | Confirmed (probe 9): 64 MiB written from a 64 KiB archive; no total cap | R-12 |
| T-13 | Tampering / availability | Crash while saving a review leaves a partial review listed as saved | B3 | Confirmed (probe 6): only `run_output.json` left; listed as a review | R-13 |
| T-14 | Elevation | Path traversal or symlink to write or read outside the workspace | B2, B3, B5 | Refused (probes 3, 10; restore tests) | R-14 |
| T-15 | Tampering | Compromised dependency or CI action | B7 | Dependabot and pip-audit; actions pinned by tag, dependencies by range, no lockfile with hashes | R-15 |
| T-16 | Tampering | Altered release artifact | B7 | No signed tags or artifacts, no provenance attestation | R-16 |
| T-17 | Tampering | Prompt injection through client text reaching the model | B6 | Free text of client files is never sent; the model only picks template sentences; the Control gate refuses advice and figures | R-08 |
| T-18 | Elevation | Malicious YAML (object construction) | B4 | `yaml.safe_load` and `SafeLoader` only | R-14 |
| T-19 | Information disclosure | A privileged local attacker (admin, malware as the same user) | all | Out of the product's reach; must be stated as a customer-managed limit | R-17 |

## 4. Assumptions and out of scope

- The machine and the OS account running CIO Control are under the customer's control. A process running as the same
  user can read the workspace whatever the product does (T-19); file-mode hardening protects against **other** users.
- No server of Systelia receives client data; there is no telemetry. The GitHub Pages demo holds synthetic data only.
- Physical security, disk encryption (FileVault, BitLocker), OS patching and account management are customer controls.
