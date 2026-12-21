# SOC 2 readiness statement — CIO Control (15 Dec 2026)

**Position.** CIO Control is **not** SOC 2 compliant, certified or attested. A SOC 2 Type II report requires an independent
CPA firm to examine the design and operating effectiveness of controls over a period (typically 3 to 12 months). No such
examination has started. This document measures readiness only.

## Readiness by Trust Services Category

| Category | Strong today | Main gaps | Readiness |
| --- | --- | --- | --- |
| Security (CC) | Browser-origin isolation, path safety, safe parsing, secret handling, change control by hook and CI, secret scanning, dependency audit | No API credential; no authenticated identity or RBAC; no SAST, SBOM or signed releases; no incident procedure; no independent test | Low–medium |
| Availability (A) | Verified backup and all-or-nothing restore; integrity check at start | Non-atomic review save; no request timeout; no restore size cap; manual backups; no recovery objectives defined | Low–medium |
| Processing Integrity (PI) | Fail-closed validation; exact financial arithmetic; contract with exact replay; hash-chained registers with receipts | Self-declared authors; no maker-checker; last-line protection depends on receipts kept by the customer | Medium |
| Confidentiality (C) | Local-only; no Systelia server or telemetry; minimised and consented AI transfer; logs without content | Files readable by other OS users; no encryption at rest (customer full-disk encryption required); no retention tooling | Low |
| Privacy (P) | Systelia collects no personal or client data; consent register for the Analyst | No privacy notice; names in registers are free text with no retention rule | Low–medium |

## What an auditor would ask first (and the honest answer today)

1. **Policies, risk assessment and owners.**
   - First versions are in `docs/security/`.
   - They have not been adopted, dated or signed by the owner.
2. **Change management evidence over time.**
   - Hook, CI and commit history exist.
   - Merging into `main` does not require a pull request or passing checks.
3. **Logical access.** There is no access control inside the product (single-user, local). Access to the machine is a
   customer control.
4. **Vulnerability management.** Dependabot and pip-audit are in place. There is no SAST and no penetration test.
5. **Incident response and business continuity.** Not documented.

## Path to a Type II examination (outline, for planning)
1. Close the P0 items of `SECURITY-ROADMAP.md`. Adopt the policies (ORG-01, ORG-02, ORG-10).
2. Close the P1 technical items. Run an independent penetration test and fix its findings.
3. Choose the system description and scope with an audit firm: the product as software, Systelia's development
   organisation, or both. Note that the customer operates the product, so most operational controls are customer
   controls (CUST-xx). A product team's SOC 2 usually covers its development and release process.
4. Readiness assessment by the firm, then an observation period, then the Type II examination.
