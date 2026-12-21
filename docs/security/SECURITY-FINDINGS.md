# Security findings register (versioned)

**Version and scope**
- Version 1, 16 Dec 2026.
- Target: CIO Control 1.0.0rc3. Probed on `main` at `69581bb`; re-run on `69581bb` + LIQ-002 (`463477c`) with the same
  results.
- This register is the reference. The provisional identifiers SEC-001 to SEC-007 used in planning are reconciled in §4.

## 1. Classes

**Classes of finding**
- **CONFIRMED**: reproduced by an automated test in `tests/test_security_baseline.py` or `tests/test_security_concurrency.py`,
  or by a read of the repository settings through the GitHub API.
- **OBSERVATION**: seen, but either not a weakness against the stated design or not yet verified.
- **ACCEPTED LIMITATION**: a boundary of the local-first architecture, stated to the customer. It is not silently
  accepted: each one names its compensating control.

**Severity.** Proposed by the product team, qualitative, as likelihood × impact.
- *High*: integrity of committee records, or confidential data exposed to another person, with a realistic
  prerequisite.
- *Medium*: availability or integrity with an uncommon prerequisite, or an organisational control missing.
- *Low*: a clean-failure or robustness gap with no data exposure.

There is no Critical finding: none allows remote exploitation. Every one needs local access, a crash, or the user's
own action.

**Confidential-data evaluation rule.** SEC-001, SEC-002, SEC-003, SEC-007 and SEC-008 **block** evaluation with
confidential client data, unless the owner accepts in writing the compensating controls listed for each:
- a single-user machine;
- full-disk encryption;
- no other untrusted local software;
- receipts kept outside the machine.

## 2. Confirmed findings

| ID | Component | Threat actor and prerequisite | Evidence (reproducible) | Expected secure behaviour | Actual behaviour | Business impact | Severity | Remediation architecture | Regression acceptance criterion | SOC 2 | Owner |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SEC-001 | `server.py`, every `/api/*` route | Any process on the machine, of **any** OS user, able to connect to 127.0.0.1 | `test_local_api_requires_a_credential` (strict xfail). The run returns 200; the decision returns 201 with `SELF_DECLARED` | Every API call needs a credential that only the page opened by the server holds | No credential. Host, Origin and content-type checks stop browsers only, not other programs | Decisions can be recorded or replaced, and reviews read, without the user | **High** | REMEDIATION-ARCHITECTURE §SEC-001: per-launch token | xfail test passes; all UI tests green; a missing or wrong token gives 401 with nothing done | CC6.1, CC6.2, CC6.6, PI1.3 | Systelia (APP-02) |
| SEC-002 | workspace writes (`server.py`, `backup.py`, `export.py`) | Another OS user of the machine, or a backup reader | `test_workspace_files_are_private` (strict xfail). 12 of 13 paths are 0644 or 0755 under umask 022; journals are 0600 | Folders 0700 and files 0600 on POSIX; Windows inherits the user-profile ACL | Modes follow the process umask | Client positions readable by other users | **High** | §SEC-002 | xfail test passes; a start-up report lists looser modes | C1.1, CC6.1 | Systelia (APP-13) |
| SEC-003 | `server.run_engine`, review save | A crash, a power loss or a full disk during the save | `test_interrupted_save_leaves_no_listed_review` (strict xfail). Only `run_output.json` is left, and it is listed as a review | A review is saved completely or not at all; a partial review is never listed | A partial folder is listed | A committee may open a review that lacks its inputs or briefing | **High** (integrity) | §SEC-003 | xfail test passes; leftovers are reported, never deleted | A1.2, PI1.4 | Systelia (APP-11) |
| SEC-004 | `server.Handler` | A local process opening idle connections | `test_unfinished_request_is_dropped` (strict xfail). `Handler.timeout = None`; the connection is still held after 5 s | An unfinished request is dropped after a time limit; concurrency is bounded | Held without limit; one thread per connection | The local tool stops answering | **Medium** | §SEC-004 | xfail test passes; a slow Analyst call still completes | A1.1, CC7.1 | Systelia (APP-10) |
| SEC-005 | JSON routes | A local process, or a malformed client | `test_nested_json_body_is_a_clean_refusal` (strict xfail): HTTP 500 on 200,000 levels of nesting; nothing saved | 400, nothing saved | 500 (`RecursionError` unhandled) | A confusing error; no data effect | **Low** | §SEC-005 | xfail test passes on every JSON route | A1.1, PI1.2 | Systelia (APP-10) |
| SEC-006 | `backup.restore` | A user persuaded to restore a hostile archive | `test_restore_caps_what_an_archive_may_write` (strict xfail): 64 MiB written from a 64 KiB archive | Refused before extraction when the declared total or the ratio exceeds a limit, or free space is short | Extracted; only the per-file declared size is enforced | Disk filled; restore fails late | **Low** | §SEC-006 | xfail test passes; normal archives restore | A1.1, CC6.8 | Systelia (APP-10) |
| SEC-007 | workspace and backups at rest | Anyone who reads the disk, a backup medium or a synced folder | `test_backup_is_encrypted` (strict xfail); probe 5: plaintext CSV in the workspace and the backup | Client data encrypted at rest, with keys protected separately | Plaintext; relies on customer full-disk encryption (CUST-01) | Exposure of a lost or synced backup | **High** without FDE; Medium with CUST-01 | §SEC-007 (**architectural migration, decision required**) | xfail test passes for backups; documented key recovery is tested | C1.1, C1.2 | Systelia with the customer (APP-14, CUST-01) |
| SEC-008 | decision identity | Anyone who can record a decision (see SEC-001) | probe 12: a second actor supersedes a decision under the same name; `authorStatus: SELF_DECLARED` | Decisions attributable to an authenticated reviewer; maker-checker | Free-text names, marked as self-declared | Repudiation; no separation of duties | **High** (architectural) | SECURITY-ARCHITECTURE §2.4 (signatures; decision required) | a decision without a valid signature is refused (once specified) | CC6.1–6.3, PI1.3 | Systelia (APP-03, APP-04, APP-24) |
| SEC-009 | CI and dependencies | A compromised action or package upstream | `.github/workflows/ci.yml`: actions pinned by major tag; requirements by range; no hash lock; no SAST | Actions pinned by SHA; hash-locked build; SAST in CI | Tag and range pinning; Ruff is not SAST | Malicious code in a build | **Medium** | ROADMAP SR-07, SR-08 | workflow diff review; a CI job runs SAST | CC7.1, CC8.1, CC9.2 | Systelia (ORG-06, ORG-09) |
| SEC-010 | releases | Anyone who alters a downloaded artifact | `git tag -v v0.2.2`: no signature; no release artifacts or attestations | Signed tags; provenance attestation; checksums | None | Users cannot verify authenticity | **Medium** | ROADMAP SR-09 | `gh attestation verify` passes on the release wheel | CC8.1, PI1.5 | Systelia (ORG-08) |
| SEC-011 | GitHub `main` ruleset | A maintainer mistake, or a stolen token | API: ruleset `protect-main` holds `deletion` and `non_fast_forward` only | Pull request and passing CI required on `main` | Direct push possible (only the local hook gates it) | An unchecked change reaches `main` | **Medium** | ROADMAP SR-13 | ruleset read back with the required checks | CC8.1 | Systelia (ORG-03) |
| SEC-012 | disclosure channel | An external researcher | API `private-vulnerability-reporting`: `enabled: false` | The channel named in `SECURITY.md` works | Disabled | Vulnerabilities reported in public or not at all | **Medium** | ROADMAP ORG-01 (owner setting) | the API returns `enabled: true` | CC2.3 | Systelia (ORG-01) |

## 2b. Remediation status (16 Dec 2026)

Package A (runtime and persistence hardening) is implemented on branch `sec/package-a`, **not merged**. Until it is
merged into `main`, SEC-002 to SEC-006 remain open on `main`, and SEC-002 and SEC-003 still block confidential-data
evaluation there.

| ID | State on `sec/package-a` | Evidence | Still open |
| --- | --- | --- | --- |
| SEC-002 | remediated in code | strict-xfail marker removed, test passes; private from creation under umask 000; Windows ACL checked by SID in CI; `cio-control verify --fix-permissions` | existing workspaces keep loose modes until fixed (reported at start-up); protects against other users only (LIM-01) |
| SEC-003 | remediated in code | marker removed; failure injected at every write, the sync and the rename; staging folders reported, never deleted | power-loss durability depends on the drive honouring flushes; Windows cannot sync a folder entry |
| SEC-004 | remediated in code | marker removed; header and body deadlines; 33rd connection answered 503; slots released after errors; a run longer than every limit completes | a same-user process can still occupy all 32 slots for up to the deadlines |
| SEC-005 | remediated in code | marker removed; duplicate keys, NaN/Infinity, overflow and depth > 64 refused on every route; Decimal amounts unchanged | — |
| SEC-006 | remediated in code | marker removed; total, ratio, free space, header size, case/Unicode/file-folder collisions and Windows reserved names refused before extraction; a failed restore leaves the workspace unchanged | — |
| OBS-02 | addressed | ACL applied at creation and verified by SID (`test_windows_workspace_acl_is_private`, Windows CI) | — |
| OBS-03 | **not addressed** | — | Windows has no cross-process lock on journals; one server per workspace remains a documented requirement |

SEC-007 and SEC-008 are open and still block confidential-data evaluation. SEC-008 is prepared, not active
(`SEC-B2-IDENTITY.md`); SEC-007 has a design submitted for approval (`SEC-C-ENCRYPTION-ARCHITECTURE.md`). The strict-xfail test
`test_backup_is_encrypted` is kept.

**Package B1 (local API sessions), branch `sec/integration` (recovered from `sec/b1-session`, 74f7cc3), not merged.** On `main`,
SEC-001 stays open and blocks confidential-data evaluation.

| ID | State on `sec/integration` | Evidence | Still open |
| --- | --- | --- | --- |
| SEC-001 | remediated in code | strict-xfail marker removed, `test_local_api_requires_a_credential` passes (401, nothing written); every `/api/` route refuses a missing or forged session (`test_security_package_b1.py`); one-time launch codes (128 bits, 120 s, spent on first use); server-side idle (30 min) and absolute (12 h) expiry, counted while the computer sleeps; `cio-control end-sessions`; a restart ends every session; tokens bound to the server's in-memory key (HMAC-SHA256) | a process of the **same** OS user can read the terminal, the hand-off file and the browser profile (LIM-01); while the browser starts, the opening link is in its command line for an instant |

## 2c. Supply-chain status (16 Dec 2026)

Package D items D1 to D3 are implemented on branch `sec/package-d`, **not merged**: pinned actions, a hash-locked
universal lock audited in CI, Bandit and CodeQL (triage: `SAST-TRIAGE.md`). SEC-009 stays open on `main`. SEC-010
(releases: SBOM, provenance, signatures), SEC-011 (ruleset) and SEC-012 (private vulnerability reporting) are
unchanged: they need a release workflow or owner settings that are not authorised yet.

## 3. Observations and accepted limitations

| ID | Class | Statement | Evidence | Treatment |
| --- | --- | --- | --- | --- |
| OBS-01 | OBSERVATION (availability; fail-closed by design) | A backup taken while decisions are being written is refused most of the time | 19 of 20 refused with "A file changed during the backup"; the one written archive restored with every chain valid (`test_backup_during_decisions_is_consistent_or_refused`) | The documented guidance stands: stop the server and back up. A consistent snapshot under activity is a future option |
| OBS-02 | OBSERVATION (not verified) | Windows ACLs of the workspace | not probed; Windows CI runs the installed package only | Add an `icacls` check to the Windows CI job with SEC-002 |
| OBS-03 | OBSERVATION (by design) | On Windows, two server processes on one workspace are not serialised (`ledger.py`: no `fcntl`) | code; POSIX cross-process locking is verified by `test_two_server_processes_on_one_workspace_keep_one_valid_chain` | One server per workspace (documented). An OS file lock on Windows is planned with SEC-003 |
| OBS-04 | OBSERVATION | No test proves that nothing leaves the computer except an opted-in Analyst call | code review only (APP-22) | Add an outbound-connection guard test (SR-15) |
| LIM-01 | ACCEPTED LIMITATION | A process running as the **same** OS user, malware, or an administrator can read and alter the workspace and the server's memory | inherent to a local application (THREAT-MODEL T-19, TRUST-BOUNDARIES §3) | Customer: endpoint protection, a single-user account, FDE. Product: tamper evidence (chains and receipts), not prevention |
| LIM-02 | ACCEPTED LIMITATION | The last register line is protected only by a receipt kept elsewhere | `test_receipt*.py` | CUST-04; optional external anchoring (SR-11) |

## 4. Reconciliation with the provisional identifiers

| Provisional | Versioned | Note |
| --- | --- | --- |
| SEC-001 Local API authentication | SEC-001 | same |
| SEC-002 Filesystem permissions | SEC-002 | same |
| SEC-003 Atomic review persistence | SEC-003 | same |
| SEC-004 Connection timeouts | SEC-004 | same |
| SEC-005 Deeply nested JSON rejection | SEC-005 | same |
| SEC-006 Archive resource limits | SEC-006 | same |
| SEC-007 Data encryption and key management | SEC-007 | same |
| — | SEC-008 to SEC-012 | added: identity, supply chain, releases, ruleset, disclosure channel |

Link to the risk register:

| Finding | Risk |
| --- | --- |
| SEC-001 | R-01 |
| SEC-002 | R-06 |
| SEC-003 | R-13 |
| SEC-004 | R-10 |
| SEC-005 | R-11 |
| SEC-006 | R-12 |
| SEC-007 | R-07 |
| SEC-008 | R-01, R-04 |
| SEC-009 | R-15 |
| SEC-010 | R-16 |
| SEC-011 | R-19 |
| SEC-012 | ORG-01 |

## 5. Protections that hold (regression tests; they must stay green)

**From `test_security_baseline.py`** (8 passing protection tests):

| Protection | Test |
| --- | --- |
| Cross-site requests, DNS rebinding and form posts are refused | `test_cross_site_rebinding_and_form_posts_are_refused` |
| A review identifier cannot leave the workspace | `test_review_identifiers_cannot_escape_the_workspace` (3 cases) |
| Backup refuses a symbolic link | `test_backup_refuses_a_symbolic_link_planted_in_the_workspace` |
| The provider key is never written to disk | `test_provider_key_is_never_written_to_the_workspace` |
| YAML cannot construct objects | `test_configuration_yaml_cannot_construct_objects` |
| The decision register is created 0600 | `test_decision_register_is_private` |

**From `test_security_concurrency.py`** (4 tests):
- simultaneous decisions on one review keep one valid chain (60 writers);
- two server processes on one workspace keep one valid chain (POSIX);
- simultaneous runs each save one complete review (8);
- a backup taken during writes is either consistent or refused.
