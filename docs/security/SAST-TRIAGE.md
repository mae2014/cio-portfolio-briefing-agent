# Static analysis triage (Package D3)

**Tools.**
- Bandit 1.9.4 runs in `make check` and in CI: `bandit -q -r src scripts -ll`. A medium or high finding fails the gate.
- CodeQL (`security-extended`, Python and JavaScript) runs on every push and pull request, plus weekly. Its alerts
  appear in the repository's code scanning view.

**Rule.** No finding is suppressed without a written entry here. There is no `# nosec` in the code. Low findings are
not hidden by the threshold: they are listed below with a decision, and they are re-checked whenever this file is
updated.

## Bandit, 16 Dec 2026 (branch `sec/package-d`, base 855c0b8)

| Rule | Severity | Where | Count | Decision |
| --- | --- | --- | --- | --- |
| B108 temporary file in a fixed path | Medium | `scripts/film.py:27` (`/tmp/cio-demo`) | 1 | **Fixed.** The demo recorder now uses `tempfile.mkdtemp` (private, unique). The old code refused an existing path, so it was not exploitable as written, but a fixed shared path is not kept. |
| B101 `assert` | Low | `scripts/check_installed.py` | 25 | **Accepted.** An acceptance script; the assertions are its checks. It is run with `python -I`, never with `-O`. |
| B101 `assert` | Low | `src/cio_agent/control.py:185` | 1 | **Accepted.** It narrows a type after the validation that refuses the input; it is not the check itself. Under `python -O` the same input has already been refused above. |
| B110 `try/except/pass` | Low | `src/cio_agent/errorlog.py:111` | 1 | **Accepted.** By design, writing the error log must never break the tool. Nothing is logged about the failure, and that is documented in the function. |

**Result after the fix:** no high and no medium finding; 27 low findings, all triaged above.

## CodeQL, first analysis (16 Dec 2026, run 49738700716 on `sec/package-d`); review closed 21 Dec 2026

Six alerts, all rated "high" by CodeQL's rule metadata. Each was checked against its data-flow path and by a test.
None is dismissed in GitHub: a dismissal is an owner action.

| # | Alert | Where | Actual validity and severity | Decision |
| --- | --- | --- | --- | --- |
| 4 | `js/xss-through-dom` | cash chart tooltip, `frontend/src/liqchart.js` (`LC.show`) | **Confirmed, exploitable. Medium.** A run file is imported with any text as `reporting.currency` (the contract asks for a string); `money()` appends it to the amount, and the tooltip wrote it to `innerHTML` unescaped. Opened from disk, where the page has no policy header, a crafted file **ran its script** when the chart was read. Served by `cio-control`, the Content-Security-Policy blocks the script but the markup was still inserted. The public demo is not affected: it refuses imported files. It needs a user to open a file from an attacker. The first triage ("every value is escaped or a formatted number") was wrong: the formatted number carries the currency. | **Fixed:** both amounts are escaped where they enter the markup. No visible change for a real currency. |
| 5, 6 | `js/unvalidated-dynamic-method-call` | `frontend/src/app.js` and its copy in `frontend/index.html` | **Confirmed, low.** `#constructor`, `#toString` and the other names every object inherits were taken for pages: a broken view on a crafted link, no code injection. | **Fixed:** `isRoute()` accepts own names only (`Object.hasOwn`), on `hashchange` and on `popstate`; at start-up the page is picked from the fixed list of names. |
| 2 | `py/bad-tag-filter` | `src/cio_agent/server.py`, `content_security_policy` | **False positive.** The expression picks the page's own script to allow it by hash; it filters nothing. A script written another way gets no hash and is refused by the browser (fail closed). | No change. Dismissal proposed to the owner ("false positive"). |
| 1 | `py/bad-tag-filter` | `scripts/build_demo.py`, `policy` | **False positive**, same reasoning, for the demo's meta policy. | No change. Dismissal proposed. |
| 3 | `py/bad-tag-filter` | `tests/test_public_demo.py` | **Test code** that recomputes the same hash. | No change. Dismissal proposed ("used in tests"). |

**Regression tests** (`tests/test_security_page_input.py`): markup is put in every text field of a run file, field by
field, and every page, the chart, the details and the palette are drawn: nothing may become an element or run. The
inherited names open the overview. A script the policy does not recognise is blocked. The shipped page is the exact build
of its sources.

## CodeQL on `sec/integration` (21 Dec 2026, run 50843333300 on 7b5b7fc)

- **Alert 4 is closed** by the fix.
- **Alerts 5 and 6 stayed open.** The one flow left was the start-up line, already guarded by `isRoute()`, which CodeQL
  does not follow. The line now picks the name from the fixed list. To be confirmed by the next run.
- **Alerts 7, 8 and 9 are new** (`py/overly-permissive-file`, `tests/test_security_package_a.py`). SEC-A had not been
  analysed by CodeQL before. **Test code:** the test loosens modes on purpose, in a temporary folder, to prove that
  `verify --fix-permissions` finds and repairs them. No change; dismissal proposed ("used in tests").

**Result:** alert 4 closed; 5 and 6 fixed, closure to be confirmed; six alerts (1, 2, 3, 7, 8, 9) left open for the
owner's dismissal.

## Owner review of the six proposed dismissals (recorded 21 Dec 2026)

The owner asked for these to be recorded for review and **not** dismissed automatically. Nothing was dismissed in GitHub
and nothing is suppressed in code. Each alert stays open until the owner decides.

| # | Rule | Where | Proposed | Reason | Owner decision |
| --- | --- | --- | --- | --- | --- |
| 1 | `py/bad-tag-filter` | `scripts/build_demo.py` | Dismiss: false positive | Picks the demo's own script to allow it by hash; filters nothing | Pending |
| 2 | `py/bad-tag-filter` | `src/cio_agent/server.py`, `content_security_policy` | Dismiss: false positive | Same; a script written another way gets no hash and is blocked | Pending |
| 3 | `py/bad-tag-filter` | `tests/test_public_demo.py` | Dismiss: used in tests | Test code recomputing the same hash | Pending |
| 7 | `py/overly-permissive-file` | `tests/test_security_package_a.py` | Dismiss: used in tests | Loosens modes on purpose in a temporary folder to prove `verify --fix-permissions` repairs them | Pending |
| 8 | `py/overly-permissive-file` | `tests/test_security_package_a.py` | Dismiss: used in tests | Same | Pending |
| 9 | `py/overly-permissive-file` | `tests/test_security_package_a.py` | Dismiss: used in tests | Same | Pending |

Alerts 5 and 6 are fixed in code; their closure is confirmed by CodeQL, not by a dismissal. New code on `sec/b2-c1`
(`keystore.py`, `vault.py`, `signing.py`, `encryption.py`) is analysed by CodeQL on its pull request; any alert it raises
is added here before review.

### New alert on PR 8 (`sec/b2-c1`, 21 Dec 2026)

| # | Rule | Where | Triage | Proposed | Owner decision |
| --- | --- | --- | --- | --- | --- |
| 10 | `py/weak-sensitive-data-hashing` (high) | `src/cio_agent/vault.py:201`, `_mac` | **Reasoned false positive.** The analysis marks keychain values as passwords (they are read with `keyring.get_password`). The data key they unwrap is 32 random bytes, not a password. `_mac` authenticates an archive's key block with HMAC-SHA256, keyed by HKDF of that random key; SHA-256 there hashes the archive's public header. Nothing stores or checks a password. The recovery code is also 256 random bits, so the slow password hash the rule asks for would add no protection. To be confirmed by the independent cryptographic review | Dismiss: false positive | Pending |
