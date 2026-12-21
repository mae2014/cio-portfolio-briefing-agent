"""Package A (runtime and persistence hardening): acceptance tests beyond the five baseline weaknesses it resolves.

Every write goes to pytest's temporary folder; nothing touches a real workspace.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import socket
import stat
import threading
import time
import zipfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from test_security_baseline import FILES, SETTINGS

from cio_agent import backup as bk
from cio_agent import safeio, server

POSIX = os.name == "posix"


def _serve(tmp_path, **limits):
    srv = server.make_server(0, tmp_path / "ws")
    for key, value in limits.items():
        setattr(srv, key, value)
    if "max_connections" in limits:
        srv._slots = threading.BoundedSemaphore(limits["max_connections"])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def _call(port, method, path, body=None, raw=None, timeout=30):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    c.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}", **live_session.headers(port), **({"Content-Type": "application/json"} if data else {})})
    r = c.getresponse()
    return r.status, r.read()


@pytest.fixture()
def live(tmp_path):
    srv, port = _serve(tmp_path)
    yield port, tmp_path / "ws"
    srv.shutdown()
    srv.server_close()


# ---------- filesystem protection ----------

@pytest.mark.skipif(not POSIX, reason="file modes are POSIX")
def test_private_from_creation_whatever_the_umask(tmp_path):
    old = os.umask(0)
    try:
        ws = tmp_path / "ws"
        server.run_engine(SETTINGS, FILES, ws)
        srv = server.make_server(0, ws)
        srv.server_close()
    finally:
        os.umask(old)
    for p in [ws, *ws.rglob("*")]:
        mode = stat.S_IMODE(p.stat().st_mode)
        assert mode == (safeio.PRIVATE_DIR if p.is_dir() else safeio.PRIVATE_FILE), (p, oct(mode))


@pytest.mark.skipif(not POSIX, reason="symbolic links need privileges on Windows")
def test_link_inside_the_workspace_is_never_followed(tmp_path):
    ws, outside = tmp_path / "ws", tmp_path / "outside"
    ws.mkdir()
    outside.mkdir()
    (ws / "reviews").symlink_to(outside)
    with pytest.raises(safeio.UnsafePath):
        server.run_engine(SETTINGS, FILES, ws)
    assert not list(outside.iterdir())


@pytest.mark.skipif(not POSIX, reason="file modes are POSIX")
def test_fix_permissions_reports_then_fixes_and_stays_inside(tmp_path):
    ws, outside = tmp_path / "ws", tmp_path / "outside.txt"
    server.run_engine(SETTINGS, FILES, ws)
    outside.write_text("not mine to change")
    os.chmod(outside, 0o644)
    folder = next((ws / "reviews").iterdir())
    os.chmod(folder / "briefing.md", 0o644)
    os.chmod(folder, 0o755)
    (folder / "link").symlink_to(outside)
    assert set(safeio.loose_modes(ws)) == {folder.relative_to(ws).as_posix(), (folder / "briefing.md").relative_to(ws).as_posix()}
    changes = safeio.fix_permissions(ws)
    assert len(changes) == 2 and all("->" in c for c in changes)
    assert safeio.loose_modes(ws) == []
    assert stat.S_IMODE(outside.stat().st_mode) == 0o644          # the link was not followed


@pytest.mark.skipif(POSIX, reason="Windows ACL")
def test_windows_workspace_acl_is_private(tmp_path):
    srv = server.make_server(0, tmp_path / "ws")
    srv.server_close()
    assert safeio.acl_problems(tmp_path / "ws") == []
    sids = {sid for sid, kind in safeio.acl_entries(tmp_path / "ws") if kind == "Allow"}
    assert sids and sids <= {safeio._current_sid(), safeio.SYSTEM_SID, safeio.ADMINS_SID}


# ---------- atomic persistence ----------

STEPS = ["run_output.json", "briefing.md", "settings.json", *server.CSV_FILES]


@pytest.mark.parametrize("step", [*STEPS, "sync", "rename"])
def test_failure_at_each_save_step_lists_nothing_and_keeps_the_evidence(tmp_path, step):
    ws = tmp_path / "ws"
    real_write, real_sync, real_rename = safeio.write_private, safeio._full_sync, os.rename

    def write(path, data, *a, **k):
        if Path(path).name == step:
            raise OSError("simulated failure")
        return real_write(path, data, *a, **k)

    def sync(fd):
        if step == "sync":
            raise OSError("simulated failure")
        return real_sync(fd)

    def rename(a, b):
        if step == "rename" and safeio.STAGING in str(a):
            raise OSError("simulated failure")
        return real_rename(a, b)

    with mock.patch.object(safeio, "write_private", write), mock.patch.object(safeio, "_full_sync", sync), \
            mock.patch.object(safeio.os, "rename", rename), pytest.raises(OSError):
        server.run_engine(SETTINGS, FILES, ws)
    assert server.list_reviews(ws) == []
    left = safeio.incomplete(ws)
    assert len(left) == 1 and left[0]["path"].startswith("reviews/" + safeio.STAGING)
    assert (ws / left[0]["path"]).is_dir()


def test_incomplete_save_is_reported_by_verify_and_not_archived(tmp_path, capsys):
    ws = tmp_path / "ws"
    server.run_engine(SETTINGS, FILES, ws)
    with mock.patch.object(safeio, "write_private", side_effect=OSError("disk full")), pytest.raises(OSError):
        server.run_engine(SETTINGS, FILES, ws)
    assert server.main(["verify", "--workspace", str(ws)]) == 0
    out = capsys.readouterr().out
    assert "Incomplete save (nothing listed, kept for diagnosis): reviews/.incoming-" in out
    archive = bk.backup(ws, tmp_path / "b")
    with zipfile.ZipFile(archive) as z:
        assert not any(safeio.STAGING in n for n in z.namelist())
    assert len(safeio.incomplete(ws)) == 1


def test_publication_never_replaces_an_existing_folder(tmp_path):
    root = tmp_path / "ws"
    safeio.private_root(root)
    final = root / "reviews" / "r1"
    with safeio.publish_folder(root, final) as staging:
        safeio.write_private(staging / "a.txt", "first")
    with pytest.raises(safeio.AlreadyPublished), safeio.publish_folder(root, final) as staging:
        safeio.write_private(staging / "a.txt", "second")
    assert (final / "a.txt").read_text() == "first"
    empty = root / "reviews" / "r2"
    with pytest.raises(safeio.AlreadyPublished):
        with safeio.publish_folder(root, root / "reviews" / "r2") as staging:
            empty.mkdir()                     # appears while the review is being written
            safeio.write_private(staging / "a.txt", "x")
    assert list(empty.iterdir()) == []


def test_concurrent_publications_of_one_folder_keep_exactly_one(tmp_path):
    root = tmp_path / "ws"
    safeio.private_root(root)
    final, outcomes, gate = root / "reviews" / "same", [], threading.Barrier(8)

    def publish(n):
        gate.wait()
        try:
            with safeio.publish_folder(root, final) as staging:
                safeio.write_private(staging / "who.txt", str(n))
            outcomes.append(("ok", n))
        except safeio.AlreadyPublished:
            outcomes.append(("refused", n))

    threads = [threading.Thread(target=publish, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    winners = [n for kind, n in outcomes if kind == "ok"]
    assert len(winners) == 1 and len(outcomes) == 8
    assert (final / "who.txt").read_text() == str(winners[0])


# ---------- network protection ----------

def test_slow_request_headers_hit_the_deadline(tmp_path):
    srv, port = _serve(tmp_path, header_deadline=1.5)
    try:
        sock = socket.create_connection(("127.0.0.1", port))
        start = time.monotonic()
        sock.settimeout(10)
        closed = False
        for ch in b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Slow: " + b"a" * 40:
            try:
                sock.sendall(bytes([ch]))
            except OSError:
                closed = True
                break
            time.sleep(0.2)                                  # each byte well inside the idle timeout
        if not closed:
            assert sock.recv(1) == b""
        assert time.monotonic() - start < 9
        sock.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_slow_body_is_answered_408(tmp_path):
    srv, port = _serve(tmp_path, body_deadline=1)
    try:
        sock = socket.create_connection(("127.0.0.1", port))
        sock.sendall(f"POST /api/run HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n"
                     f"X-CIO-Session: {live_session.token(port)}\r\n"
                     f"Content-Length: 1000\r\n\r\n{{".encode())
        sock.settimeout(10)
        reply = sock.recv(200)
        assert reply.startswith(b"HTTP/1.0 408") or reply.startswith(b"HTTP/1.1 408")
        sock.close()
        assert not list((tmp_path / "ws").glob("reviews/*"))
    finally:
        srv.shutdown()
        srv.server_close()


def test_connections_beyond_the_limit_get_503_and_slots_come_back(tmp_path):
    srv, port = _serve(tmp_path, max_connections=4, idle_timeout=2)
    try:
        held = [socket.create_connection(("127.0.0.1", port)) for _ in range(4)]
        time.sleep(0.3)
        extra = socket.create_connection(("127.0.0.1", port))
        extra.settimeout(5)
        assert extra.recv(64).startswith(b"HTTP/1.1 503")
        extra.close()
        for s in held:
            s.close()
        time.sleep(0.5)
        for _ in range(8):                                    # every slot was released, including after errors
            assert _call(port, "GET", "/api/health")[0] == 200
            assert _call(port, "POST", "/api/run", raw=b"{")[0] == 400
    finally:
        srv.shutdown()
        srv.server_close()


def test_long_processing_is_not_cut_by_the_timeouts(tmp_path):
    srv, port = _serve(tmp_path, idle_timeout=1, header_deadline=1, body_deadline=1)
    real = server.run_engine

    def slow(*a, **k):
        time.sleep(2.5)                                       # longer than every network limit
        return real(*a, **k)

    try:
        with mock.patch.object(server, "run_engine", slow):
            status, body = _call(port, "POST", "/api/run", {"settings": SETTINGS, "files": FILES})
        assert status == 200 and json.loads(body)["ok"]
    finally:
        srv.shutdown()
        srv.server_close()


# ---------- JSON validation ----------

BAD = [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":-Infinity}', b"[" * 65 + b"]" * 65, b"\xff", b"{"]


@pytest.mark.parametrize("raw", BAD)
def test_bad_json_is_refused_cleanly(raw):
    with pytest.raises(ValueError):
        server.parse_body(raw)
    with pytest.raises(ValueError):
        server.parse_body(raw, exact=True)


def test_float_overflow_is_refused_and_exact_amounts_stay_exact():
    with pytest.raises(ValueError):
        server.parse_body(b'{"a":1e999}')
    value = server.parse_body(b'{"floor":10000000.10,"pct":0.1}', exact=True)
    assert value == {"floor": Decimal("10000000.10"), "pct": Decimal("0.1")} and all(type(v) is Decimal for v in value.values())
    assert server.parse_body(b"[" * 64 + b"]" * 64) is not None


@pytest.mark.parametrize("route", ["/api/run", "/api/analyst/consent", "decisions", "analyst"])
@pytest.mark.parametrize("raw", [b'{"a":1,"a":2}', b'{"a":NaN}', b"[" * 5000 + b"]" * 5000])
def test_every_route_answers_400_to_bad_json(live, route, raw):
    port, ws = live
    if route in ("decisions", "analyst"):
        status, body = _call(port, "POST", "/api/run", {"settings": SETTINGS, "files": FILES})
        route = f"/api/reviews/{json.loads(body)['run']['reporting']['runId']}/{route}"
    status, _ = _call(port, "POST", route, raw=raw)
    assert status == 400


# ---------- archive protection ----------

def _archive(tmp_path, entries, name="a.zip", sizes=None):
    manifest = {"format": bk.FORMAT, "formatVersion": bk.FORMAT_VERSION, "created": "20261216T000000Z", "version": "x",
                "files": [{"path": p, "size": (sizes or {}).get(p, len(d)), "sha256": hashlib.sha256(d).hexdigest()} for p, d in entries]}
    path = tmp_path / name
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for p, d in entries:
            z.writestr(bk.PREFIX + p, d)
        z.writestr(bk.MANIFEST, json.dumps(manifest))
    return path


@pytest.mark.parametrize("entries", [
    [("reviews/A.txt", b"1"), ("reviews/a.txt", b"2")],                 # same name ignoring case
    [("café.txt", b"1"), ("café.txt", b"2")],                # same name in another Unicode form
    [("x", b"1"), ("x/y", b"2")],                                       # a file that is also a folder
    [("CON.txt", b"1")], [("aux", b"1")], [("a.", b"1")],                # unsafe on Windows
])
def test_colliding_or_platform_unsafe_paths_are_refused(tmp_path, entries):
    with pytest.raises(bk.BackupError):
        bk.restore(_archive(tmp_path, entries), tmp_path / "ws")
    assert not (tmp_path / "ws").exists()


def test_restore_limits_size_ratio_and_free_space(tmp_path):
    data = os.urandom(4096)
    small = _archive(tmp_path, [("f.bin", data)])
    with pytest.raises(bk.BackupError, match="restore limit"):
        bk.restore(small, tmp_path / "ws", max_bytes=1000)
    with mock.patch.object(bk.shutil, "disk_usage", return_value=mock.Mock(free=4096)), \
            pytest.raises(bk.BackupError, match="free space"):
        bk.restore(small, tmp_path / "ws")
    bomb = _archive(tmp_path, [("z.bin", b"\0" * 3_000_000)], "bomb.zip")
    with pytest.raises(bk.BackupError, match="expands more than"):
        bk.restore(bomb, tmp_path / "ws")
    assert not (tmp_path / "ws").exists() and not list(tmp_path.glob(".cio-restore-*"))


def test_declared_size_must_match_the_archive_entry(tmp_path):
    with pytest.raises(bk.BackupError, match="altered"):
        bk.restore(_archive(tmp_path, [("f.bin", b"abc")], sizes={"f.bin": 2}), tmp_path / "ws")


def test_failed_restore_leaves_the_existing_workspace_untouched(tmp_path):
    ws = tmp_path / "ws"
    server.run_engine(SETTINGS, FILES, ws)
    before = {p.relative_to(ws).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in ws.rglob("*") if p.is_file()}
    bad = _archive(tmp_path, [("reviews/A.txt", b"1"), ("reviews/a.txt", b"2")])
    with pytest.raises(bk.BackupError):
        bk.restore(bad, ws, force=True)
    after = {p.relative_to(ws).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in ws.rglob("*") if p.is_file()}
    assert after == before and not list(tmp_path.glob("ws.before-restore-*"))


@pytest.mark.skipif(not POSIX, reason="file modes are POSIX")
def test_backup_and_restored_workspace_are_private(tmp_path):
    ws = tmp_path / "ws"
    server.run_engine(SETTINGS, FILES, ws)
    archive = bk.backup(ws, tmp_path / "b")
    assert stat.S_IMODE(archive.stat().st_mode) == 0o600 and stat.S_IMODE((tmp_path / "b").stat().st_mode) == 0o700
    bk.restore(archive, tmp_path / "ws2")
    assert safeio.loose_modes(tmp_path / "ws2") == []
