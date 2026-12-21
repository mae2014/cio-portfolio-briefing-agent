"""Security baseline, concurrency (16 Dec 2026): what simultaneous writers do to the registers and the workspace.

Every write goes to pytest's temporary folder. These are protection tests: they pass today and must keep passing.
"""

from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from test_security_baseline import FILES, SETTINGS, live  # noqa: F401  (fixture)

from cio_agent import backup as bk
from cio_agent import server
from cio_agent.decisions import verify_chain
from cio_agent.integrity import check_workspace

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ("APPROVE", "REJECT", "DEFER", "ESCALATE")
SESSIONS: dict[int, dict[str, str]] = {}   # servers started in another process (not registered here)


def _post(port, path, body):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    c.request("POST", path, body=json.dumps(body).encode(), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", **SESSIONS.get(port, live_session.headers(port))})
    r = c.getresponse()
    return r.status, r.read()


def _review(port):
    status, body = _post(port, "/api/run", {"settings": SETTINGS, "files": FILES})
    assert status == 200, body
    run = json.loads(body)["run"]
    return run["reporting"]["runId"], [i["id"] for i in run["reviewQueue"]]


def test_simultaneous_decisions_on_one_review_keep_one_valid_chain(live):  # noqa: F811
    _, port, ws = live
    rid, items = _review(port)
    bodies = [{"item": items[i % len(items)], "decision": DECISIONS[i % 4], "author": f"Reviewer {i}", "comment": f"c{i}"} for i in range(60)]
    with ThreadPoolExecutor(max_workers=20) as pool:
        statuses = list(pool.map(lambda b: _post(port, f"/api/reviews/{rid}/decisions", b)[0], bodies))
    assert set(statuses) == {201}, statuses
    state = verify_chain(ws / "reviews" / rid, set(items))
    assert state["ok"] and state["count"] == 60
    assert check_workspace(ws)["ok"]


@pytest.mark.skipif(os.name != "posix", reason="cross-process file locks are POSIX (Windows: one server per workspace is assumed)")
def test_two_server_processes_on_one_workspace_keep_one_valid_chain(tmp_path):
    ws = tmp_path / "ws"
    srv = server.make_server(0, ws)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port_a = srv.server_address[1]
    rid, items = _review(port_a)
    code = ("import sys; from cio_agent import server; s = server.make_server(0, sys.argv[1]); "
            "print(s.server_address[1], s.sessions.new_code(), flush=True); s.serve_forever()")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")}
    other = subprocess.Popen([sys.executable, "-c", code, str(ws)], stdout=subprocess.PIPE, text=True, env=env)
    try:
        port_b, launch = other.stdout.readline().split()
        port_b = int(port_b)
        SESSIONS[port_b] = {"X-CIO-Session": live_session.exchange(port_b, launch)}   # the other process's own session
        bodies = [((port_a, port_b)[i % 2], {"item": items[i % len(items)], "decision": DECISIONS[i % 4], "author": f"R{i}",
                                                     "comment": f"probe {i}"}) for i in range(40)]
        with ThreadPoolExecutor(max_workers=16) as pool:
            statuses = list(pool.map(lambda pb: _post(pb[0], f"/api/reviews/{rid}/decisions", pb[1])[0], bodies))
    finally:
        other.terminate()
        other.wait(10)
        srv.shutdown()
        srv.server_close()
    assert set(statuses) == {201}, statuses
    state = verify_chain(ws / "reviews" / rid, set(items))
    assert state["ok"] and state["count"] == 40


def test_simultaneous_runs_each_save_one_complete_review(live):  # noqa: F811
    _, port, ws = live
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: _post(port, "/api/run", {"settings": SETTINGS, "files": FILES}), range(8)))
    assert [s for s, _ in results] == [200] * 8
    ids = {json.loads(b)["run"]["reporting"]["runId"] for _, b in results}
    assert len(ids) == 8
    for rid in ids:
        folder = ws / "reviews" / rid
        assert {"run_output.json", "briefing.md", "settings.json"} <= {p.name for p in folder.iterdir()}
    assert len(server.list_reviews(ws)) == 8


def test_backup_during_decisions_is_consistent_or_refused(live, tmp_path):  # noqa: F811
    _, port, ws = live
    rid, items = _review(port)
    stop = threading.Event()

    written = []

    def writer():
        i = 0
        while not stop.is_set():
            status, _ = _post(port, f"/api/reviews/{rid}/decisions", {"item": items[i % len(items)], "decision": "DEFER", "author": "W",
                                                                      "comment": "probe"})
            written.append(status)
            i += 1

    t = threading.Thread(target=writer)
    t.start()
    outcomes = []
    try:
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and len(outcomes) < 6:
            try:
                outcomes.append(("ok", bk.backup(ws, tmp_path / f"b{len(outcomes)}")))
            except bk.BackupError as exc:
                outcomes.append(("refused", str(exc)))
            time.sleep(0.05)
    finally:
        stop.set()
        t.join()
    archives = [a for kind, a in outcomes if kind == "ok"]
    for refusal in (r for kind, r in outcomes if kind == "refused"):
        assert "changed during the backup" in refusal or "already exists" in refusal
    for n, archive in enumerate(archives):     # every archive that was written restores to a workspace whose chains verify
        target = tmp_path / f"restored{n}"
        bk.restore(archive, target)
        assert check_workspace(target)["ok"]
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
    assert outcomes and written and set(written) == {201}   # the writer really wrote while backups ran
