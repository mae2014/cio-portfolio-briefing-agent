"""Package B1 (SEC-001): local API sessions.

Binding, Host and Origin checks are not authentication; these tests prove the credential itself:
one-time launch codes, server-side idle and absolute expiry, revocation, replay and restart.
"""

from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import live_session
import pytest

from cio_agent import server, session
from cio_agent.session import Sessions

ROOT = Path(__file__).resolve().parents[1]
ROUTES = [("GET", "/api/health"), ("GET", "/api/reviews"), ("GET", "/api/integrity"), ("GET", "/api/analyst"),
          ("GET", "/api/reviews/20260101T000000Z-abcdef123456"), ("GET", "/api/reviews/x/decisions"),
          ("POST", "/api/run"), ("POST", "/api/reviews/x/decisions"), ("POST", "/api/analyst/consent"),
          ("POST", "/api/analyst/x")]


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture(scope="module")
def browser():
    playwright_api = pytest.importorskip("playwright.sync_api")   # only the page test needs a browser
    with playwright_api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture()
def live(tmp_path):
    srv = server.make_server(0, tmp_path / "ws")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def call(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    data = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}",
                                                **({"Content-Type": "application/json"} if data else {}), **(headers or {})})
    r = c.getresponse()
    raw = r.read()
    c.close()
    return r.status, json.loads(raw) if raw[:1] == b"{" else raw


# ---------- the session store ----------

def test_a_launch_code_works_once():
    s = Sessions()
    code = s.new_code()
    token = s.exchange(code)
    assert token and s.check(token)
    assert s.exchange(code) is None


def test_a_launch_code_expires():
    clock = Clock()
    s = Sessions(clock)
    code = s.new_code()
    clock.now += session.LAUNCH_TTL
    assert s.exchange(code) is None


def test_a_wrong_code_spends_nothing_else_and_opens_nothing():
    s = Sessions()
    code = s.new_code()
    for bad in (None, 1, "", "x" * 15, "x" * 65, code + "a", code.upper() if code != code.upper() else code + "A"):
        assert s.exchange(bad) is None
    assert s.exchange(code)        # the real code is still usable once


def test_idle_and_absolute_expiry_are_enforced_by_the_server():
    clock = Clock()
    s = Sessions(clock)
    token = s.exchange(s.new_code())
    clock.now += session.IDLE_TIMEOUT - 1
    assert s.check(token)                      # activity restarts the idle clock
    clock.now += session.IDLE_TIMEOUT - 1
    assert s.check(token)
    clock.now += session.IDLE_TIMEOUT
    assert not s.check(token)                  # idle
    token = s.exchange(s.new_code())
    for _ in range(int(session.ABSOLUTE_TIMEOUT // (session.IDLE_TIMEOUT / 2)) + 1):
        clock.now += session.IDLE_TIMEOUT / 2
        s.check(token)
    assert not s.check(token)                  # absolute, however active


def test_the_session_clock_counts_the_time_the_computer_sleeps():
    """time.monotonic stops during sleep on macOS and Linux: a closed laptop would keep its session alive."""
    import time
    assert Sessions()._clock is session.awake_and_asleep
    a = session.awake_and_asleep()
    assert session.awake_and_asleep() >= a
    if sys.platform == "darwin":
        assert abs(session.awake_and_asleep() - time.clock_gettime(time.CLOCK_MONOTONIC)) < 5
    elif sys.platform.startswith("linux"):
        assert abs(session.awake_and_asleep() - time.clock_gettime(time.CLOCK_BOOTTIME)) < 5


def test_ending_one_session_or_all():
    s = Sessions()
    a, b = s.exchange(s.new_code()), s.exchange(s.new_code())
    assert s.end(a) and not s.check(a) and s.check(b)
    pending = s.new_code()
    assert s.end_all() == 1 and not s.check(b)
    assert s.exchange(pending) is None         # outstanding launch codes end too


def test_a_forged_or_altered_token_is_refused():
    s = Sessions()
    token = s.exchange(s.new_code())
    sid, tag = token.split(".")
    other = Sessions()                         # another server key: a restart
    for bad in (None, "", sid, f"{sid}.", f".{tag}", f"{sid}.{tag[:-1]}A" if tag[-1] != "A" else f"{sid}.{tag[:-1]}B",
                f"{sid}x.{tag}", token + ".x", "é." + tag, "a" * 200):
        assert not s.check(bad)
    assert not other.check(token)


def test_bounded_codes_and_sessions():
    s = Sessions()
    codes = [s.new_code() for _ in range(session.MAX_CODES + 5)]
    assert all(s.exchange(c) is None for c in codes[:5])
    tokens = [s.exchange(c) for c in codes[5:]]
    assert all(tokens)
    more = [s.exchange(s.new_code()) for _ in range(session.MAX_SESSIONS)]
    assert s.live() == session.MAX_SESSIONS and not s.check(tokens[0]) and s.check(more[-1])


# ---------- the HTTP surface ----------

@pytest.mark.parametrize("method,path", ROUTES)
def test_every_api_route_refuses_a_call_without_a_session(live, method, path):
    srv, port = live
    status, body = call(port, method, path, {"x": 1} if method == "POST" else None)
    assert status == 401 and body["ok"] is False and "cio-control open" in body["error"]
    status, _ = call(port, method, path, {"x": 1} if method == "POST" else None, {"X-CIO-Session": "forged.token"})
    assert status == 401


def test_a_refused_call_writes_nothing(live, tmp_path):
    srv, port = live
    from test_security_baseline import FILES, SETTINGS
    status, _ = call(port, "POST", "/api/run", {"settings": SETTINGS, "files": FILES})
    assert status == 401 and not (tmp_path / "ws" / "reviews").exists()


def test_the_page_itself_needs_no_session_and_holds_no_workspace_data(live, tmp_path):
    srv, port = live
    status, html = call(port, "GET", "/")
    assert status == 200 and str(tmp_path).encode() not in html


def test_launch_exchange_and_use(live):
    srv, port = live
    status, body = call(port, "POST", "/api/session", {"code": live_session.code(port)})
    assert status == 201 and body["idleSeconds"] == session.IDLE_TIMEOUT and body["absoluteSeconds"] == session.ABSOLUTE_TIMEOUT
    status, health = call(port, "GET", "/api/health", headers={"X-CIO-Session": body["token"]})
    assert status == 200 and health["ok"]


def test_a_replayed_or_expired_launch_code_is_refused(live):
    srv, port = live
    code = live_session.code(port)
    assert call(port, "POST", "/api/session", {"code": code})[0] == 201
    status, body = call(port, "POST", "/api/session", {"code": code})
    assert status == 401 and "cio-control open" in body["error"]
    late = live_session.code(port)
    real = srv.sessions._clock
    srv.sessions._clock = lambda: real() + session.LAUNCH_TTL + 1   # two minutes later, unused
    assert call(port, "POST", "/api/session", {"code": late})[0] == 401


def test_a_session_exchange_must_be_json_and_small(live):
    srv, port = live
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("POST", "/api/session", body=b"code=x", headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/x-www-form-urlencoded"})
    assert c.getresponse().status == 415
    assert call(port, "POST", "/api/session", {"code": "x" * 2000})[0] == 413


def test_an_ended_session_is_refused_at_once(live):
    srv, port = live
    h = {"X-CIO-Session": live_session.exchange(port, live_session.code(port))}
    assert call(port, "POST", "/api/session/end", {}, h)[0] == 200
    assert call(port, "GET", "/api/health", headers=h)[0] == 401


def test_idle_expiry_over_http(live):
    srv, port = live
    h = {"X-CIO-Session": live_session.exchange(port, live_session.code(port))}
    real = srv.sessions._clock
    srv.sessions._clock = lambda: real() + session.IDLE_TIMEOUT + 1
    assert call(port, "GET", "/api/health", headers=h)[0] == 401


def test_a_token_from_before_a_restart_is_refused(tmp_path):
    first = server.make_server(0, tmp_path / "ws")
    threading.Thread(target=first.serve_forever, daemon=True).start()
    token = live_session.exchange(first.server_address[1], first.sessions.new_code())
    first.shutdown()
    first.server_close()
    again = server.make_server(0, tmp_path / "ws")
    threading.Thread(target=again.serve_forever, daemon=True).start()
    try:
        assert call(again.server_address[1], "GET", "/api/health", headers={"X-CIO-Session": token})[0] == 401
    finally:
        again.shutdown()
        again.server_close()


def test_a_foreign_origin_with_a_valid_session_is_still_refused(live):
    srv, port = live
    h = {"X-CIO-Session": live_session.token(port), "Origin": "http://evil.example"}
    assert call(port, "GET", "/api/health", headers=h)[0] == 403


def test_control_routes_need_the_hand_off_secret(live):
    srv, port = live
    for route in ("/api/session/launch", "/api/session/end-all"):
        assert call(port, "POST", route)[0] == 401
        assert call(port, "POST", route, headers={"X-CIO-Control": "guess"})[0] == 401
        assert call(port, "POST", route, headers={"X-CIO-Session": live_session.token(port)})[0] == 401
    status, body = call(port, "POST", "/api/session/launch", headers={"X-CIO-Control": srv.control_secret})
    assert status == 200 and body["url"].startswith(f"http://127.0.0.1:{port}/#c=")


# ---------- the command line ----------

@pytest.mark.skipif(os.name != "posix", reason="file modes are POSIX (Windows: private ACL, tested with the workspace)")
def test_the_hand_off_file_is_private_and_never_archived(live, tmp_path):
    srv, port = live
    target = server.write_handoff(srv)
    assert oct(target.stat().st_mode & 0o777) == "0o600" and oct(target.parent.stat().st_mode & 0o777) == "0o700"
    from cio_agent.backup import _files
    assert not [rel for rel, _ in _files(tmp_path / "ws") if rel.startswith(".server")]
    server.remove_handoff(srv)
    assert not target.exists()


def test_open_and_end_sessions_commands(live, tmp_path, capsys):
    srv, port = live
    server.write_handoff(srv)
    h = {"X-CIO-Session": live_session.token(port)}
    assert server.main(["open", "--no-browser", "--workspace", str(tmp_path / "ws")]) == 0
    url = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("Open CIO Control: ")).split(": ", 1)[1]
    code = url.split("#c=", 1)[1]
    assert live_session.exchange(port, code)
    assert server.main(["end-sessions", "--workspace", str(tmp_path / "ws")]) == 0
    assert "Ended 2 session(s)" in capsys.readouterr().out
    assert call(port, "GET", "/api/health", headers=h)[0] == 401


def test_open_without_a_running_server_says_so(tmp_path, capsys):
    assert server.main(["open", "--no-browser", "--workspace", str(tmp_path / "none")]) == 1
    assert "cio-control serve" in capsys.readouterr().err


def test_serve_prints_a_one_time_link(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")}
    proc = subprocess.Popen([sys.executable, "-m", "cio_agent.server", "serve", "--port", "0", "--no-browser",
                             "--workspace", str(tmp_path / "ws")], stdout=subprocess.PIPE, text=True, env=env)
    try:
        line = next(line for line in proc.stdout if line.startswith("Open CIO Control: "))
        url = line.split(": ", 1)[1].strip()
        port, code = int(url.split(":")[2].split("/")[0]), url.split("#c=", 1)[1]
        assert live_session.exchange(port, code)
        status, _ = call(port, "POST", "/api/session", {"code": code})
        assert status == 401                                     # spent
        hand = json.loads((tmp_path / "ws" / ".server" / "control.json").read_text())
        assert hand["port"] == port and hand["pid"] == proc.pid
    finally:
        proc.terminate()
        proc.wait(10)


# ---------- the page ----------

def test_the_page_opens_with_a_launch_link_and_shows_a_notice_without_one(live, browser):
    srv, port = live
    page = browser.new_page()
    try:
        page.goto(live_session.url(port, "/?notour"))
        page.wait_for_selector(".su-run, .su-off")
        assert page.evaluate("location.hash") == ""                       # the code leaves the address bar
        assert page.evaluate("!!SETUP.server") and page.evaluate("sessionStorage.getItem('cio.session')")
        assert page.evaluate("history.length") >= 1
        other = browser.new_page()
        other.goto(f"http://127.0.0.1:{port}/?notour")                     # no code: no session
        other.wait_for_selector(".su-run, .su-off")
        assert other.evaluate("SETUP.server") is None and other.evaluate("SESSION.state.ended")
        assert other.locator(".su-off").inner_text().count("cio-control open") == 1
        other.close()
        srv.sessions.end_all()                                             # ended from the terminal
        page.reload()
        page.wait_for_selector(".su-run, .su-off")
        assert page.evaluate("SETUP.server") is None and page.locator(".su-off").count() == 1
    finally:
        page.close()


def test_a_new_link_opened_in_the_same_tab_renews_its_session(live, browser):
    """Only the fragment changes, so the browser loads nothing by itself: the page must exchange the code."""
    srv, port = live
    page = browser.new_page()
    try:
        page.goto(live_session.url(port, "/?notour"))
        page.wait_for_selector(".su-run")
        first = page.evaluate("sessionStorage.getItem('cio.session')")
        srv.sessions.end_all()
        with page.expect_navigation(wait_until="load"):                    # the reload after the exchange
            page.evaluate("u => { location.href = u; }", live_session.url(port, "/?notour"))
        page.wait_for_selector(".su-run")
        assert page.evaluate("sessionStorage.getItem('cio.session')") != first
        assert page.evaluate("location.hash") == "" and page.evaluate("!!SETUP.server")
    finally:
        page.close()


def test_a_spent_link_in_an_open_tab_changes_nothing(live, browser):
    srv, port = live
    page = browser.new_page()
    try:
        page.goto(live_session.url(port, "/?notour"))
        page.wait_for_selector(".su-run")
        token = page.evaluate("sessionStorage.getItem('cio.session')")
        with page.expect_response("**/api/session") as answer:
            page.evaluate("location.hash = '#c=' + 'x'.repeat(22)")
        assert answer.value.status == 401
        assert page.evaluate("location.hash") == "" and page.evaluate("sessionStorage.getItem('cio.session')") == token
        assert srv.sessions.check(token)
    finally:
        page.close()
