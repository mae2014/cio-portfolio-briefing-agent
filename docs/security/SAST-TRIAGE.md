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

## CodeQL, first analysis (16 Dec 2026, run 49738700716 on `sec/package-d`)

Six open alerts, all rated "high" by CodeQL's rule metadata. None is dismissed in GitHub: a dismissal is an owner
action. Each is triaged below on the code as it is.

| Alert | Where | Assessment | Decision |
| --- | --- | --- | --- |
| `js/unvalidated-dynamic-method-call` | `frontend/src/app.js:1060` (and its copy in `frontend/index.html:3914`) | **Confirmed, low impact.** `currentRoute` comes from `location.hash` and is accepted when `ROUTES[hash]` is truthy (`app.js:1047`). Keys inherited from `Object.prototype` (`#constructor`, `#toString`, `#valueOf`) pass that test and are called without arguments: the page renders `[object Object]` or fails to render. No argument is controlled, so no code can be injected; the effect is a broken view on a crafted link. | **Fix proposed, not applied here:** accept only `Object.hasOwn(ROUTES, hash)`. It changes the frontend, so it needs a rebuild of `frontend/index.html` with the original BUNDLED payload kept byte-identical, in its own reviewed change. |
| `js/xss-through-dom` | `frontend/index.html:2420` (cash chart tooltip) | **Under review, no exploit found yet.** Every value interpolated into `innerHTML` is either escaped with `esc()` (period, series id and name, the floor sentence), a formatted number (`money`, `lcSigned`) or a static locale string (`tr('ui.cash')`, `tr('ui.enter_open_the_finding')`). The source CodeQL names is DOM text; its full path must be read in the alert before closing. | Keep open; confirm or refute from the alert's data-flow path before the merge of this branch. |
| `py/bad-tag-filter` | `src/cio_agent/server.py:279` | **Not a filter.** The regular expression finds the page's own inline `<script>` to put its SHA-256 in the Content-Security-Policy. It does not sanitise input: the HTML is the product's own built page. A script it failed to match would get no hash and be **blocked** by the policy (fail closed). | No change. Keep the alert open with this note until the owner decides on dismissal. |
| `py/bad-tag-filter` | `scripts/build_demo.py:51` | Same pattern and same reasoning, for the public demo's meta policy. | No change. |
| `py/bad-tag-filter` | `tests/test_public_demo.py:157` | A test that recomputes the same hash to check the policy. | No change. |

**Result:** one confirmed low-impact defect (route validation), with a proposed fix; one alert still being examined;
four not exploitable in context. No alert has been suppressed or dismissed.
