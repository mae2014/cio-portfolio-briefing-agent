"""The local error log: workspace/logs/, rotated 5 x 1 MB, and never a client file's content, an amount, a name or a key."""

from __future__ import annotations

import http.client
import json
import logging
import threading

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from analyst_helpers import KEY
from test_server import SETTINGS, files
from workspace_helpers import SECOND, flip, workspace

from cio_agent import errorlog
from cio_agent import server as srv_module
from cio_agent.server import make_server

INSTITUTION = "Fondation Sentinelle Zeta"
MANAGER = "Gestionnaire Sentinelle Omega"
AMOUNT = "987654321"


def call(port, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    data = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", **live_session.headers(port)})
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


def everything_logged(folder) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in sorted((folder / "logs").glob("cio-control.log*")))


def test_errors_are_logged_without_client_data(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    w = workspace(tmp_path)
    flip(w["b"] / "decisions.jsonl", 1)                                    # an integrity failure at start-up
    srv = make_server(0, w["ws"])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        bad = files()                                                        # refused by the engine: totals not 100 %
        bad["policy.csv"] = bad["policy.csv"].replace("Public Equity,40,35,45", "Public Equity,41,35,45")
        bad["managers.csv"] = bad["managers.csv"].replace("Manager A", MANAGER)
        bad["portfolio.csv"] = bad["portfolio.csv"].replace("48000000", AMOUNT)
        assert call(port, "POST", "/api/run", {"settings": {**SETTINGS, "institution": INSTITUTION}, "files": bad}) == 422
        assert call(port, "POST", "/api/run", {"settings": {**SETTINGS, "institution": INSTITUTION, "liquidity_floor": -1}, "files": files()}) == 400

        def boom(*_):
            raise ValueError(f"{INSTITUTION} {MANAGER} {AMOUNT} {KEY}")       # an exception whose message quotes data
        monkeypatch.setattr(srv_module, "list_reviews", boom)
        assert call(port, "GET", "/api/reviews") == 500
        monkeypatch.setattr(srv_module, "decisions_body", boom)
        assert call(port, "GET", f"/api/reviews/{SECOND}/decisions") == 500
        assert call(port, "GET", f"/api/reviews/{INSTITUTION.replace(' ', '%20')}/analyst") in (404, 403, 500, 200)
    finally:
        srv.shutdown()
        srv.server_close()
    text = everything_logged(w["ws"])
    for needle in (INSTITUTION, "Sentinelle", MANAGER, AMOUNT, "48000000", "48,000,000", KEY, "sk-ant", "Kribi", "Awa", "Ndiaye",
                   "Public Equity", "Manager A", "asset_class", "100%", str(tmp_path)):
        assert needle not in text, needle
    assert f"INTEGRITY_FAILED journal=decisions review={SECOND} line=2" in text
    assert "RUN_REFUSED route=/api/run method=POST status=422" in text and "status=400" in text
    assert "UNEXPECTED route=/api/reviews method=GET error=ValueError frames=" in text
    assert "UNEXPECTED route=/api/reviews/{id}/decisions method=GET error=ValueError" in text
    assert "server.py:" in text and "test_errorlog.py:" in text


@pytest.mark.parametrize("field, value", [
    ("error", INSTITUTION), ("error", "Acme"), ("route", "/api/reviews/Acme Fund"), ("journal", "Acme"), ("review", "Acme"),
    ("version", f"1.0 {AMOUNT}"), ("frames", [f"{MANAGER}.py:1:x"]), ("line", AMOUNT), ("status", "500"),
])
def test_a_value_that_does_not_fit_its_field_is_never_written(field, value):
    text = errorlog.line("SOME_EVENT", **{field: value})
    assert text == f"SOME_EVENT {field}=?"


def test_unknown_fields_and_codes_are_dropped():
    assert errorlog.line("Fondation Zeta", institution=INSTITUTION, amount=AMOUNT, key=KEY) == "UNKNOWN_EVENT"
    assert errorlog.route(f"/api/reviews/{INSTITUTION}") == "/api/reviews/{id}" and errorlog.route("/x?" + KEY) == "other"


def test_the_log_turns_over_at_five_files_of_one_megabyte(tmp_path, monkeypatch):
    assert errorlog.MAX_BYTES == 1024 * 1024 and errorlog.FILES == 5
    monkeypatch.setattr(errorlog, "MAX_BYTES", 2048)                       # the same rotation, faster
    errorlog.setup(tmp_path)
    for i in range(2000):
        errorlog.log("UNEXPECTED", logging.ERROR, route="/api/run", status=500, line=i)
    logs = sorted((tmp_path / "logs").glob("cio-control.log*"))
    assert [p.name for p in logs] == ["cio-control.log"] + [f"cio-control.log.{i}" for i in range(1, 5)]
    assert all(p.stat().st_size <= 2048 for p in logs)
    assert "line=1999" in (tmp_path / "logs" / "cio-control.log").read_text(encoding="utf-8")


def test_server_close_releases_workspace_log(tmp_path):
    srv = make_server(0, tmp_path)
    logger = logging.getLogger(errorlog.NAME)
    handlers = list(logger.handlers)
    assert len(handlers) == 1
    handler = handlers[0]

    errorlog.log("SERVE_START", logging.INFO)
    path = tmp_path / "logs" / "cio-control.log"
    assert path.is_file()

    srv.server_close()

    assert handler not in logger.handlers
    assert handler.stream is None

    moved = path.with_name("closed.log")
    path.rename(moved)
    assert moved.is_file()

    restarted = make_server(0, tmp_path)
    try:
        assert path.is_file()
        errorlog.log("SERVE_START", logging.INFO)
    finally:
        restarted.server_close()

    assert not logger.handlers
    assert "SERVE_START" in path.read_text(encoding="utf-8")
