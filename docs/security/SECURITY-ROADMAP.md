# Security roadmap — prioritized remediation backlog (15 Dec 2026)

Finding identifiers SEC-001 to SEC-012: see `SECURITY-FINDINGS.md`. Designs for SEC-001 to SEC-007: see
`REMEDIATION-ARCHITECTURE.md`. Each item closes risks of `RISK-REGISTER.md`; its acceptance test is the strict-xfail test of
`tests/test_security_baseline.py` named below, which must pass (and lose its marker) before the item is done.
Nothing here is started. Items marked **decision** need an owner-approved architecture first (`SECURITY-ARCHITECTURE.md`).

## P0 — before the 30 Dec 2026 Professional Evaluation Release (or the release scope must exclude the exposure)

| ID | Item | Risks | Acceptance test | Effort | Dependencies |
| --- | --- | --- | --- | --- | --- |
| SR-01 | Per-launch local API token (memory only; Bearer header; 401 otherwise) | R-01 (other processes) | `test_local_api_requires_a_credential` + existing UI tests still green | M | — |
| SR-02 | Private workspace: 0700 folders, 0600 files on POSIX; start-up report of looser modes | R-06 | `test_workspace_files_are_private` | S | — |
| SR-06 | Atomic review save (incoming folder, fsync, rename); incomplete folders never listed | R-13 | `test_interrupted_save_leaves_no_listed_review` | S | — |
| SR-00 | Merge LIQ-002 (`fix/liq-002`) | R-05 | LIQ-002 tests on `main` | — | owner merge |
| ORG-01 | Adopt `SECURITY.md` and enable GitHub private vulnerability reporting (disabled on 15 Dec 2026), which is the channel `SECURITY.md` names | ORG | file on `main`; `GET /repos/…/private-vulnerability-reporting` returns `enabled: true` | S | owner (repository setting) |

If SR-01, SR-02 or SR-06 are not done by the release, the evaluation scope must state: single-user machine with full-disk
encryption, synthetic or non-production data, no reliance on recorded names as identities.

## P1 — before an institutional pilot

| ID | Item | Risks | Acceptance test | Dependencies |
| --- | --- | --- | --- | --- |
| SR-03 | Request timeout and concurrency cap | R-10 | `test_unfinished_request_is_dropped` | — |
| SR-04 | Nested JSON → 400 on every JSON route | R-11 | `test_nested_json_body_is_a_clean_refusal` | — |
| SR-05 | Restore total-size / free-space cap | R-12 | `test_restore_caps_what_an_archive_may_write` | — |
| SR-07 | Actions pinned by SHA; hash-locked requirements for CI and release | R-15 | CI uses lock; review of workflow diff | — |
| SR-08 | SAST (CodeQL or Bandit) and CycloneDX SBOM in CI | R-15 | CI job green; SBOM artifact per release | — |
| SR-09 | Signed tags, build provenance attestation, published checksums | R-16 | `gh attestation verify` on the release wheel | SR-07 |
| SR-10 | **decision** Reviewer identities, signed decisions, roles, maker-checker, revocation | R-01, R-04 | to be specified with the architecture | SR-01 |
| SR-11 | Optional external anchoring of receipts (e.g. RFC 3161 timestamp by a customer-chosen authority) | R-03 | receipt verified against the external stamp | SR-10 |
| SR-12 | **decision** Encryption at rest (backups first), key management and recovery | R-07 | `test_backup_is_encrypted` | owner decision on key custody |
| SR-13 | Ruleset: required status checks and pull requests on `main` | R-19 | ruleset read back by API | owner (repository admin) |
| SR-14 | Independent penetration test; SOC 2 readiness assessment by an auditor | R-18 | reports on file | SR-01..06 |
| ORG-10 | Incident response procedure | ORG | tabletop exercise record | ORG-01 |
| SR-15 | Outbound-connection guard test (no traffic except opted-in Analyst) | APP-22 | new test | — |

## P2 — planned

Business continuity of Systelia (ORG-11), vendor risk records (ORG-12), access reviews (ORG-14), non-provider secret
patterns (ORG-04), YAML object-construction refusal test (done in this baseline: `test_configuration_yaml_cannot_construct_objects`),
retention tooling (CUST-06).

## Not started by rule

The Capital Liquidity Engine waits for the review of this architecture and of the P0 controls. Every new engine must pass
the six acceptance gates of `SECURITY-VALIDATION.md` §3.
