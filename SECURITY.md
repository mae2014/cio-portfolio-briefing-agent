# Security policy — CIO Control

## Supported versions

Only the latest commit of `main` and the latest release candidate receive security fixes.

## Reporting a vulnerability

Please report suspected vulnerabilities privately with **GitHub's "Report a vulnerability"** (Security tab → Advisories),
not in a public issue. Include the version or commit, the steps to reproduce, and the impact you observed. Please do not
include real client data.

What to expect:
- an acknowledgement within 5 working days;
- an assessment with a severity and, where confirmed, a planned fix date;
- credit in the changelog if you wish.

Please give us reasonable time to fix before disclosure.

## Security model in one paragraph

CIO Control runs on the user's own computer. It serves its interface only to `127.0.0.1` and refuses requests from other
web origins. It sends nothing anywhere, except calls to a model provider that the user explicitly enables and consents to
(the optional Analyst). Systelia operates no server, keeps no client data and collects no telemetry. Committee decisions
are recorded in hash-chained registers whose receipts can be checked later.

## Known limitations (read before use with real client data)

- **Decision identities are self-declared.** There are no accounts and no signatures. Any person or process able to use
  the local server can record a decision under any name.
- **Workspace files and backups are not encrypted** by the product, and saved reviews are readable by other users of the
  machine under a default umask. Use full-disk encryption and a single-user account.
- **The last line of a register** is protected only by a receipt kept outside the machine.
- **No independent penetration test** has been performed.
- **CIO Control is not SOC 2 compliant or attested.**

The full baseline is in [docs/security/](docs/security/):
- findings: [SECURITY-FINDINGS.md](docs/security/SECURITY-FINDINGS.md);
- trust boundaries: [TRUST-BOUNDARIES.md](docs/security/TRUST-BOUNDARIES.md);
- proposed fixes: [REMEDIATION-ARCHITECTURE.md](docs/security/REMEDIATION-ARCHITECTURE.md);
- risks and roadmap.
