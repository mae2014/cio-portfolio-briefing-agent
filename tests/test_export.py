"""The exporter adds no logic of its own and refuses to export anything it cannot match to the engine."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cio_agent import __version__
from cio_agent.audit import write_audit
from cio_agent.briefing import generate_briefing
from cio_agent.export import build_run_output, utc_label
from cio_agent.loader import load_inputs
from cio_agent.rules import collect_exceptions

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "example.yaml"
SAMPLE = ROOT / "data" / "sample"


@pytest.fixture
def inputs():
    return load_inputs(CONFIG, SAMPLE)


def audit_for(tmp_path, inputs, exceptions):
    report = generate_briefing(inputs)
    (tmp_path / "briefing.md").write_text(report, encoding="utf-8")
    return write_audit(tmp_path / "audit", status="DRAFT_CREATED", config_path=CONFIG, data_dir=SAMPLE,
                       briefing=report, exceptions=exceptions)


def test_export_refuses_when_audit_and_engine_disagree(tmp_path, inputs):
    tampered = collect_exceptions(inputs)[1:]
    path = audit_for(tmp_path, inputs, tampered)
    with pytest.raises(ValueError, match="differ from the audit record"):
        build_run_output(inputs, data_dir=SAMPLE, audit_path=path, briefing_path=tmp_path / "briefing.md")


def test_cutoff_is_converted_to_utc(inputs):
    assert inputs.settings.data_cutoff.isoformat() == "2026-11-13T17:00:00+03:00"
    assert utc_label(inputs.settings.data_cutoff) == "2026-11-13 14:00 UTC"


def test_validation_policy_comes_from_the_config(tmp_path, inputs):
    path = audit_for(tmp_path, inputs, collect_exceptions(inputs))
    export = build_run_output(inputs, data_dir=SAMPLE, audit_path=path, briefing_path=tmp_path / "briefing.md")
    vp = export["validationPolicy"]
    assert vp["freshnessMaxH"] == inputs.settings.max_valuation_age_days * 24 == 168
    assert vp["liquidityFloor"] == inputs.settings.liquidity_floor
    assert vp["allocationWatchBufferPp"] == inputs.settings.allocation_watch_buffer_pp
    assert export["reporting"]["engineVersion"].endswith(f"v{__version__}")


def test_export_is_plain_json(tmp_path, inputs):
    path = audit_for(tmp_path, inputs, collect_exceptions(inputs))
    export = build_run_output(inputs, data_dir=SAMPLE, audit_path=path, briefing_path=tmp_path / "briefing.md")
    assert json.loads(json.dumps(export)) == export  # no NaN, numpy types or dates leak into the contract
