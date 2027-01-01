"""Lot 3, the page's side (option A): until lot 4 the page bundles only the frozen 2.2.0 run, byte for byte; and the
engine writes the pinned currency list. Undone in lot 4 (scripts/build_frontend.py lists what)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_demo  # noqa: E402
import build_frontend  # noqa: E402

from cio_agent import export  # noqa: E402
from cio_agent.server import run_engine  # noqa: E402

FROZEN = ROOT / "frontend" / "frozen" / "run_output-2.2.0.json"


def test_the_frozen_run_is_the_pinned_2_2_0_file():
    raw = FROZEN.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "85fe066b840b7df15e6c4c40c4a685d640081df263230d6c89159ee503fa92fa"
    data = json.loads(raw)
    assert (data["contractVersion"], data["reporting"]["runId"]) == ("2.2.0", "20261229T100822Z-caf9866cd593")
    assert build_frontend.FROZEN == FROZEN and build_frontend.frozen_run(FROZEN) == data


def test_the_page_carries_the_frozen_run():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert "20261229T100822Z-caf9866cd593" in html and '"contractVersion":"3.0.0"' not in html


@pytest.mark.parametrize("change", ["engine 3.0.0 run", "one byte", "same run re-serialised"])
def test_build_frontend_and_build_demo_refuse_anything_else(tmp_path, change, capsys):
    data = json.loads(FROZEN.read_bytes())
    if change == "engine 3.0.0 run":
        from lot3_books import book
        settings, files = book([("Equity", "60", "60", "50", "70"), ("Cash", "40", "40", "30", "50")])
        raw = json.dumps(run_engine(settings, files)[1]["run"]).encode("utf-8")
    elif change == "one byte":
        raw = FROZEN.read_bytes() + b" "
    else:
        raw = json.dumps(data, indent=2).encode("utf-8")
    other = tmp_path / "run_output.json"
    other.write_bytes(raw)
    target = tmp_path / "index.html"
    assert build_frontend.main(["--run-output", str(other), "--target", str(target)]) == 1
    assert "only the frozen 2.2.0 run" in capsys.readouterr().err and not target.exists()
    with pytest.raises(ValueError, match="only the frozen 2.2.0 run"):
        build_demo.frozen_run(other)


def test_build_frontend_by_default_builds_the_frozen_run(tmp_path):
    target = tmp_path / "index.html"
    assert build_frontend.main(["--target", str(target)]) == 0
    assert target.read_bytes() == (ROOT / "frontend" / "index.html").read_bytes()


def test_the_engine_writes_the_pinned_currency_list():
    pinned = json.loads((ROOT / "contract" / "iso4217.json").read_text(encoding="utf-8"))
    assert export.CURRENCY_LIST == {"published": pinned["published"], "amendment": pinned["amendment"]}
    from lot3_books import book
    settings, files = book([("Equity", "60", "60", "50", "70"), ("Cash", "40", "40", "30", "50")])
    reporting = run_engine({**settings, "currency": "kes"}, files)[1]["run"]["reporting"]
    assert (reporting["currency"], reporting["currencyList"]) == ("KES", export.CURRENCY_LIST)


@pytest.mark.parametrize("name, digest", [
    ("opening-breach-2.2.0.json", "ce45aa59364a3378887b0a7c6d963fcc1964b4936347f7160662b88baf4191b7"),
    ("liq001-runs-2.2.0.json", "b8ec1ca14b95ffb559b8717e220c006b087a2ab0dbb08836b9119c373d265f40"),
    ("evi001d-dated-2.2.0.json", "8160a1ead07cde91f820fb73e91ce254d91124bbdb5499e83263dd6a083c0fb8"),
])
def test_the_2_2_0_outputs_of_f7b9615_are_unchanged(name, digest):
    raw = (ROOT / "contract" / "cases" / "history" / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
