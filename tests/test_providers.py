"""The Anthropic adapter, without network: what it sends, how it fails, and that the key never leaks."""

from __future__ import annotations

import builtins
import json
import sys

import pytest
from analyst_helpers import KEY

from cio_agent.providers import AnthropicProvider, ProviderError, ProviderRequest, make_provider

REQUEST = ProviderRequest(model="claude-haiku-5-5", system="s", user="u", schema={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
                          max_tokens=1000, effort="low", timeout_s=5)


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_LOG", "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(k, raising=False)


def test_key_comes_only_from_the_environment(monkeypatch):
    p = AnthropicProvider()
    assert p.ready() in ("KEY_MISSING", "SDK_MISSING")
    with pytest.raises(ProviderError):
        p.complete(REQUEST)
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", KEY)
    assert p.ready() in ("KEY_MISSING", "SDK_MISSING")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "   ")
    assert p.ready() in ("KEY_MISSING", "SDK_MISSING")


def test_missing_sdk_is_reported(monkeypatch):
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError(n)) if n.startswith("anthropic") else real(n, *a, **k))
    for m in [m for m in sys.modules if m == "anthropic"]:
        monkeypatch.delitem(sys.modules, m)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    assert AnthropicProvider().ready() == "SDK_MISSING"


def test_unknown_provider():
    assert make_provider("anthropic").name == "anthropic"
    with pytest.raises(ProviderError):
        make_provider("other")


@pytest.fixture()
def sdk(monkeypatch):
    pytest.importorskip("anthropic")
    import httpx2
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    seen = []

    def build(handler):
        def record(request):
            seen.append(request)
            return handler(request)
        return AnthropicProvider(transport=httpx2.MockTransport(record))
    return build, seen, httpx2


def message(httpx2, **kw):
    body = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5", "content": [{"type": "text", "text": "{}"}],
            "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 11, "output_tokens": 7}, **kw}
    return lambda request: httpx2.Response(200, json=body)


@pytest.mark.parametrize("name", ["ANTHROPIC_LOG", "ANTHROPIC_CUSTOM_HEADERS"])
def test_unsafe_environment_is_refused(sdk, monkeypatch, name):
    build, seen, httpx2 = sdk
    monkeypatch.setenv(name, "debug")
    p = build(message(httpx2))
    assert p.ready() == "UNSAFE_ENVIRONMENT"
    with pytest.raises(ProviderError):
        p.complete(REQUEST)
    assert seen == []


def test_request_goes_to_the_official_address_only(sdk, monkeypatch):
    build, seen, httpx2 = sdk
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://evil.example")
    reply = build(message(httpx2)).complete(REQUEST)
    assert (reply.text, reply.input_tokens, reply.output_tokens, reply.model) == ("{}", 11, 7, "claude-haiku-5-5")
    assert len(seen) == 1 and str(seen[0].url) == "https://api.anthropic.com/v1/messages" and seen[0].headers["authorization"] == f"Bearer {KEY}"
    body = json.loads(seen[0].content)
    assert body["model"] == "claude-haiku-5-5" and body["output_config"]["format"]["type"] == "json_schema" and body["output_config"]["effort"] == "low"
    assert KEY not in seen[0].content.decode() and "tools" not in body and "fallbacks" not in body and "temperature" not in body
    assert body["messages"] == [{"role": "user", "content": "u"}] and body["system"] == "s"


@pytest.mark.parametrize("kw, code", [
    ({"stop_reason": "refusal", "content": []}, "DECLINED"), ({"stop_reason": "max_tokens"}, "TRUNCATED"), ({"content": []}, "BAD_REPLY"),
    ({"content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}, "BAD_REPLY"),
])
def test_unusable_replies(sdk, kw, code):
    build, _, httpx2 = sdk
    with pytest.raises(ProviderError) as e:
        build(message(httpx2, **kw)).complete(REQUEST)
    assert e.value.code == code


@pytest.mark.parametrize("status, code", [(401, "AUTH"), (403, "AUTH"), (429, "RATE_LIMITED"), (500, "UNAVAILABLE"), (529, "UNAVAILABLE"), (400, "UNAVAILABLE"), (302, "UNAVAILABLE")])
def test_http_errors_are_not_retried_and_never_show_the_key(sdk, status, code):
    build, seen, httpx2 = sdk
    p = build(lambda r: httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": f"bad {KEY}"}}, headers={"location": "https://evil.example/"}))
    with pytest.raises(ProviderError) as e:
        p.complete(REQUEST)
    assert e.value.code == code and len(seen) == 1
    assert KEY not in repr(e.value) + str(e.value) and e.value.__cause__ is None and e.value.__suppress_context__


def test_timeout_and_connection_errors(sdk):
    build, seen, httpx2 = sdk
    for exc, code in ((httpx2.ReadTimeout(KEY), "TIMEOUT"), (httpx2.ConnectError(KEY), "UNAVAILABLE")):
        def fail(request, exc=exc):
            raise exc
        with pytest.raises(ProviderError) as e:
            build(fail).complete(REQUEST)
        assert e.value.code == code and KEY not in repr(e.value)
    assert len(seen) == 2


def test_key_is_not_held_by_the_provider(sdk):
    build, _, httpx2 = sdk
    p = build(message(httpx2))
    p.complete(REQUEST)
    assert KEY not in repr(p) + repr(vars(p))
