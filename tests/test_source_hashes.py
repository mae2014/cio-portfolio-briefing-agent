"""Commit A (owner, 1 January 2027, « Oui, reprends »): the source re-read compares the saved inputs' hashes.

After a review is saved, one value of a saved input is changed in the review's folder; the review file itself is not
touched. liquidity.csv, managers.csv, compliance.csv and meta.json hold no cell the exposure block points to, so only
the hash comparison of ``contract_v3.source_check`` can see the change: the re-read must give SOURCE_MISMATCH. The same
review, untouched, gives MATCH. Each edit changes one real value and keeps the file readable (not
a byte appended). Synthetic data only (data/sample).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from declared_dates import declared

from cio_agent import contract_v3 as v3
from cio_agent.server import CSV_FILES, run_engine

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
SETTINGS = {
    "institution": "Test Office", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13",
    "data_cutoff": "2026-11-13T17:00:00+03:00", "committee_date": "2026-11-17", "currency": "usd",
    "liquidity_floor": 5000000, "max_asset_class_concentration_pct": 45, "allocation_watch_buffer_pp": 1,
    "max_valuation_age_days": 7, "cash_asset_class": "Cash", "allocation_decision_owner": "Investment Committee",
    "standard_stress": True, "source_dates": declared("2026-11-13"),
}                                                     # the settings of tests/test_server.py

# one real value changed in each file: (file, text before, text after), each text found exactly once
EDITS = {
    "liquidity.csv": ("2026-11-17,200000,4000000,", "2026-11-17,200000,4000001,"),
}


def saved_review(tmp_path: Path) -> Path:
    files = {n: (SAMPLE / n).read_text(encoding="utf-8") for n in CSV_FILES}
    status, body = run_engine(SETTINGS, files, tmp_path / "ws")
    assert status == 200, body
    return Path(body["savedTo"])


def reread(folder: Path) -> dict:
    return v3.validate_bytes((folder / "run_output.json").read_bytes(), folder / "inputs")


def meta_edit(folder: Path) -> tuple[str, str]:
    """meta.json is written by the workspace: change one of its values, whichever the first string value is."""
    text = (folder / "inputs" / "meta.json").read_text(encoding="utf-8")
    key, value = next((k, v) for k, v in json.loads(text).items() if isinstance(v, str) and v)
    old = f'"{key}": "{value}"'
    assert text.count(old) == 1, (old, text)
    return old, f'"{key}": "{value}x"'


def first_data_value(folder: Path, name: str) -> tuple[str, str]:
    """The first data row of a CSV with its last character changed (a letter or digit, never a separator)."""
    lines = (folder / "inputs" / name).read_text(encoding="utf-8").splitlines()
    row = lines[1]
    i = max(k for k, c in enumerate(row) if c.isalnum())
    changed = row[:i] + ("1" if row[i] != "1" else "2") + row[i + 1:]
    return row, changed


@pytest.mark.parametrize("name", ["liquidity.csv", "managers.csv", "compliance.csv", "meta.json"])
def test_a_value_changed_in_a_saved_input_gives_source_mismatch(tmp_path, name):
    folder = saved_review(tmp_path)
    run_before = (folder / "run_output.json").read_bytes()
    untouched = reread(folder)
    assert (untouched["state"], untouched["sourceCheck"]) == ("DATA_QUALITY_CLEARED", "MATCH"), untouched
    old, new = EDITS[name] if name in EDITS else meta_edit(folder) if name == "meta.json" else first_data_value(folder, name)
    path = folder / "inputs" / name
    text = path.read_text(encoding="utf-8")
    assert old != new and text.count(old) == 1
    path.write_bytes(text.replace(old, new).encode("utf-8"))
    assert (folder / "run_output.json").read_bytes() == run_before          # the review file is not touched
    changed = reread(folder)
    assert (changed["state"], changed["sourceCheck"], changed["codes"]) == ("REJECTED", "MISMATCH", ["SOURCE_MISMATCH"]), changed
    assert v3.validate_bytes(run_before)["state"] == "DATA_QUALITY_CLEARED"  # without the folder, nothing to compare
