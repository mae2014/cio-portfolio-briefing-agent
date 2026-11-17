"""Institutional guardrails: audit evidence, drafts, and non-distribution."""

from __future__ import annotations

import json
from pathlib import Path

from cio_agent.audit import sha256_text
from cio_agent.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_every_report_is_draft_and_hashes_match(tmp_path):
    output = tmp_path / "briefing.md"
    args = [
        "--config", str(ROOT / "config/example.yaml"),
        "--data-dir", str(ROOT / "data/sample"),
        "--output", str(output),
    ]
    assert main(args) == 0
    report = output.read_text(encoding="utf-8")
    assert "requires authorized human review" in report
    audit = json.loads(next((tmp_path / "audit").glob("*.json")).read_text())
    assert audit["approval_status"] == "DRAFT_UNAPPROVED"
    assert audit["briefing_sha256"] == sha256_text(report)


def test_audit_files_are_created_with_unique_names(tmp_path):
    output = tmp_path / "briefing.md"
    args = [
        "--config", str(ROOT / "config/example.yaml"),
        "--data-dir", str(ROOT / "data/sample"),
        "--output", str(output),
    ]
    assert main(args) == 0
    assert main(args) == 0
    assert len(list((tmp_path / "audit").glob("*.json"))) == 2


def test_approval_not_available_as_cli_action():
    # The executable exposes validation/reporting only, never an approval or trade option.
    from cio_agent.cli import main

    try:
        main(["--approve"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("An undocumented approval flag must not be accepted")
