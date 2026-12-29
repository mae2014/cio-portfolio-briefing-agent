"""End-to-end acceptance of an installed wheel, without source imports."""

from __future__ import annotations

import hashlib
import http.client
import importlib.metadata
import json
import os
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

import cio_agent
from cio_agent import analyst, contract_v3, control, server
from cio_agent.resources import SOURCE_CHECKOUT

SETTINGS = {
    "institution": "Synthetic Evaluation Office",
    "reporting_period_start": "2026-12-28",
    "reporting_period_end": "2026-12-31",
    "data_cutoff": "2026-12-31T17:00:00+00:00",
    "committee_date": "2027-01-04",
    "currency": "USD",
    "liquidity_floor": 10000000,
    # C-1: under contract 2.2 an undated required input stops the run, so each file other than portfolio.csv
    # (dated by its valuation_asof) declares the date at which it was accurate.
    "source_dates": {name: "2026-12-31" for name in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")},
}

FILES = {
    "portfolio.csv":
        "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n"
        "Cash,8750000,0,0,2026-12-31\n"
        "Public Equity,60000000,0,0,2026-12-31\n",
    "policy.csv":
        "asset_class,target_pct,min_pct,max_pct\n"
        "Cash,20,0,100\nPublic Equity,80,0,100\n",
    "liquidity.csv":
        "period,expected_inflows,expected_outflows,notes\n"
        "2027-01-10,3000000,0,inflow\n"
        "2027-01-15,0,4000000,outflow\n",
    "managers.csv":
        "manager,asset_class,status,watchlist,update,action,owner,due_date\n"
        "M1,Public Equity,Active,no,ok,none,Team,2027-01-15\n",
    "compliance.csv":
        "exception_id,category,description,policy_limit,observed_value,materiality,status,owner,due_date,source_ref\n"
        "C1,Ops,none,none,none,Low,Closed,Ops,2027-01-15,ref\n",
}


@contextmanager
def running(workspace):
    http = server.make_server(0, workspace)
    thread = threading.Thread(
        target=http.serve_forever, daemon=True
    )
    thread.start()
    try:
        yield http.server_address[1]
    finally:
        http.shutdown()
        http.server_close()
        thread.join()


def request(port, method, path, payload=None):
    conn = http.client.HTTPConnection(
        "127.0.0.1", port, timeout=30
    )
    data = json.dumps(payload).encode() if payload is not None else None
    try:
        conn.request(
            method, path, body=data,
            headers={"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def main():
    assert not SOURCE_CHECKOUT
    version = importlib.metadata.version(
        "cio-portfolio-briefing-agent"
    )
    assert version == cio_agent.__version__
    print("INSTALLED VERSION:", version)
    print("MODULE:", cio_agent.__file__)

    for path in (server.FRONTEND, control.CONFIG, analyst.CONFIG):
        assert path.is_file(), path

    control.load_rules()
    analyst.load_config()

    assert server.DEFAULT_WORKSPACE == (
        Path.home() / "CIO-Control" / "workspace"
    )

    print("PACKAGE RESOURCES: PASS")

    original = Path.cwd()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workspace = root / "workspace"

        os.chdir(root)
        try:
            with running(workspace) as port:
                status, html = request(port, "GET", "/")
                assert status == 200
                assert b"CIO Control" in html
                assert b"const BUNDLED" in html

                print("HTTP FRONTEND: PASS")

                status, raw = request(
                    port, "POST", "/api/run",
                    {"settings": SETTINGS, "files": FILES},
                )
                body = json.loads(raw)
                assert status == 200, body

                run = body["run"]
                opening = run["liquidityOpening"]

                assert opening["cash"] == 8750000
                assert opening["floor"] == 10000000
                assert opening["shortfall"] == 1250000
                assert opening["status"] == "CONSTRAINT"
                assert opening["asOf"] == "2026-12-31"

                print("FINANCIAL REVIEW: PASS")

                folder = Path(body["savedTo"])
                run_file = folder / "run_output.json"
                briefing = folder / "briefing.md"

                assert run_file.is_file()
                assert briefing.is_file()

                digest = hashlib.sha256(
                    run_file.read_bytes()
                ).hexdigest()

                # Contract 3.0, lot 1: the validator is part of the installed product and reads the saved bytes.
                verdict = contract_v3.validate_bytes(run_file.read_bytes())
                assert verdict["state"] == "DATA_QUALITY_CLEARED", verdict
                assert verdict["file_version"] == "2.2.0"
                relabelled = contract_v3.validate({**run, "contractVersion": "3.0.0"})
                assert relabelled["state"] == "REJECTED", relabelled
                assert "EXPOSURE_MISSING" in relabelled["codes"]
                assert contract_v3.main([str(run_file)]) == 0

                print("INSTALLED CONTRACT VALIDATOR: PASS")

                item = next(
                    r for r in run["reviewQueue"]
                    if r["linked"] == "LIQ-OPENING"
                )

                rid = run["reporting"]["runId"]
                route = f"/api/reviews/{rid}/decisions"

                status, raw = request(
                    port, "POST", route,
                    {
                        "item": item["id"],
                        "decision": "DEFER",
                        "author": "Synthetic Evaluator",
                        "comment": "Funding evidence pending",
                    },
                )

                assert status == 201, raw
                assert json.loads(raw)["decided"] == 1

                assert hashlib.sha256(
                    run_file.read_bytes()
                ).hexdigest() == digest

                print("DECISION RECORDING: PASS")

            with running(workspace) as port:
                status, raw = request(
                    port, "GET", f"/api/reviews/{rid}"
                )
                assert status == 200
                assert json.loads(raw)["run"] == run

                status, raw = request(port, "GET", route)
                assert status == 200

                decisions = json.loads(raw)
                assert decisions["decided"] == 1
                assert decisions["chain"]["ok"]

                status, raw = request(
                    port, "GET", "/api/integrity"
                )
                assert status == 200
                assert json.loads(raw)["integrity"]["ok"]

                print("RESTART AND INTEGRITY: PASS")
        finally:
            os.chdir(original)

    print("INSTALLED PRODUCT ACCEPTANCE: PASS")


if __name__ == "__main__":
    main()
