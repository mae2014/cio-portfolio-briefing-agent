"""Security baseline (15 Dec 2026): one test per probed control of docs/security/SECURITY-VALIDATION.md.

A protection that holds is an ordinary test. A confirmed weakness is a strict xfail that states the required behaviour:
it fails today, and the day the weakness is fixed it passes, which fails the suite until the marker is removed and the
control matrix updated. Every write goes to pytest's temporary folder; nothing touches a real workspace.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import socket
import stat
import threading
import zipfile
from pathlib import Path
from unittest import mock

import pytest

from cio_agent import backup as bk
from cio_agent import server
from cio_agent.loader import InputError, load_settings

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = {"institution": "Security baseline (synthetic)", "reporting_period_start": "2026-12-28", "reporting_period_end": "2026-12-31",
            "data_cutoff": "2026-12-31T17:00:00+00:00", "committee_date": "2027-01-04", "currency": "USD", "liquidity_floor": 10000000}
FILES = {
    "portfolio.csv": "asset_class,market_value,period_return_pct,benchmark_return_pct,valuation_asof\n"
                     "Cash,8750000,0,0,2026-12-31\nPublic Equity,60000000,0,0,2026-12-31\n",
    "policy.csv": "asset_class,target_pct,min_pct,max_pct\nCash,20,0,100\nPublic Equity,80,0,100\n",
    "liquidity.csv": "period,expected_inflows,expected_outflows,notes\n2027-01-10,3000000,0,inflow\n",
    "managers.csv": "manager,asset_class,status,watchlist,update,action,owner,due_date\nM1,Public Equity,Active,no,ok,none,Team,2027-01-15\n",
    "compliance.csv": "exception_id,category,description,policy_limit,observed_value,materiality,status,owner,due_date,source_ref\n"
                      "C1,Ops,none,none,none,Low,Closed,Ops,2027-01-15,ref\n",
}
POSIX = os.name == "posix"


@pytest.fixture()
def live(tmp_path):
    srv = server.make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def call(method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        c.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}", **({"Content-Type": "application/json"} if data else {}),
                                                    **(headers or {})})
        r = c.getresponse()
        return r.status, r.read()

    yield call, port, tmp_path / "ws"
    srv.shutdown()
    srv.server_close()


def _review(call):
    status, body = call("POST", "/api/run", {"settings": SETTINGS, "files": FILES})
    assert status == 200, body
    run = json.loads(body)["run"]
    return run["reporting"]["runId"], run["reviewQueue"][0]["id"]


# ---------- protections that hold ----------

def test_cross_site_rebinding_and_form_posts_are_refused(live):
    call, _, _ = live
    rid, item = _review(call)
    decision = {"item": item, "decision": "APPROVE", "author": "x"}
    assert call("POST", f"/api/reviews/{rid}/decisions", decision, {"Origin": "https://evil.example"})[0] == 403
    assert call("GET", "/api/reviews", headers={"Host": "attacker.example"})[0] == 403
    assert call("POST", f"/api/reviews/{rid}/decisions", raw=b"item=x", headers={"Content-Type": "application/x-www-form-urlencoded"})[0] == 415


@pytest.mark.parametrize("path", ["/api/reviews/..%2F..%2Fetc%2Fpasswd", "/api/reviews/../../etc/passwd", "/api/reviews/%2e%2e/decisions"])
def test_review_identifiers_cannot_escape_the_workspace(live, path):
    call, _, _ = live
    assert call("GET", path)[0] == 404


@pytest.mark.skipif(not POSIX, reason="symbolic links need privileges on Windows")
def test_backup_refuses_a_symbolic_link_planted_in_the_workspace(tmp_path):
    ws = tmp_path / "ws"
    server.run_engine(SETTINGS, FILES, ws)
    (tmp_path / "outside.txt").write_text("outside")
    (ws / "reviews" / "link.txt").symlink_to(tmp_path / "outside.txt")
    with pytest.raises(bk.BackupError, match="symbolic link"):
        bk.backup(ws, tmp_path / "b")


def test_provider_key_is_never_written_to_the_workspace(live, monkeypatch):
    call, _, ws = live
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-BASELINE-000000000000")
    _review(call)
    call("GET", "/api/analyst")
    assert not [p for p in ws.rglob("*") if p.is_file() and b"sk-ant-BASELINE" in p.read_bytes()]


def test_configuration_yaml_cannot_construct_objects(tmp_path):
    text = (ROOT / "config" / "example.yaml").read_text(encoding="utf-8")
    path = tmp_path / "c.yaml"
    path.write_text(text + "\nexploit: !!python/object/apply:os.system ['echo pwned']\n", encoding="utf-8")
    with pytest.raises(InputError, match="Cannot read configuration"):
        load_settings(path)


@pytest.mark.skipif(not POSIX, reason="file modes are POSIX")
def test_decision_register_is_private(live):
    call, _, ws = live
    rid, item = _review(call)
    assert call("POST", f"/api/reviews/{rid}/decisions", {"item": item, "decision": "APPROVE", "author": "x"})[0] == 201
    assert stat.S_IMODE((ws / "reviews" / rid / "decisions.jsonl").stat().st_mode) == 0o600


# ---------- confirmed weaknesses: strict xfail until fixed (roadmap item in the reason) ----------

@pytest.mark.xfail(strict=True, reason="R-01 / SR-01: the local API has no credential; any local process can record a decision")
def test_local_api_requires_a_credential(live):
    call, _, _ = live
    rid, item = _review(call)
    status, _ = call("POST", f"/api/reviews/{rid}/decisions", {"item": item, "decision": "APPROVE", "author": "Chief Investment Officer"})
    assert status in (401, 403)


@pytest.mark.skipif(not POSIX, reason="file modes are POSIX")
@pytest.mark.xfail(strict=True, reason="R-06 / SR-02: reviews, inputs and settings follow the umask (0644/0755 observed)")
def test_workspace_files_are_private(live):
    call, _, ws = live
    _review(call)
    loose = [p for p in [ws, *ws.rglob("*")] if stat.S_IMODE(p.stat().st_mode) & 0o077]
    assert not loose, [p.relative_to(ws).as_posix() for p in loose]


@pytest.mark.xfail(strict=True, reason="R-13 / SR-06: a crash while saving leaves a partial review that is listed as saved")
def test_interrupted_save_leaves_no_listed_review(tmp_path):
    ws = tmp_path / "ws"
    real = Path.write_text

    def failing(self, data, *a, **k):
        if self.name == "briefing.md" and str(ws) in str(self):
            raise OSError("simulated power loss")
        return real(self, data, *a, **k)

    with mock.patch.object(Path, "write_text", failing), pytest.raises(OSError):
        server.run_engine(SETTINGS, FILES, ws)
    assert server.list_reviews(ws) == []


@pytest.mark.xfail(strict=True, reason="R-10 / SR-03: no request timeout; an unfinished request holds a thread")
def test_unfinished_request_is_dropped(live):
    _, port, _ = live
    sock = socket.create_connection(("127.0.0.1", port))
    sock.sendall(b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\n")
    sock.settimeout(5)
    try:
        assert sock.recv(1) == b""   # the server closed the connection
    except socket.timeout:
        pytest.fail("connection still held after 5 s")
    finally:
        sock.close()


@pytest.mark.xfail(strict=True, reason="R-11 / SR-04: a deeply nested JSON body gives HTTP 500 instead of 400")
def test_nested_json_body_is_a_clean_refusal(live):
    call, _, ws = live
    status, _ = call("POST", "/api/run", raw=b"[" * 200_000 + b"]" * 200_000)
    assert status == 400 and not list(ws.glob("reviews/*"))


@pytest.mark.xfail(strict=True, reason="R-12 / SR-05: restore has no total size or ratio cap")
def test_restore_caps_what_an_archive_may_write(tmp_path):
    payload = b"\0" * (64 * 1024 * 1024)
    manifest = {"format": bk.FORMAT, "formatVersion": bk.FORMAT_VERSION, "created": "20261215T000000Z", "version": "x",
                "files": [{"path": "zeros.bin", "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}]}
    archive = tmp_path / "bomb.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(bk.PREFIX + "zeros.bin", payload)
        z.writestr(bk.MANIFEST, json.dumps(manifest))
    assert archive.stat().st_size < 1024 * 1024
    with pytest.raises(bk.BackupError):
        bk.restore(archive, tmp_path / "ws")


@pytest.mark.xfail(strict=True, reason="R-07 / SR-12: workspace and backups are plaintext; encryption needs an approved key design")
def test_backup_is_encrypted(tmp_path):
    ws = tmp_path / "ws"
    server.run_engine(SETTINGS, FILES, ws)
    archive = bk.backup(ws, tmp_path / "b")
    with zipfile.ZipFile(archive) as z:
        assert not any(b"Cash,8750000" in z.read(n) for n in z.namelist())

