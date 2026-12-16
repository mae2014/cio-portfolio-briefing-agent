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

## CodeQL

The first analysis runs when this branch is pushed. Its alerts are reviewed and listed here before the branch is
proposed for merge. Until then, none is assumed absent.
