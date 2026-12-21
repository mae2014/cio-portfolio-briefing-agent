"""How the tests reach a running local server since SEC-001 (Package B1): through a real session.

Every server the tests start is registered (tests/conftest.py). ``headers(port)`` exchanges a real one-time launch code
over HTTP, exactly as the page does, and returns the session header; ``url(port)`` is a one-time opening link for a
browser. Nothing here bypasses or weakens the check: the tests that prove refusals call the server without it.
"""

from __future__ import annotations

import http.client
import json

SERVERS: dict[int, object] = {}
_TOKENS: dict[int, str] = {}


def register(server) -> None:
    port = server.server_address[1]
    SERVERS[port] = server
    _TOKENS.pop(port, None)


def code(port: int) -> str:
    return SERVERS[port].sessions.new_code()


def exchange(port: int, launch_code: str) -> str:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    body = json.dumps({"code": launch_code}).encode()
    conn.request("POST", "/api/session", body=body,
                 headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
    answer = conn.getresponse()
    data = json.loads(answer.read())
    conn.close()
    assert answer.status == 201 and data["ok"], data
    return data["token"]


def token(port: int) -> str:
    if port not in _TOKENS:
        _TOKENS[port] = exchange(port, code(port))
    return _TOKENS[port]


def headers(port: int) -> dict[str, str]:
    """The session header for this server (one session per server, opened on first use)."""
    return {"X-CIO-Session": token(port)} if port in SERVERS else {}


def url(port: int, rest: str = "/") -> str:
    """A one-time opening link, as `cio-control serve` and `cio-control open` print it."""
    return f"http://127.0.0.1:{port}{rest}#c={code(port)}"
