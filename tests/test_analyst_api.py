"""Analyst routes of the local server: access checks, consent, refusals, and no key anywhere."""

from __future__ import annotations

import http.client
import json
import threading

import live_session  # tests/live_session.py: the session every call to the local server needs (B1)
import pytest
from analyst_helpers import BASE, KEY, FakeProvider, blocks, good_summary, save

from cio_agent.providers import ProviderError
from cio_agent.server import make_server

RID = BASE["reporting"]["runId"]
GEN = f"/api/reviews/{RID}/analyst"


def call(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    data = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
    conn.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", **live_session.headers(port), **(headers or {})})
    r = conn.getresponse()
    raw = r.read()
    conn.close()
    assert KEY.encode() not in raw and KEY not in str(r.getheaders())
    return r.status, json.loads(raw)


@pytest.fixture()
def start(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    servers = []

    def go(*replies, **kw):
        review = save(tmp_path)
        provider = FakeProvider(*replies, **kw)
        srv = make_server(0, tmp_path, provider=provider)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        return srv.server_address[1], provider, tmp_path, review
    yield go
    for s in servers:
        s.shutdown()
        s.server_close()
    for p in tmp_path.rglob("*"):
        assert not p.is_file() or KEY.encode() not in p.read_bytes(), p


def consent(port, action="GRANT", **kw):
    scope = call(port, "GET", "/api/analyst")[1]["scope"]
    return call(port, "POST", "/api/analyst/consent", {"action": action, "author": "Ada", "scope": scope, **kw})


def test_disabled_by_default_then_consent_generate_revoke(start):
    port, provider, ws, _ = start(good_summary(), good_summary())
    status, s = call(port, "GET", "/api/analyst")
    assert status == 200 and s["active"] is False and s["ready"] is True and s["provider"] and s["model"] and s["fields"]["policy"]
    assert call(port, "POST", GEN, {"kind": "summary"})[0] == 403 and provider.requests == []
    status, p = call(port, "GET", f"{GEN}/preview?kind=summary")
    assert status == 200 and p["system"] and json.loads(p["user"]) and provider.requests == []
    status, s = consent(port)
    assert status == 201 and s["active"] and s["history"][0]["author"] == "Ada"
    status, r = call(port, "POST", GEN, {"kind": "summary"})
    assert status == 200 and r["status"] == "ACCEPTED" and r["label"] == "Drafted from fixed sentences; every figure checked against the review."
    assert (provider.requests[0].system, provider.requests[0].user) == (p["system"], p["user"])
    assert consent(port, "REVOKE")[1]["active"] is False
    assert call(port, "POST", GEN, {"kind": "summary"})[0] == 403 and len(provider.requests) == 1


def test_refusal_has_reasons_and_no_text(start):
    port, _, _, _ = start("free prose 31%", blocks(("allocation_breach", "/policy/99")))
    consent(port)
    status, r = call(port, "POST", GEN, {"kind": "summary"})
    assert status == 422 and r["status"] == "REFUSED" and r["reasons"] and "text" not in r


def test_key_missing(start):
    port, provider, _, _ = start(good_summary(), ready="KEY_MISSING")
    consent(port)
    assert call(port, "GET", "/api/analyst")[1]["notReady"] == "KEY_MISSING"
    status, r = call(port, "POST", GEN, {"kind": "summary"})
    assert status == 503 and r["code"] == "KEY_MISSING" and provider.requests == []


@pytest.mark.parametrize("error, status, code", [(ProviderError("TIMEOUT"), 504, "TIMEOUT"), (ProviderError("UNAVAILABLE"), 502, "UNAVAILABLE"),
                                                 (ProviderError("AUTH"), 502, "AUTH"), (RuntimeError(KEY), 502, "UNAVAILABLE")])
def test_provider_errors(start, error, status, code):
    port, _, _, _ = start(error)
    consent(port)
    got, r = call(port, "POST", GEN, {"kind": "summary"})
    assert (got, r["code"]) == (status, code)


def test_unexpected_server_error_shows_only_a_code(start, monkeypatch):
    from cio_agent import server
    port, _, _, _ = start(good_summary())
    consent(port)
    monkeypatch.setattr(server, "generate", lambda *a, **k: (_ for _ in ()).throw(RuntimeError(KEY)))
    assert call(port, "POST", GEN, {"kind": "summary"}) == (500, {"ok": False, "code": "INTERNAL", "error": "INTERNAL"})


def test_cap(start, monkeypatch):
    import dataclasses

    from cio_agent import server
    real = server.load_config
    monkeypatch.setattr(server, "load_config", lambda: dataclasses.replace(real(), max_calls_per_review=1))
    port, provider, _, _ = start(good_summary(), good_summary())
    consent(port)
    assert call(port, "POST", GEN, {"kind": "summary"})[0] == 200
    status, r = call(port, "POST", GEN, {"kind": "summary"})
    assert status == 429 and r["code"] == "REVIEW_CAP_REACHED" and len(provider.requests) == 1


@pytest.mark.parametrize("method, path, body", [("GET", "/api/analyst", None), ("POST", "/api/analyst/consent", {}), ("POST", GEN, {"kind": "summary"}), ("GET", f"{GEN}/preview?kind=summary", None)])
@pytest.mark.parametrize("headers", [{"Host": "evil.example"}, {"Origin": "http://evil.example"}, {"Origin": "null"}])
def test_foreign_requests(start, method, path, body, headers):
    port, provider, _, _ = start(good_summary())
    consent(port)
    assert call(port, method, path, body, headers)[0] == 403 and provider.requests == []


@pytest.mark.parametrize("body, status", [(b"{", 400), (b"[]", 400), (b"\xff", 400), (b"[" * 8000, 400), (b"", 413), (b" " * 20000, 413), ({"kind": "question"}, 404),
                                          ({"kind": "finding", "id": "NOPE"}, 404), ({"kind": "summary", "prompt": "x"}, 400), ({"kind": 3}, 404)])
def test_bad_generation_requests(start, body, status):
    port, provider, _, _ = start(good_summary())
    consent(port)
    assert call(port, "POST", GEN, body)[0] == status and provider.requests == []


@pytest.mark.parametrize("kw", [{"author": ""}, {"action": "MAYBE"}, {"scope": "0" * 64}, {"scope": None}, {"extra": 1}, {"author": 3}])
def test_bad_consent(start, kw):
    port, _, _, _ = start()
    assert consent(port, **kw)[0] == 400 and call(port, "GET", "/api/analyst")[1]["active"] is False


def test_unknown_review_and_content_type(start):
    port, provider, _, _ = start(good_summary())
    consent(port)
    for rid in ("..", "..%2F..%2Fetc", "20261122T000000Z-000000000000"):
        assert call(port, "POST", f"/api/reviews/{rid}/analyst", {"kind": "summary"})[0] == 404
        assert call(port, "GET", f"/api/reviews/{rid}/analyst/preview?kind=summary")[0] == 404
    assert call(port, "POST", GEN, {"kind": "summary"}, {"Content-Type": "text/plain"})[0] == 415
    assert provider.requests == []


def test_reading_status_or_preview_never_calls_the_provider(start):
    port, provider, _, _ = start(good_summary())
    consent(port)
    for e in BASE["exceptions"]:
        assert call(port, "GET", f"{GEN}/preview?kind=finding&id={e['id']}")[0] == 200
    call(port, "GET", "/api/analyst")
    call(port, "GET", f"/api/reviews/{RID}")
    assert provider.requests == []


def test_engine_output_untouched(start):
    port, _, _, review = start(good_summary())
    before = (review / "run_output.json").read_bytes()
    consent(port)
    call(port, "POST", GEN, {"kind": "summary"})
    assert (review / "run_output.json").read_bytes() == before
