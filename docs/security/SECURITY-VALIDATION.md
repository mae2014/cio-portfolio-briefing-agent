# Security validation — baseline of 15 Dec 2026

**Target:** `main` at `69581bb`.

**How it was run:**
- `tests/test_security_baseline.py`: 8 protections pass; 7 confirmed weaknesses are strict xfail.
- The exploratory probe script whose results these tests encode is kept with the review evidence, outside the
  repository.
- Everything ran on temporary folders. No real workspace was touched.

**Reproduce:**

```bash
python -m pytest tests/test_security_baseline.py -rxX
```

## 1. Results

| # | Question | Observed (15 Dec 2026, macOS, Python 3.12) | Verdict | Control / risk |
| --- | --- | --- | --- | --- |
| 1 | Can a local process with no credential record a decision under any name? | yes: HTTP 201, `authorStatus: SELF_DECLARED` | **Weakness** | APP-02 / R-01 |
| 2 | Are cross-origin, DNS-rebinding and form posts refused? | 403 / 403 / 415 | Protected | APP-01 |
| 3 | Can a review id escape the workspace? | 404 on encoded and plain `..`, NUL | Protected | APP-16 |
| 4 | Are saved files private to their owner? | 12 of 13 paths group/other-readable (0755, 0644); journals 0600 | **Weakness** | APP-13 / R-06 |
| 5 | Is client data encrypted at rest? | workspace and backup plaintext; backup 0644 | **Weakness** (customer FDE required) | APP-14 / R-07 |
| 6 | Does a crash while saving leave a partial review listed as saved? | yes: `run_output.json` only; listed | **Weakness** | APP-11 / R-13 |
| 7 | Is an unfinished request dropped? | held > 6 s; `Handler.timeout = None` | **Weakness** | APP-10 / R-10 |
| 8 | Is deeply nested JSON refused cleanly? | HTTP 500; nothing saved | **Weakness** | APP-10 / R-11 |
| 9 | Is restore capped in total size? | 64 MiB written from a 64 KiB archive | **Weakness** | APP-10 / R-12 |
| 10 | Does backup refuse a planted symbolic link? | refused | Protected | APP-16 |
| 11 | Is the provider key ever persisted? | never found in the workspace | Protected | APP-18 |
| 12 | Can a second actor replace a decision under the same name? | yes (201); the earlier line stays in the chain | **Weakness** (identity) | APP-03 / R-01 |
| 13 | Can YAML construct objects? | refused (`Cannot read configuration`) | Protected | APP-17 |

**Repository settings** (GitHub API, read-only):
- Enabled: secret scanning, push protection, Dependabot security updates.
- `main` ruleset: deletion and non-fast-forward are blocked. Status checks and pull requests are not required.
- No code-scanning analysis.
- Private vulnerability reporting is disabled. `SECURITY.md` names it as the reporting channel, so it must be enabled
  before `SECURITY.md` is merged (ORG-01).
- Tags `v0.2.0`–`v0.2.2` are not signed.

**Dependency audit:** `pip-audit` reports no known vulnerabilities (15 Dec, hook and CI).

## 1b. Concurrency (`tests/test_security_concurrency.py`, 16 Dec 2026)

| Probe | Observed | Verdict |
| --- | --- | --- |
| 60 simultaneous decisions on one review, 20 threads | 60 × HTTP 201; chain valid with 60 lines; workspace check OK | Protected |
| 40 decisions split between two server processes on one workspace (POSIX) | 40 × 201; chain valid with 40 lines (`fcntl` lock across processes) | Protected |
| 8 simultaneous runs | 8 distinct, complete reviews; 8 listed | Protected |
| 20 backups while a writer records decisions | 100 decisions written (all 201); 19 backups refused ("A file changed during the backup"); 1 written, which restored with every chain valid | Fail-closed; availability observation OBS-01 |

All four tests passed three runs in a row. Each probe also exposed a mistake in the test itself: decisions other than
APPROVE need a comment. Both probes were corrected before these results were recorded.

## 2. Not yet validated
- Windows ACLs.
- Behaviour under a same-user attacker (out of scope by design).
- Accessibility-related security, for example clickjacking with assistive tools.
- Fuzzing of the CSV parser.
- A penetration test by an independent party.

## 3. Acceptance gates for every new engine

An engine, for example the Capital Liquidity Engine, is accepted only when each applicable gate has evidence.

1. **Functional:** specification, tests, operational acceptance on the installed product.
2. **Financial integrity:**
   - exact arithmetic, no tolerance hiding a deficit;
   - an independent reference;
   - a sweep with its mirror;
   - falsification tests;
   - contract replay.
3. **Security and privacy:**
   - threat model delta;
   - new inputs validated fail-closed with size caps;
   - no new outbound flow;
   - no secret or client value in logs;
   - files private (SR-02) and saved atomically (SR-06).
4. **Governance and audit:**
   - outputs remain drafts;
   - decisions stay human and recorded in the chained register;
   - nothing executes or approves.
5. **Regression and adversarial:**
   - full suite, Ruff and pip-audit green;
   - adversarial tests for each new input;
   - this baseline still green.
6. **Release:**
   - CI green on 3.11 and 3.12 and on the installed package on three operating systems;
   - changelog and control matrix updated;
   - owner approval.
