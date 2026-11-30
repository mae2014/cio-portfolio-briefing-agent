"""Behavioral tests focus on explicit safety and decision boundaries."""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

from cio_agent.briefing import generate_briefing
from cio_agent.loader import InputError, load_inputs
from cio_agent.rules import allocations, liquidity_outlook, open_exceptions
from cio_agent.validation import sha256_file

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "example.yaml"
SAMPLE = ROOT / "data" / "sample"


@pytest.fixture
def inputs():
    return load_inputs(CONFIG, SAMPLE)


@pytest.fixture
def mutable_data(tmp_path):
    dest = tmp_path / "sample"
    shutil.copytree(SAMPLE, dest)
    return dest


def rehash(data_dir: Path, filename: str) -> None:
    """Deliberately refresh a trusted test fixture's manifest after a controlled edit."""
    path = data_dir / "data_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["files"][filename]["sha256"] = sha256_file(data_dir / filename)
    path.write_text(json.dumps(manifest), encoding="utf-8")


def test_private_equity_breach_is_detected(inputs):
    pe = next(item for item in allocations(inputs) if item.asset_class == "Private Equity")
    assert pe.weight_pct == pytest.approx(25)
    assert pe.max_pct == 22
    assert pe.status == "BREACH"


def test_asset_at_policy_boundary_is_watch(inputs):
    bonds = next(item for item in allocations(inputs) if item.asset_class == "Fixed Income")
    assert bonds.weight_pct == pytest.approx(20)
    assert bonds.status == "WATCH"


def test_liquidity_projects_shortfall_cumulatively(inputs):
    forecast = liquidity_outlook(inputs)
    assert forecast[0].period == "2026-11-17"
    assert forecast[0].projected_cash == pytest.approx(2_200_000)
    assert all(item.status == "CONSTRAINT" for item in forecast)
    assert forecast[1].projected_cash == pytest.approx(2_700_000)


def test_compliance_materiality_is_sorted_high_first(inputs):
    assert [row["exception_id"] for row in open_exceptions(inputs)] == ["CMP-002", "CMP-001"]


def test_briefing_flags_synthetic_data_and_authority(inputs):
    report = generate_briefing(inputs)
    assert "Sample data: invented figures, for demonstration." in report
    assert "Assess the options." in report and "Assess options; NO trade" not in report
    assert "the system records decisions and executes nothing" in report
    assert "Matters left open in the previous week are not in the files; this does not mean there are none." in report
    assert "Private Equity" in report
    assert "Credit Fund Alpha" in report


def test_duplicate_asset_class_fails_closed(mutable_data):
    path = mutable_data / "portfolio.csv"
    frame = pd.read_csv(path)
    frame.loc[1, "asset_class"] = "Public Equity"
    frame.to_csv(path, index=False)
    rehash(mutable_data, "portfolio.csv")
    with pytest.raises(InputError, match="unique"):
        load_inputs(CONFIG, mutable_data)


def test_missing_policy_class_fails_closed(mutable_data):
    path = mutable_data / "policy.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "asset_class"] = "Unknown Asset"
    frame.to_csv(path, index=False)
    rehash(mutable_data, "policy.csv")
    with pytest.raises(InputError, match="match exactly"):
        load_inputs(CONFIG, mutable_data)


def test_invalid_policy_ranges_fails_closed(mutable_data):
    path = mutable_data / "policy.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "min_pct"] = 99
    frame.to_csv(path, index=False)
    rehash(mutable_data, "policy.csv")
    with pytest.raises(InputError, match="Policy must satisfy"):
        load_inputs(CONFIG, mutable_data)


def test_stale_valuation_fails_closed(mutable_data):
    path = mutable_data / "portfolio.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "valuation_asof"] = "2026-10-01"
    frame.to_csv(path, index=False)
    rehash(mutable_data, "portfolio.csv")
    with pytest.raises(InputError, match="stale"):
        load_inputs(CONFIG, mutable_data)


def test_missing_values_fail_closed(mutable_data):
    path = mutable_data / "liquidity.csv"
    frame = pd.read_csv(path, dtype=str)
    frame.loc[0, "expected_outflows"] = ""
    frame.to_csv(path, index=False)
    rehash(mutable_data, "liquidity.csv")
    with pytest.raises(InputError, match="missing or infinite number"):
        load_inputs(CONFIG, mutable_data)


def test_unverified_source_is_not_promoted_to_verified(mutable_data):
    path = mutable_data / "meta.json"
    meta = json.loads(path.read_text())
    meta["verified"] = True
    path.write_text(json.dumps(meta))
    rehash(mutable_data, "meta.json")
    report = generate_briefing(load_inputs(CONFIG, mutable_data))
    assert "The files declare that they are verified; this was not checked." in report


def test_markdown_table_delimiters_are_escaped(mutable_data):
    path = mutable_data / "managers.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "update"] = "Delay | remediation"
    frame.to_csv(path, index=False)
    rehash(mutable_data, "managers.csv")
    report = generate_briefing(load_inputs(CONFIG, mutable_data))
    assert r"Delay \| remediation" in report


def test_manifest_tampering_fails_closed(mutable_data):
    path = mutable_data / "portfolio.csv"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(InputError, match="SHA-256 mismatch"):
        load_inputs(CONFIG, mutable_data)


def test_missing_manifest_classification_fails_closed(mutable_data):
    path = mutable_data / "data_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.pop("classification")
    path.write_text(json.dumps(manifest))
    with pytest.raises(InputError, match="Manifest invalid"):
        load_inputs(CONFIG, mutable_data)


def test_non_synthetic_classification_is_rejected(mutable_data):
    path = mutable_data / "data_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["classification"] = "CONFIDENTIAL"
    for record in manifest["files"].values():
        record["classification"] = "CONFIDENTIAL"
    path.write_text(json.dumps(manifest))
    with pytest.raises(InputError, match="only SYNTHETIC"):
        load_inputs(CONFIG, mutable_data)


def test_manager_referential_integrity(mutable_data):
    path = mutable_data / "managers.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "asset_class"] = "Unrecognized Class"
    frame.to_csv(path, index=False)
    rehash(mutable_data, "managers.csv")
    with pytest.raises(InputError, match="Manager asset classes"):
        load_inputs(CONFIG, mutable_data)


def test_concentration_cap_is_a_separate_rule(inputs):
    settings = replace(inputs.settings, max_asset_class_concentration_pct=38.0)
    result = allocations(replace(inputs, settings=settings))
    equities = next(item for item in result if item.asset_class == "Public Equity")
    assert equities.status == "OK"
    assert equities.concentration_status == "BREACH"


def test_briefing_always_requires_approval(inputs):
    report = generate_briefing(inputs)
    assert "**Status:** Draft" in report
    assert "Formal decisions follow the institution's own workflow." in report
