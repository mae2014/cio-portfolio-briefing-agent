# Security risk register — CIO Control (15 Dec 2026)

Scale: likelihood and impact 1 (low) to 3 (high); priority P0 (before the 30 Dec evaluation release, or the release
scope must exclude the exposure), P1 (before institutional pilot), P2 (planned). Owner: Systelia (product or
organisation) or Customer. Threats: `THREAT-MODEL.md`. Remediation items: `SECURITY-ROADMAP.md`.

| ID | Risk | Threat | L | I | Priority | Owner | Treatment | Roadmap | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | Any local process, or anyone at the keyboard, records or replaces a committee decision under any name; decisions cannot be attributed to a person | T-01, T-06 | 2 | 3 | **P0** | Systelia (product) | Short term: per-launch local API token (closes B2 for other processes). Pilot: authenticated reviewers and signed decisions (architecture proposal, not started) | SR-01, SR-10 | Open (confirmed) |
| R-02 | A web page drives the local API | T-02 | 1 | 3 | — | Systelia | Host/Origin/content-type/CSP controls, tested | — | Mitigated |
| R-03 | Last line of a register changed or truncated without a receipt | T-03 | 2 | 3 | P1 | Customer + Systelia | Receipts kept outside the machine (documented); external anchoring of receipts proposed | SR-11 | Accepted with control |
| R-04 | A coherent forged run output shown as genuine | T-04 | 1 | 3 | P2 | Systelia | Re-run from saved inputs and compare the briefing SHA-256; signature of outputs with the reviewer identity work | SR-10 | Partially mitigated |
| R-05 | Amount altered by a lossy conversion | T-05 | 2 | 3 | P0 | Systelia | LIQ-002a on `fix/liq-002` | — | Mitigated on branch, not merged |
| R-06 | Client data readable by other OS users (permissive modes) | T-07 | 2 | 3 | **P0** | Systelia (product) | Create workspace 0700, files 0600 on POSIX; check and warn at start; Windows ACL note | SR-02 | Open (confirmed) |
| R-07 | Client data and backups in plaintext at rest | T-07 | 2 | 3 | P1 | Customer now; Systelia later | Now: require full-disk encryption (customer control, documented). Later: authenticated encryption of backups with an OS-keychain-held key (architecture first) | SR-12 | Open (confirmed) |
| R-08 | Client data sent to an AI provider without authority, or injected instructions | T-08, T-17 | 1 | 3 | P2 | Systelia + Customer | Opt-in, recorded consent, field allow-list, templates, Control gate, caps | — | Mitigated (tested) |
| R-09 | Secrets or client data in logs | T-09 | 1 | 2 | — | Systelia | Closed log schema; key only in environment | — | Mitigated (tested) |
| R-10 | Slow or unfinished requests exhaust server threads | T-10 | 2 | 2 | P1 | Systelia | Request timeout and a cap on concurrent connections | SR-03 | Open (confirmed) |
| R-11 | Nested JSON returns 500 instead of a clean refusal | T-11 | 2 | 1 | P1 | Systelia | Handle `RecursionError` as 400 on every JSON route | SR-04 | Open (confirmed) |
| R-12 | Restore of a hostile archive fills the disk | T-12 | 1 | 2 | P1 | Systelia | Total size and ratio caps before extraction | SR-05 | Open (confirmed) |
| R-13 | A crash while saving leaves a partial review listed as saved | T-13 | 2 | 3 | **P0** | Systelia | Write the review in a temporary folder, fsync, rename into place; ignore incomplete folders | SR-06 | Open (confirmed) |
| R-14 | Writing or reading outside the workspace | T-14, T-18 | 1 | 3 | — | Systelia | Run-id allow-list, path allow-list in archives, symlink refusal, safe YAML | — | Mitigated (tested) |
| R-15 | Compromised dependency or CI action | T-15 | 1 | 3 | P1 | Systelia (organisation) | Pin actions by SHA, hash-locked requirements, SAST (CodeQL or Bandit), SBOM | SR-07, SR-08 | Partially mitigated |
| R-16 | Altered release artifact | T-16 | 1 | 3 | P1 | Systelia (organisation) | Signed tags, build provenance attestation, published checksums | SR-09 | Open |
| R-17 | Privileged or same-user local attacker | T-19 | 1 | 3 | — | Customer | Stated limit; OS hardening, disk encryption, endpoint protection | — | Accepted (customer-managed) |
| R-18 | No independent assessment | — | 3 | 2 | P1 | Systelia (organisation) | Independent penetration test before institutional pilot; SOC 2 readiness assessment by an auditor | SR-14 | Open |
| R-19 | Changes reach `main` without required checks | T-15 | 2 | 2 | P1 | Systelia (organisation) | Ruleset: require CI status checks and a pull request; keep the no-force-push rule | SR-13 | Partially mitigated (no deletion, no force-push already enforced) |
