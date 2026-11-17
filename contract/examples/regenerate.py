#!/usr/bin/env python3
"""Regenerate the four reference examples from real engine runs. Run from the repository root:

    python contract/examples/regenerate.py

valid_with_findings.json  real engine run on data/sample (unmodified)
zero_exceptions.json      real engine run on a copy of data/sample edited to sit inside every limit
                          (weights on target, cash flows positive, compliance items closed, no watch list),
                          manifest re-hashed exactly as CONTRIBUTING.md prescribes
stale_inputs.json         valid_with_findings.json with two as-of timestamps moved 10 days before cutoff.
                          The engine itself refuses stale inputs, so this file can only come from outside the
                          engine: it exercises the second line of checks (validator and frontend).
corrupted.json            valid_with_findings.json with four deliberate contract violations (C02, C06, C07, C08)
"""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from cio_agent.cli import main as engine  # noqa: E402
from cio_agent.export import utc_label  # noqa: E402
from cio_agent.validation import sha256_file  # noqa: E402

OUT = Path(__file__).resolve().parent
CONFIG = ROOT / "config" / "example.yaml"


def run_engine(data_dir: Path, work: Path) -> dict:
    out = work / "run_output.json"
    code = engine(["--config", str(CONFIG), "--data-dir", str(data_dir), "--output", str(work / "briefing.md"),
                   "--run-output", str(out)])
    if code != 0:
        raise SystemExit(f"engine exited {code} on {data_dir}")
    return json.loads(out.read_text(encoding="utf-8"))


def rehash(data_dir: Path, filename: str) -> None:
    path = data_dir / "data_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["files"][filename]["sha256"] = sha256_file(data_dir / filename)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def write(name: str, payload: dict) -> None:
    (OUT / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote contract/examples/{name}")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        valid = run_engine(ROOT / "data" / "sample", tmp / "a")
        write("valid_with_findings.json", valid)

        clean = tmp / "clean"
        shutil.copytree(ROOT / "data" / "sample", clean)
        (clean / "portfolio.csv").write_text(
            "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n"
            "Public Equity,48000000,0.80,0.70,2026-11-13\nFixed Income,30000000,0.10,0.15,2026-11-13\n"
            "Private Equity,24000000,0.00,0.00,2026-11-13\nReal Assets,12000000,0.20,0.25,2026-11-13\n"
            "Cash,6000000,0.00,0.00,2026-11-13\n", encoding="utf-8")
        (clean / "liquidity.csv").write_text(
            "period,expected_inflows,expected_outflows,notes\n2026-11-17,200000,100000,Expected distribution\n"
            "2026-12-01,1000000,500000,Projected distribution and fees\n", encoding="utf-8")
        compliance = (clean / "compliance.csv").read_text(encoding="utf-8").replace(",Open,", ",Closed,")
        (clean / "compliance.csv").write_text(compliance, encoding="utf-8")
        managers = (clean / "managers.csv").read_text(encoding="utf-8").replace(",Active,yes,", ",Active,no,")
        (clean / "managers.csv").write_text(managers, encoding="utf-8")
        for f in ("portfolio.csv", "liquidity.csv", "compliance.csv", "managers.csv"):
            rehash(clean, f)
        zero = run_engine(clean, tmp / "b")
        assert zero["exceptions"] == [] and zero["reviewQueue"] == [], "clean dataset still produced findings"
        write("zero_exceptions.json", zero)

    from datetime import datetime, timezone
    stale = copy.deepcopy(valid)
    cutoff = datetime.strptime(stale["reporting"]["cutoff"], "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
    for item in stale["inputs"]:
        if item["file"] in ("liquidity.csv", "managers.csv"):
            item["asOf"] = utc_label(cutoff - timedelta(days=10))
            item["freshness"] = "240h"
    write("stale_inputs.json", stale)

    bad = copy.deepcopy(valid)
    bad["reviewQueue"][0]["linked"] = "ALLOC-DOES-NOT-EXIST"   # C02
    bad["policy"][0]["current"] += 4                            # C06 (and C12, drift no longer matches)
    bad["liquidity"][1]["projectedCash"] += 1_000_000            # C07 (cash no longer cumulative)
    bad["inputs"][2]["asOf"] = "13/11/2026"                       # C08
    write("corrupted.json", bad)


if __name__ == "__main__":
    main()
