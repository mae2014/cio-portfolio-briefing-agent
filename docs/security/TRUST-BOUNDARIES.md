# Trust boundaries — CIO Control (16 Dec 2026)

## 1. Network checks are not authentication

The server answers only on `127.0.0.1`. It checks the `Host` header (against DNS rebinding) and the `Origin` header
(against other web sites). It accepts only `application/json` POST bodies.

Those controls decide **which web pages** a browser lets talk to the server. They do **not** decide **which program or
person** is talking. Any process on the machine, of any OS user, can open a TCP connection to 127.0.0.1 and send a
correct `Host` and no `Origin`; `test_local_api_requires_a_credential` shows this.

Today there is **no authentication** (SEC-001) and **no authorisation**: every caller can do everything.

## 2. Parties and boundaries

| Party | Trusted for | Not trusted for | Boundary control today | Gap |
| --- | --- | --- | --- | --- |
| **Browser tab** opened by the server | showing the page; sending the user's input | nothing beyond its own origin | same-origin page; CSP with script hash; `frame-ancestors 'none'` | it holds no credential (SEC-001) |
| **Local server** (`cio-control`, the user's OS account) | validating input fail-closed; computing; writing the workspace and journals | — (it is the trusted computing base of the product) | input schemas, size caps, exact arithmetic, chained registers | timeouts (SEC-004), nested JSON (SEC-005), atomic save (SEC-003) |
| **OS user running CIO Control** | owning the workspace and its files | — | file ownership | files readable by others (SEC-002) |
| **Other OS users** on the same machine | nothing | reading or writing the workspace; calling the API | none at the API (SEC-001); file modes 0644 (SEC-002) | SEC-001, SEC-002 |
| **Other local processes of the same user** | nothing | — | **none possible inside the product** (LIM-01): they share the user's rights | customer endpoint controls |
| **Workspace storage** (disk, backup media, synced folders) | durable storage | confidentiality (anyone reading the medium reads plaintext) | hash chains detect tampering of middle lines; receipts detect the last lines | SEC-007 (plaintext); SEC-003 (partial saves) |
| **External AI provider** (optional Analyst) | answering with template choices | client data beyond the consented fields; instructions; figures | off by default; recorded consent per provider, model and field list; the Control gate; call caps; key from the environment only | provider retention is the customer's agreement (CUST-07) |
| **Software distribution** (GitHub, PyPI, CI) | source and dependencies | integrity without verification | secret scanning, push protection, Dependabot, pip-audit, local pre-push gate | SEC-009, SEC-010, SEC-011, SEC-012 |

## 3. Limits against compromised endpoints and privileged attackers

A local application cannot defend itself against an attacker who already controls the account it runs under, or the
machine (LIM-01). Such an attacker can:
- read the workspace, the decrypted data and any key held in memory or in the user's keychain session;
- change files and journals, then recompute hashes;
- read the API token of SEC-001 from the user's process or browser;
- record keystrokes, or drive the browser.

What the product can still give against that attacker is **evidence, not prevention**:
- chained registers with receipts kept **outside** the machine (CUST-04);
- after SEC-008, signatures by keys held in hardware or in the OS keychain. These raise the cost of forging a decision,
  but they cannot stop the use of an unlocked key.

What it must state to the customer is the list of controls that only the customer can provide:
- endpoint protection and patching;
- a dedicated user account;
- full-disk encryption;
- control of administrators;
- secure storage of backups and receipts.

Every security claim in `docs/security/` is bounded by this paragraph.
