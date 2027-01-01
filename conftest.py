"""Lot 3 exit condition, kept for every later run of the suite: no engine output is refused by its own validator.

Every run file the engine writes during the tests (the command line, and the local application, which runs it) is read
back as bytes by the Python 3.0 validator, with the engine's data folder for the source re-read (section 6.5). A
REJECTED or UNREADABLE verdict fails the test that produced it, and the session. A BLOCKED_DATA_QUALITY review is a
marked review, not a refused file. The count by verdict is printed at the end, and written as JSON to the file named
by CIO_EXIT_REPORT when that variable is set.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pytest

VERDICTS: Counter = Counter()
REFUSED: list[dict] = []


@pytest.fixture(scope="session", autouse=True)
def _every_engine_output_passes_its_own_validator():
    """Session scope, so the engine runs of module- and session-scoped fixtures (group 8's 10,000 reports) are read too."""
    from cio_agent import cli, contract_v3
    real = cli.write_run_output

    def checked(path, *, data_dir, **kw):
        out = real(path, data_dir=data_dir, **kw)
        r = contract_v3.validate_bytes(Path(out).read_bytes(), Path(data_dir))
        VERDICTS[f'{r["file_version"]} {r["state"]} sourceCheck={r.get("sourceCheck")}'] += 1
        if r["state"] in ("REJECTED", "UNREADABLE"):
            REFUSED.append({"file": str(out), "state": r["state"], "stage": r["stage"], "codes": r["codes"]})
            raise AssertionError(f"the engine wrote a file its own validator refuses: {r['state']} {r['codes']}")
        return out
    cli.write_run_output = checked
    yield
    cli.write_run_output = real


def pytest_sessionfinish(session, exitstatus):
    report = os.environ.get("CIO_EXIT_REPORT")
    if report:
        Path(report).write_text(json.dumps({"verdicts": dict(sorted(VERDICTS.items())), "total": sum(VERDICTS.values()),
                                            "refused": REFUSED}, indent=2) + "\n", encoding="utf-8")
    if REFUSED:
        session.exitstatus = 1


def pytest_terminal_summary(terminalreporter):
    if VERDICTS:
        terminalreporter.write_sep("-", "engine outputs read back by contract_v3 (lot 3 exit condition)")
        for key, n in sorted(VERDICTS.items()):
            terminalreporter.write_line(f"{n:6d}  {key}")
        terminalreporter.write_line(f"{len(REFUSED):6d}  refused (REJECTED or UNREADABLE)")
