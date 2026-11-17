import json
from pathlib import Path

import yaml

from cio_agent.cli import main

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "example.yaml"
DATA = ROOT / "data" / "sample"


def test_cli_writes_briefing(tmp_path):
    output = tmp_path / "reports" / "briefing.md"
    assert main(["--config", str(CONFIG), "--data-dir", str(DATA), "--output", str(output)]) == 0
    assert output.is_file()
    assert output.read_text().startswith("# Weekly Portfolio Monitoring Briefing")
    audit_files = list((tmp_path / "reports" / "audit").glob("*.json"))
    assert len(audit_files) == 1
    record = json.loads(audit_files[0].read_text())
    assert record["status"] == "DRAFT_CREATED"
    assert record["approval_status"] == "DRAFT_UNAPPROVED"
    assert record["briefing_sha256"]
    assert record["source_sha256"]["portfolio.csv"]
    assert record["exception_count"] >= 3


def test_check_only_creates_no_report(tmp_path):
    output = tmp_path / "briefing.md"
    assert main(["--config", str(CONFIG), "--data-dir", str(DATA), "--output", str(output), "--check-only"]) == 0
    assert not output.exists()


def test_cli_missing_directory_is_nonzero(tmp_path):
    output = tmp_path / "draft.md"
    assert main(["--config", str(CONFIG), "--data-dir", str(tmp_path / "missing"), "--output", str(output)]) == 2
    assert not output.exists()
    audit_files = list((tmp_path / "audit").glob("*.json"))
    assert len(audit_files) == 1
    assert json.loads(audit_files[0].read_text())["status"] == "BLOCKED_DATA_QUALITY"


def test_cli_refuses_trading_enabled_config(tmp_path):
    modified = yaml.safe_load(CONFIG.read_text())
    modified["governance"]["trading_enabled"] = True
    config = tmp_path / "unsafe.yaml"
    config.write_text(yaml.safe_dump(modified))
    output = tmp_path / "briefing.md"
    assert main(["--config", str(config), "--data-dir", str(DATA), "--output", str(output)]) == 2
    assert not output.exists()
