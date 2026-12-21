# Data classification and data flows — CIO Control (15 Dec 2026)

## 1. Classification

| Class | Meaning | Examples in CIO Control |
| --- | --- | --- |
| **Client confidential** | A customer's portfolio information; disclosure harms the customer | the five CSV files, `run_output.json`, `briefing.md`, `settings.json` (institution, floor), backups |
| **Integrity-critical** | Its alteration changes a committee record | `decisions.jsonl`, `controls.jsonl`, `analyst_calls.jsonl`, `analyst_consent.jsonl`, audit records, receipts |
| **Secret** | Grants access to a third-party service | the model provider key (`ANTHROPIC_API_KEY`) |
| **Operational** | Needed to run and support the product; no client content by design | `logs/cio-control.log` (event codes, routes, class names, `file.py:line`) |
| **Public** | Published deliberately | source code, synthetic sample data, the GitHub Pages demo |

Systelia holds **no** client confidential, integrity-critical or secret data: there is no Systelia server, account or
telemetry. Every class except Public stays on the customer's machine unless the customer moves it.

## 2. Flows

| # | From → to | Data | Class | Channel | Protection today | Gap |
| --- | --- | --- | --- | --- | --- | --- |
| F1 | User → browser tab | CSV files, settings | Client confidential | local file pick | in memory of the tab | — |
| F2 | Browser → local server | settings + 5 CSV (≤ 30 MB) | Client confidential | HTTP on 127.0.0.1 (no TLS: loopback) | Host/Origin checks, JSON only, size caps | any local process can also post (R-01) |
| F3 | Server → temporary folder → engine | same | Client confidential | `tempfile.TemporaryDirectory` | removed after the run | mode follows the OS temp defaults |
| F4 | Server → workspace | review folder | Client confidential | file write | none beyond the umask; not atomic | R-06, R-13 |
| F5 | Browser → server → workspace | decisions, comments, self-declared names | Integrity-critical | HTTP, append | hash chain, 0600, `O_NOFOLLOW`, fsync, anchors | identity (R-01) |
| F6 | Workspace → archive | every file (log excepted) | Client confidential | ZIP + manifest | SHA-256 per file; symlinks refused | plaintext (R-07); archive 0644 |
| F7 | Archive → workspace | restore | Client confidential | ZIP | manifest, fingerprints, path allow-list, atomic swap | total size cap (R-12) |
| F8 | Server → model provider (opt-in) | run figures, dates, statuses listed on the consent screen; fixed instructions and templates | Client confidential (minimised: no file text, no names) | HTTPS by the provider SDK | consent per provider/model/field list; caps; no CSV, no institution, no names | provider retention is a customer agreement (CUST-07) |
| F9 | Provider → server → screen | chosen template sentences | — | HTTPS | Control gate (figures by reference, advice and approval words refused) | word list is a floor |
| F10 | Server → log | event codes | Operational | file, rotated | closed schema; never a message or value | — |
| F11 | Receipt → outside the machine | `<review>=<12 hex>` | Integrity-critical (no client content) | copied by the user | — | depends on the customer (CUST-04) |
| F12 | GitHub → user machine | source, dependencies (PyPI) | Public | HTTPS | secret scanning, Dependabot, pip-audit | no signatures, SBOM or hash lock (R-15, R-16) |

## 3. Retention and deletion

The product deletes nothing: reviews, registers and backups stay until the customer removes them. That is deliberate for
evidence, but no retention tooling exists (CUST-06). A retention policy and a verified deletion procedure (including
backups) are on the roadmap only as documentation for now.
