# Autonomous packaging validation

Date: 15 December 2026.
Gap: GAP-22.
Baseline: c8aa6f4c43a927c981c4637cf222907f17572a84.

## Baseline financial validation

- 1491 tests passed before packaging changes.
- Ruff passed.
- pip-audit reported no known vulnerabilities.
- GitHub Actions run 49499378888 completed successfully.

## Installed artifact

- Version: 1.0.0rc3.
- Wheel: cio_portfolio_briefing_agent-1.0.0rc3-py3-none-any.whl.
- Size: 315925 bytes.
- SHA-256:
  3a0a2fa608bad07eda1a4a603c8e3f9a3af3ab8e06bc26de42bbbd9132b04749.
- Environment: macOS ARM64, Python 3.12.
- Installation: new virtual environment, non-editable.
- Dependencies were available through the pip cache.

## Verified runtime behavior

- Package imported from site-packages.
- Frontend, Control rules and Analyst configuration present.
- Both runtime configurations loaded successfully.
- HTTP frontend returned 200 and 525670 bytes.
- Independent workspace path verified.
- 425 targeted source regression tests passed.
- Ruff passed.

## Financial workflow

The installed software processed five synthetic CSV files.

Opening cash: USD 8750000.
Cash floor: USD 10000000.
Opening shortfall: USD 1250000.
Opening status: CONSTRAINT.
Cutoff: 2026-12-31.

Review creation: PASS.
Decision recording: PASS.
Financial output unchanged by decision: PASS.
Restart and review recovery: PASS.
Decision chain and workspace integrity: PASS.

The first acceptance attempt used malformed CSV fixtures.
The engine correctly refused them. Fixture newline escapes were
corrected and all five fixtures were checked before the successful run.

## Permanent regression

scripts/check_installed.py reproduces installed-product acceptance.

GitHub Actions includes an installation job targeting Linux,
macOS and Windows.

## Remaining validation

- Remote multiplatform CI must complete successfully.
- Full source regression suite must pass after packaging changes.
- Source distribution installation is not yet independently tested.
- Fresh-machine installation and browser-level onboarding remain.
- No real external evaluator has been observed.
- Optional external AI generation was not exercised in this run.
- A new package fingerprint is required for the final release.

This is evidence of local operational acceptance, not certification.

## Multiplatform CI finding

GitHub Actions run 49510727768:
- Linux installed-product acceptance passed.
- Windows completed the financial and decision workflow.
- Windows failed during temporary workspace cleanup because
  the rotating error log remained open (WinError 32).

The correction explicitly releases the workspace log handler
when the server closes. A permanent regression tests handler
closure and reopening on restart.

Final Windows acceptance requires a successful new CI run.
