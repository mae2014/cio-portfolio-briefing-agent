"""Language-model providers behind one small interface, so that the provider can be changed.

The API key is read from ANTHROPIC_API_KEY at the moment of the call. It is never an argument, an attribute, a log
line or part of an error: every failure becomes a ``ProviderError`` carrying a code only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

ERROR_CODES = ("KEY_MISSING", "SDK_MISSING", "UNSAFE_ENVIRONMENT", "TIMEOUT", "RATE_LIMITED", "AUTH", "UNAVAILABLE", "DECLINED", "TRUNCATED", "BAD_REPLY")


class ProviderError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ProviderRequest:
    model: str
    system: str
    user: str
    schema: dict
    max_tokens: int
    effort: str
    timeout_s: float


@dataclass(frozen=True)
class ProviderReply:
    text: str
    input_tokens: int
    output_tokens: int
    model: str


class Provider(Protocol):
    name: str

    def ready(self) -> str | None:
        """None when a call is possible, otherwise an error code."""

    def complete(self, request: ProviderRequest) -> ProviderReply:
        """One call, no retry. Raises ProviderError."""


class AnthropicProvider:
    """Official SDK, official address. No redirect, no implicit proxy, no retry, no telemetry, no model fallback."""

    name = "anthropic"
    BASE_URL = "https://api.anthropic.com"

    def __init__(self, transport: object = None):
        self._transport = transport  # tests only: replaces the network

    @staticmethod
    def _key() -> str:
        return (os.environ.get("ANTHROPIC_API_KEY") or "").strip()

    def ready(self) -> str | None:
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return "SDK_MISSING"
        if not self._key():
            return "KEY_MISSING"
        # Would write requests to the console, or add headers to them.
        if os.environ.get("ANTHROPIC_LOG") or os.environ.get("ANTHROPIC_CUSTOM_HEADERS"):
            return "UNSAFE_ENVIRONMENT"
        return None

    def complete(self, request: ProviderRequest) -> ProviderReply:
        problem = self.ready()
        if problem:
            raise ProviderError(problem)
        code = None
        message = None
        try:
            import anthropic

            options = {"follow_redirects": False, "trust_env": False}
            if self._transport is not None:
                options["transport"] = self._transport
            with anthropic.Anthropic(
                api_key=self._key(), base_url=self.BASE_URL, timeout=request.timeout_s, max_retries=0, open_telemetry=False,
                http_client=anthropic.DefaultHttpxClient(**options),
            ) as client:
                message = client.messages.create(
                    model=request.model, max_tokens=request.max_tokens, system=request.system,
                    messages=[{"role": "user", "content": request.user}],
                    output_config={"effort": request.effort, "format": {"type": "json_schema", "schema": request.schema}},
                )
        except anthropic.APITimeoutError:
            code = "TIMEOUT"
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
            code = "AUTH"
        except anthropic.RateLimitError:
            code = "RATE_LIMITED"
        except Exception:  # whatever it is, its text may quote the request: only a code leaves this function
            code = "UNAVAILABLE"
        if code:
            raise ProviderError(code) from None
        if message.stop_reason == "refusal":
            raise ProviderError("DECLINED")
        if message.stop_reason == "max_tokens":
            raise ProviderError("TRUNCATED")
        texts = [b.text for b in message.content if b.type == "text"]
        if message.stop_reason != "end_turn" or len(texts) != 1:
            raise ProviderError("BAD_REPLY")
        usage = message.usage
        return ProviderReply(text=texts[0], model=str(message.model), output_tokens=int(usage.output_tokens),
                             input_tokens=int(usage.input_tokens) + int(usage.cache_creation_input_tokens or 0) + int(usage.cache_read_input_tokens or 0))


def make_provider(name: str) -> Provider:
    if name == "anthropic":
        return AnthropicProvider()
    raise ProviderError("UNAVAILABLE")
