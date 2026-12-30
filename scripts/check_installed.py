"""End-to-end acceptance of an installed wheel, without source imports."""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import importlib.metadata
import io
import json
import os
import shutil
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
    # Each file other than portfolio.csv (dated by its valuation_asof) declares the date at which it was accurate: an
    # undated one would give a marked review that cannot be cleared (contract 3.0, section 3.4).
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

                # Contract 3.0: the validator is part of the installed product and reads the saved bytes. Lot 3: the
                # engine writes 3.0.0, and its saved inputs are re-read (section 6.5).
                verdict = contract_v3.validate_bytes(run_file.read_bytes(), folder / "inputs")
                assert verdict["state"] == "DATA_QUALITY_CLEARED", verdict
                assert (verdict["file_version"], verdict["sourceCheck"]) == ("3.0.0", "MATCH"), verdict
                with contextlib.redirect_stdout(io.StringIO()):
                    assert contract_v3.main([str(run_file), "--data", str(folder / "inputs")]) == 0
                # A changed byte in one saved input: SOURCE_MISMATCH (copied first: the saved review stays intact).
                altered = root / "altered-inputs"
                shutil.copytree(folder / "inputs", altered)
                policy = (altered / "policy.csv").read_bytes()
                (altered / "policy.csv").write_bytes(policy[:-2] + bytes([policy[-2] ^ 1]) + policy[-1:])
                mismatch = contract_v3.validate_bytes(run_file.read_bytes(), altered)
                assert (mismatch["state"], mismatch["stage"], mismatch["codes"], mismatch["sourceCheck"]) == \
                    ("REJECTED", "9", ["SOURCE_MISMATCH"], "MISMATCH"), mismatch
                # Lot 1's check, kept on a 2.2 file (no longer the engine's): relabelled 3.0.0, it is rejected at stage 3.
                cleared_22 = json.loads((CASES / "cleared-2.2.0.json").read_text(encoding="utf-8"))
                relabelled = contract_v3.validate({**cleared_22, "contractVersion": "3.0.0"})
                assert (relabelled["state"], relabelled["stage"], relabelled["codes"]) == (
                    "REJECTED", "3", ["EXPOSURE_MISSING", "FRESHNESS_SELECTOR_INVALID", "STRUCTURE"]), relabelled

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

                # Contract 3.0, lot 2 (spec 3.4, group 18): the approval gate of the installed package. Lot 3: the
                # engine's review is a cleared 3.0.0 one, so APPROVE is recorded (it was refused while it wrote 2.2.0).
                status, raw = request(port, "POST", route, {"item": item["id"], "decision": "APPROVE",
                                                            "author": "Synthetic Evaluator", "comment": ""})
                assert status == 201, raw
                assert hashlib.sha256(run_file.read_bytes()).hexdigest() == digest
                status, raw = request(port, "GET", route)
                body = json.loads(raw)
                # "decided" counts items with a current decision: DEFER then APPROVE on one item is one item decided,
                # two records, the current one APPROVE.
                assert (body["decided"], len(body["decisions"])) == (1, 2), body
                current = next(r for r in body["decisions"] if r["seq"] == body["current"][item["id"]])
                assert current["decision"] == "APPROVE", current

            check_approval_gate(root)
        finally:
            os.chdir(original)

    print("INSTALLED PRODUCT ACCEPTANCE: PASS")


CASES = Path(__file__).resolve().parents[1] / "contract" / "cases" / "approval"
GATE_RUN_ID = "20261229T000000Z-0000000000a1"


def check_approval_gate(root):
    """Group 18 and the verify part of group 20 (c), with the installed package only (synthetic run files)."""
    import contextlib
    import io
    import shutil

    from cio_agent import decisions, ledger
    from cio_agent.integrity import check_workspace

    not_cleared = ["blocked-3.0.0.json", "rejected-c07-3.0.0.json", "rejected-input-set-3.0.0.json",
                   "unreadable-nan.json", "unreadable-truncated.json", "unsupported-2.3.0.json",
                   "rejected-2.2.0.json", "cleared-2.2.0.json"]
    items = {"RE-01", "RE-02", "RE-03", "RE-04"}

    def ask(decision, item="RE-01"):
        return decisions.parse_request({"item": item, "decision": decision, "author": "Synthetic Evaluator",
                                        "comment": "" if decision == "APPROVE" else "Synthetic remediation"}, items)

    def fresh(name):
        workspace = root / ("gate-" + name)
        folder = workspace / "reviews" / GATE_RUN_ID
        folder.mkdir(parents=True)
        shutil.copyfile(CASES / name, folder / "run_output.json")
        return workspace, folder

    def verify(workspace):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = server.main(["verify", "--workspace", str(workspace)])
        return code, out.getvalue()

    for name in not_cleared:
        workspace, folder = fresh(name)
        try:
            decisions.append_decision(folder, ask("APPROVE"), items)
            raise AssertionError(f"APPROVE accepted on {name}")
        except decisions.ReviewNotCleared as exc:
            assert exc.code == "REVIEW_NOT_CLEARED"
        with running(workspace) as port:
            status, raw = request(port, "POST", f"/api/reviews/{GATE_RUN_ID}/decisions",
                                  {"item": "RE-01", "decision": "APPROVE", "author": "Synthetic Evaluator", "comment": ""})
        assert status == 409, (name, raw)
        assert not (folder / decisions.FILENAME).exists(), name
        if name.startswith("unreadable"):
            try:
                decisions.append_decision(folder, ask("DEFER"), items)
                raise AssertionError(f"DEFER accepted on {name}")
            except decisions.RunFileUnreadable:
                pass
        else:
            for decision in ("DEFER", "REJECT", "ESCALATE"):
                decisions.append_decision(folder, ask(decision), items)

    workspace, folder = fresh("cleared-3.0.0.json")
    for decision in ("APPROVE", "DEFER", "REJECT", "ESCALATE"):
        decisions.append_decision(folder, ask(decision), items)
    print("APPROVAL GATE (GROUP 18): PASS")

    for name, code, exit_code in (("cleared-2.2.0.json", "APPROVED_UNDER_2X", 0), ("blocked-3.0.0.json", "APPROVED_NOT_CLEARED", 1)):
        workspace, folder = fresh_named(root, name)

        def build(earlier, folder=folder):
            return {**ask("APPROVE"), "authorStatus": "SELF_DECLARED", "recordedAt": "2026-12-29T10:00:00+00:00",
                    "supersedes": None, "anchors": decisions.anchors(folder)}
        ledger.append(folder / decisions.FILENAME, build, decisions._check(items))
        state = check_workspace(workspace)
        assert state["ok"] and [i["code"] for i in state["ineligible"]] == [code], state
        result, out = verify(workspace)
        assert result == exit_code and f"line 1, item RE-01: {code}" in out and "Verified" not in out, out
        assert "Approvals without effect: 1" in out.strip().splitlines()[-1], out
    print("VERIFY NAMES EVERY APPROVAL WITHOUT EFFECT: PASS")


def fresh_named(root, name):
    import shutil
    workspace = root / ("verify-" + name)
    folder = workspace / "reviews" / GATE_RUN_ID
    folder.mkdir(parents=True)
    shutil.copyfile(CASES / name, folder / "run_output.json")
    return workspace, folder


if __name__ == "__main__":
    main()
