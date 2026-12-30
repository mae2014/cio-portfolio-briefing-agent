"""Local workspace server: client-data mode, request checks and local-only access."""

from __future__ import annotations

import http.client
import json
import shutil
import threading
from pathlib import Path

import pytest
from declared_dates import declared

from cio_agent.cli import main as engine
from cio_agent.server import CSV_FILES, RequestError, make_server, run_engine

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
SETTINGS = {
    "institution": "Test Office", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13",
    "data_cutoff": "2026-11-13T17:00:00+03:00", "committee_date": "2026-11-17", "currency": "usd",
    "liquidity_floor": 5000000, "max_asset_class_concentration_pct": 45, "allocation_watch_buffer_pp": 1,
    "max_valuation_age_days": 7, "cash_asset_class": "Cash", "allocation_decision_owner": "Investment Committee",
    "standard_stress": True, "source_dates": declared("2026-11-13"),
}


def files() -> dict[str, str]:
    return {name: (SAMPLE / name).read_text(encoding="utf-8") for name in CSV_FILES}


def test_client_files_run_end_to_end_and_match_the_sample_figures():
    status, body = run_engine(SETTINGS, files())
    assert status == 200 and body["ok"], body
    run = body["run"]
    assert run["reporting"]["institution"] == "Test Office"
    assert run["reporting"]["currency"] == "USD"
    assert run["reporting"]["datasetType"] == "client_unverified"
    assert run["reporting"]["sourceVerifiedClaim"] is False
    assert [e["id"] for e in run["exceptions"]][:2] == ["ALLOC-PRIVATE-EQUITY", "LIQ-2026-11-17"]
    assert "Sample data: invented figures" not in body["briefing"]
    assert "Values in the files are not verified against custodians." in body["briefing"]


def test_engine_refusal_is_returned_not_raised():
    bad = files()
    bad["policy.csv"] = bad["policy.csv"].replace("Public Equity,40,35,45", "Public Equity,41,35,45")
    status, body = run_engine(SETTINGS, bad)
    assert status == 422 and body["ok"] is False
    assert "100%" in body["error"]


@pytest.mark.parametrize("mutate, message", [
    (lambda s, f: f.pop("policy.csv"), "Missing file"),
    (lambda s, f: f.update({"evil.sh": "x"}), "Unexpected file"),
    (lambda s, f: s.update({"data_cutoff": "2026-11-13T17:00:00"}), "timezone"),
    (lambda s, f: s.update({"liquidity_floor": -1}), "out of range"),
    (lambda s, f: s.update({"committee_date": "17/11/2026"}), "date"),
])
def test_bad_requests_are_rejected_before_the_engine(mutate, message):
    s, f = dict(SETTINGS), files()
    mutate(s, f)
    with pytest.raises(RequestError, match=message):
        run_engine(s, f)


def test_cli_still_refuses_client_data_without_the_explicit_flag(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(SAMPLE, data)
    manifest = json.loads((data / "data_manifest.json").read_text())
    manifest["classification"] = "CONFIDENTIAL"
    for rec in manifest["files"].values():
        rec["classification"] = "CONFIDENTIAL"
    (data / "data_manifest.json").write_text(json.dumps(manifest))
    args = ["--config", str(ROOT / "config/example.yaml"), "--data-dir", str(data), "--output", str(tmp_path / "b.md")]
    assert engine(args) == 2
    # With the flag, a synthetic_demo meta.json on CONFIDENTIAL data is still refused (types must agree).
    assert engine([*args, "--allow-client-data"]) == 2


@pytest.fixture()
def server(tmp_path):
    srv = make_server(0, tmp_path / "ws")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def request(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    data = json.dumps(body).encode() if body is not None else None
    h = {"Host": f"127.0.0.1:{port}", **({"Content-Type": "application/json"} if data else {}), **(headers or {})}
    conn.request(method, path, body=data, headers=h)
    r = conn.getresponse()
    return r.status, r.read()


def test_http_health_and_run(server):
    status, raw = request(server, "GET", "/api/health")
    assert status == 200 and json.loads(raw)["mode"] == "local"
    status, raw = request(server, "POST", "/api/run", {"settings": SETTINGS, "files": files()})
    assert status == 200 and json.loads(raw)["ok"] is True


def test_http_refuses_foreign_origin_and_host(server):
    status, _ = request(server, "POST", "/api/run", {"settings": SETTINGS, "files": files()}, {"Origin": "https://evil.example"})
    assert status == 403
    status, _ = request(server, "GET", "/api/health", headers={"Host": "attacker.example"})
    assert status == 403


def test_cli_accepts_serve_as_documented():
    from unittest import mock

    from cio_agent import server
    with mock.patch.object(server, "make_server") as ms, mock.patch.object(server.webbrowser, "open"):
        ms.return_value.serve_forever.side_effect = KeyboardInterrupt
        assert server.main(["serve", "--port", "0", "--no-browser"]) == 0
        assert server.main(["--port", "0", "--no-browser"]) == 0


def test_successful_review_is_saved_listed_and_reopened(server):
    status, raw = request(server, "POST", "/api/run", {"settings": SETTINGS, "files": files()})
    body = json.loads(raw)
    folder = Path(body["savedTo"])
    assert (folder / "run_output.json").exists() and (folder / "briefing.md").exists()
    # Lot 3: the five files, meta.json and data_manifest.json are kept as the exact bytes the engine read (section 6.5)
    assert sorted(p.name for p in (folder / "inputs").iterdir()) == sorted([*CSV_FILES, "meta.json", "data_manifest.json"])
    sent = files()
    assert all((folder / "inputs" / name).read_bytes() == sent[name].encode("utf-8") for name in CSV_FILES)
    from cio_agent import contract_v3
    assert contract_v3.validate_bytes((folder / "run_output.json").read_bytes(), folder / "inputs")["sourceCheck"] == "MATCH"
    status, raw = request(server, "GET", "/api/reviews")
    reviews = json.loads(raw)["reviews"]
    assert len(reviews) == 1 and reviews[0]["institution"] == "Test Office"
    status, raw = request(server, "GET", f"/api/reviews/{reviews[0]['id']}")
    assert status == 200 and json.loads(raw)["run"]["reporting"]["runId"] == reviews[0]["id"]


def test_failed_run_saves_nothing(server, tmp_path):
    bad = files()
    bad["policy.csv"] = bad["policy.csv"].replace("Public Equity,40,35,45", "Public Equity,41,35,45")
    status, _ = request(server, "POST", "/api/run", {"settings": SETTINGS, "files": bad})
    assert status == 422
    assert json.loads(request(server, "GET", "/api/reviews")[1])["reviews"] == []


@pytest.mark.parametrize("rid", ["..%2F..%2Fetc", "../x", "20261122T000000Z-zzzzzzzzzzzz"])
def test_review_ids_cannot_escape_the_workspace(server, rid):
    status, _ = request(server, "GET", f"/api/reviews/{rid}")
    assert status == 404


def test_security_headers_and_no_version_disclosure(server):
    conn = http.client.HTTPConnection("127.0.0.1", server, timeout=10)
    conn.request("GET", "/", headers={"Host": f"127.0.0.1:{server}"})
    r = conn.getresponse()
    r.read()
    csp = r.getheader("Content-Security-Policy")
    assert "frame-ancestors 'none'" in csp and "'sha256-" in csp and "unsafe-eval" not in csp
    assert "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
    assert r.getheader("X-Frame-Options") == "DENY"
    assert "Python" not in (r.getheader("Server") or "")
