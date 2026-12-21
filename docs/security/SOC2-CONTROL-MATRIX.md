# SOC 2 control matrix — CIO Control (baseline of 15 Dec 2026)

This is a readiness matrix written by the product team. It is not an attestation: no independent examination has taken
place, and nothing here states that CIO Control or Systelia is SOC 2 compliant.

**Statuses.** IMPLEMENTED AND TESTED · IMPLEMENTED BUT NOT FULLY VERIFIED · PARTIALLY IMPLEMENTED · NOT IMPLEMENTED ·
NOT APPLICABLE (with justification). A control is "tested" only when an automated test or a recorded probe exercises it;
documentation alone never counts.

**Findings.** The versioned findings register is `SECURITY-FINDINGS.md`. It maps each finding to these controls:
- SEC-001 → APP-02
- SEC-002 → APP-13
- SEC-003 → APP-11
- SEC-004, SEC-005, SEC-006 → APP-10
- SEC-007 → APP-14
- SEC-008 → APP-03, APP-04, APP-24
- SEC-009 → ORG-06, ORG-09
- SEC-010 → ORG-08
- SEC-011 → ORG-03
- SEC-012 → ORG-01

Remediation designs are in `REMEDIATION-ARCHITECTURE.md`; trust boundaries are in `TRUST-BOUNDARIES.md`.

**Party.** SYS-ORG: Systelia organisational control · APP: product control in CIO Control · CUST: customer-managed.

**TSC.** Security (CC), Availability (A), Processing Integrity (PI), Confidentiality (C), Privacy (P). References are to the
2017 Trust Services Criteria (revised points of focus 2022) and are indicative mappings.

## 1. Application controls (APP)

| ID | Control objective | TSC | Threat / risk | Status | Existing evidence | Missing evidence | Remediation | Acceptance test | Priority / deps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| APP-01 | Only same-origin browser pages can call the local API | CC6.1, CC6.6 | T-02 / R-02 | IMPLEMENTED AND TESTED | `server._local_only`; `tests/test_local_only.py` (9), `test_server.py::test_http_refuses_foreign_origin_and_host`; probe 2 | — | — | existing tests | — |
| APP-02 | Other local processes cannot call the API without a credential | CC6.1, CC6.2 | T-01 / R-01 | IMPLEMENTED AND TESTED on `sec/integration`; NOT on `main` | every `/api/` route needs a session (`X-CIO-Session`); one-time launch code (120 s); server-side idle 30 min and absolute 12 h expiry; `cio-control end-sessions`; restart ends all; `test_security_package_b1.py`, `test_local_api_requires_a_credential` | merge; same-OS-user processes are out of reach (LIM-01) | merge `sec/package-a`, then `sec/b1-session` | `test_local_api_requires_a_credential` and `test_security_package_b1.py` on `main` | **P0** |
| APP-03 | Decisions are attributable to an authenticated person | CC6.1, CC6.2, PI1.3 | T-01, T-06 / R-01 | NOT IMPLEMENTED (names are self-declared and shown as such) | `authorStatus: SELF_DECLARED`; probe 12 | — | SR-10 reviewer identities and signatures (architecture first) | decision without valid signature refused | P1, after SR-01 |
| APP-04 | Maker-checker / separation of duties on decisions | CC6.3, PI1.3 | R-01 | NOT IMPLEMENTED | — | — | SR-10 (requires APP-03) | a single identity cannot both propose and approve | P1, after SR-10 |
| APP-05 | Tampering with any non-final journal line is detected | CC7.2, PI1.4 | T-03 / R-03 | IMPLEMENTED AND TESTED | hash chains in `ledger.py`; `test_decisions.py`, `test_integrity.py`, `test_anchors.py` | — | — | existing tests | — |
| APP-06 | Truncation or change of the last lines is detected against a receipt | CC7.2, PI1.4 | T-03 / R-03 | IMPLEMENTED AND TESTED (needs the customer to keep receipts: CUST-04) | `receipt.py`; `test_receipt*.py`; acceptance of 15 Dec (forged receipt exit 1) | external anchoring | SR-11 optional external anchor | — | P1 |
| APP-07 | Exported figures are consistent with each other and with the policy (no tolerance) | PI1.2, PI1.4 | T-04 / R-04 | IMPLEMENTED AND TESTED | contract 2.2 exact replay; `test_liq001_reconciled.py`; 0 of 14 falsifications accepted | — | — | existing tests | — |
| APP-08 | Inputs are validated before any processing; invalid input stops the run (fail closed) | PI1.2 | T-05 | IMPLEMENTED AND TESTED | `loader.py`, `validation.py`; `test_end_to_end.py`, `test_server.py` | — | — | existing tests | — |
| APP-09 | Amounts are carried exactly or refused | PI1.2 | T-05 / R-05 | IMPLEMENTED AND TESTED (on `main` since 463477c, 16 Dec 2026) | `test_liq002_ingestion.py` (53), `test_liq002_boundaries.py` (45); CI 49527475388 | — | — | same tests | — |
| APP-10 | Request and file sizes, times and concurrency are bounded | A1.1, CC7.1 | T-10..12 | IMPLEMENTED AND TESTED on `sec/package-a`; NOT on `main` | 5 MB per CSV, 30 MB body, 16 KB decision; idle timeout 30 s, header deadline 4 s, body deadline 120 s, 32 connections (503 beyond); one JSON parser (duplicate keys, NaN/Infinity, depth > 64 refused); restore limits 2 GiB, 200:1, free space + 10 %, path collisions; `test_security_package_a.py` | merge; Windows/macOS/Linux CI on the merged tree | merge `sec/package-a` | `test_unfinished_request_is_dropped`, `test_nested_json_body_is_a_clean_refusal`, `test_restore_caps_what_an_archive_may_write` and `test_security_package_a.py` on `main` | P1 |
| APP-11 | A review is saved completely or not at all | A1.2, PI1.4 | T-13 / R-13 | IMPLEMENTED AND TESTED on `sec/package-a`; NOT on `main` | `safeio.publish_folder` (unique staging folder, fsync, rename under lock, never over an existing folder); failure injected at each of 10 steps; incomplete saves reported, never deleted | merge; power-loss durability depends on the storage (documented) | merge `sec/package-a` | `test_interrupted_save_leaves_no_listed_review`, `test_failure_at_each_save_step_lists_nothing_and_keeps_the_evidence` on `main` | **P0** |
| APP-12 | Journals are appended durably and never through a link | A1.2, PI1.4 | T-14 | IMPLEMENTED AND TESTED | `ledger.py` (0600, `O_NOFOLLOW`, `fsync`); `test_decisions.py` | — | — | existing tests | — |
| APP-13 | Workspace files are readable only by their owner | C1.1, CC6.1 | T-07 / R-06 | IMPLEMENTED AND TESTED on `sec/package-a`; NOT on `main` | POSIX: 0600/0700 from creation whatever the umask; links and reparse points inside the workspace refused; `verify --fix-permissions`. Windows: explicit ACL (user, SYSTEM, Administrators), verified by SID in the Windows CI job | merge; existing workspaces keep their modes until `--fix-permissions` | merge `sec/package-a` | `test_workspace_files_are_private`, `test_private_from_creation_whatever_the_umask`, `test_windows_workspace_acl_is_private` on `main` | **P0** |
| APP-14 | Client data is encrypted at rest | C1.1 | T-07 / R-07 | NOT IMPLEMENTED (relies on CUST-01) | probe 5 | — | SR-12 (architecture, key management and recovery first) | — | P1 |
| APP-15 | Backups are verifiable and restore is all-or-nothing | A1.2, A1.3 | R-13 | IMPLEMENTED AND TESTED | `backup.py`; `test_backup.py` (10); acceptance | encrypted backups (APP-14) | — | existing tests | — |
| APP-16 | Archives cannot write outside the workspace or follow links | CC6.8 | T-14 / R-14 | IMPLEMENTED AND TESTED | `backup._safe`, symlink refusal; `test_backup.py`; probe 10 | — | — | existing tests | — |
| APP-17 | Configuration is parsed without code execution | CC6.8 | T-18 | IMPLEMENTED BUT NOT FULLY VERIFIED | `yaml.safe_load` / `SafeLoader` only (code review) | a test that a `!!python/object` tag is refused | add test | refusal test | P2 |
| APP-18 | No secret, amount or name in logs | C1.1, P4.x | T-09 / R-09 | IMPLEMENTED AND TESTED | `errorlog.py` closed schema; `test_errorlog.py`; probe 11 | — | — | existing tests | — |
| APP-19 | Analyst off by default; transfer only after recorded consent bound to provider, model and fields | P2.1, P3.1, C1.1 | T-08 / R-08 | IMPLEMENTED AND TESTED | `consent.py`, `analyst.py`; `test_analyst.py` (39), `test_analyst_api.py` (12) | — | — | existing tests | — |
| APP-20 | Model output cannot carry advice, figures or approvals to the screen | PI1.3 | T-17 | IMPLEMENTED AND TESTED | `control.py` gate; `test_control*.py` (49) | the word list is a floor, not a guarantee (documented) | — | existing tests | — |
| APP-21 | Browser hardening headers | CC6.6 | T-02 | IMPLEMENTED AND TESTED | CSP by hash, `X-Frame-Options`, `nosniff`, `no-referrer`; `test_server.py` | — | — | existing tests | — |
| APP-22 | No telemetry; no data leaves the computer except an opted-in Analyst call | C1.1, P6.1 | — | IMPLEMENTED BUT NOT FULLY VERIFIED | code review: no network client except the provider SDK; browser tests run offline (`--host-resolver-rules`) | a test that the server makes no outbound connection on run, decision, backup | add a socket-guard test | outbound-connection guard | P1 |
| APP-23 | Integrity check at start-up and on demand; failures shown per review | CC7.2, A1.2 | T-03 | IMPLEMENTED AND TESTED | `integrity.py`; `test_integrity*.py` | — | — | existing tests | — |
| APP-24 | Role-based access control | CC6.1–6.3 | R-01 | NOT IMPLEMENTED | — | — | with SR-10 | — | P1 |
| APP-25 | Session management | CC6.1 | — | NOT APPLICABLE today: there are no accounts or sessions; becomes applicable with SR-01/SR-10 | — | — | — | — | — |

## 2. Systelia organisational controls (SYS-ORG)

| ID | Control objective | TSC | Status | Existing evidence | Missing / remediation | Priority |
| --- | --- | --- | --- | --- | --- | --- |
| ORG-01 | Security policy and vulnerability disclosure channel | CC1.x, CC2.3 | NOT IMPLEMENTED → `SECURITY.md` proposed in this branch | private vulnerability reporting is disabled (API, 15 Dec) | adopt `SECURITY.md`; enable private vulnerability reporting | P0 |
| ORG-02 | Risk assessment, owned and reviewed | CC3.x | PARTIALLY IMPLEMENTED | this register (first version) | periodic review with dates and owner sign-off | P1 |
| ORG-03 | Change management: every change through CI and review | CC8.1 | PARTIALLY IMPLEMENTED | pre-push hook (`make check`); CI 3.11/3.12 + installed package on 3 OS; ruleset forbids deletion and force-push of `main` | required status checks and pull requests on `main` (SR-13) | P1 |
| ORG-04 | Secret scanning | CC6.1 | IMPLEMENTED BUT NOT FULLY VERIFIED | GitHub secret scanning and push protection enabled (API, 15 Dec) | non-provider patterns disabled; periodic review | P2 |
| ORG-05 | Dependency vulnerability management | CC7.1 | IMPLEMENTED AND TESTED | `pip-audit` in hook and CI (no known vulnerabilities, 15 Dec); Dependabot security updates enabled | hash-locked requirements (SR-07) | P1 |
| ORG-06 | Static application security testing | CC7.1 | NOT IMPLEMENTED | Ruff (lint, not SAST); no code-scanning analysis on the repository | CodeQL or Bandit in CI (SR-08) | P1 |
| ORG-07 | Software bill of materials | CC7.1, CC9.2 | NOT IMPLEMENTED | — | CycloneDX SBOM per release (SR-08) | P1 |
| ORG-08 | Signed releases and build provenance | CC8.1, PI1.5 | NOT IMPLEMENTED | tags `v0.2.0`–`v0.2.2` unsigned; no release artifacts | signed tags, artifact attestation, checksums (SR-09) | P1 |
| ORG-09 | CI supply chain: actions pinned, least privilege tokens | CC8.1 | PARTIALLY IMPLEMENTED | `permissions: contents: read` in CI; actions pinned by major tag | pin by commit SHA (SR-07) | P1 |
| ORG-10 | Incident response procedure | CC7.3–7.5 | NOT IMPLEMENTED | — | procedure, contacts, customer notification | P1 |
| ORG-11 | Business continuity of Systelia (repository, signing keys, maintainers) | A1.x | NOT IMPLEMENTED | — | documented continuity plan | P2 |
| ORG-12 | Vendor risk management (GitHub, PyPI, model provider) | CC9.2 | NOT IMPLEMENTED | provider disclosures in README | vendor list and review | P2 |
| ORG-13 | Independent security assessment | CC4.1 | NOT IMPLEMENTED | — | penetration test; SOC 2 readiness assessment by a CPA firm | P1 |
| ORG-14 | Access reviews of the repository and CI | CC6.2, CC6.3 | NOT IMPLEMENTED (single maintainer) | — | quarterly access review record | P2 |
| ORG-15 | Privacy: Systelia collects no client data | P1–P8 | IMPLEMENTED BUT NOT FULLY VERIFIED | founder decision; no server; APP-22 | written privacy notice | P1 |

## 3. Customer-managed controls (CUST)

| ID | Control | TSC | Why the customer | Product support |
| --- | --- | --- | --- | --- |
| CUST-01 | Full-disk encryption of the machine and of backup media | C1.1 | the product does not encrypt (APP-14) | documented requirement |
| CUST-02 | OS accounts, patching, endpoint protection, screen lock | CC6.x, CC7.1 | the product runs as the user | — |
| CUST-03 | Who may use the machine running CIO Control | CC6.1 | until APP-02/03 exist, anyone at the keyboard can record decisions | stated limit |
| CUST-04 | Keep decision receipts outside the machine (minutes, e-mail) | PI1.4 | the last line is only protected by a receipt | receipt in the panel and in the note footer |
| CUST-05 | Backup schedule, off-machine storage, restore tests | A1.2, A1.3 | backups are manual | `cio-control backup`, `restore`, `verify` |
| CUST-06 | Retention and deletion of reviews and backups | C1.2, P4.x | the product never deletes | — (retention tooling not implemented) |
| CUST-07 | Agreement with the model provider before enabling the Analyst | P6.x, C1.1 | the provider's retention is outside the product | consent screen, disclosures |
