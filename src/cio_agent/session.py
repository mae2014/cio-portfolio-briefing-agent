"""Local API sessions (SEC-001, Package B1).

Binding to 127.0.0.1 and checking Host and Origin keep other machines and web pages out. They are not
authentication: any program on this computer could still call the API. A session is the credential.

- At start the server creates a one-time launch code. It is printed in the terminal and opened in the browser.
  ``POST /api/session`` exchanges it once for a session token. The code is removed on first use, whatever the result,
  and is valid for ``LAUNCH_TTL`` seconds.
- A token is ``<session id>.<HMAC-SHA256(server key, context, session id)>``. The server key exists only in memory,
  so a restart ends every session.
- The server keeps every live session in memory. A session idle for ``IDLE_TIMEOUT`` or older than
  ``ABSOLUTE_TIMEOUT`` is refused, whatever the client holds. Ended (revoked) sessions are refused at once.
- The token travels in the ``X-CIO-Session`` header. A web page on another site cannot set that header without a
  CORS preflight that this server never grants, so the token is also the protection against cross-site requests.

Limit (LIM-01): a program running as the same OS user can read the terminal, the hand-off file and the browser
profile. Sessions stop other OS users and programs without that access; they cannot stop the user's own account.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable

LAUNCH_TTL = 120                  # seconds a launch code stays usable
IDLE_TIMEOUT = 30 * 60            # seconds without a request before a session ends
ABSOLUTE_TIMEOUT = 12 * 60 * 60   # seconds after which a session ends, however active
MAX_CODES = 16                    # outstanding launch codes (the oldest is dropped beyond this)
MAX_SESSIONS = 64                 # live sessions (the oldest is ended beyond this)
HEADER = "X-CIO-Session"
_CONTEXT = b"cio-control/session/v1\n"


def awake_and_asleep() -> float:
    """Seconds that keep counting while the computer sleeps, and that setting the date cannot change.

    ``time.monotonic`` stops during sleep on macOS and Linux: a laptop closed overnight would come back with its
    session still live. Windows counts sleep in ``time.monotonic``."""
    if sys.platform == "darwin":
        return time.clock_gettime(time.CLOCK_MONOTONIC)
    if sys.platform.startswith("linux"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


@dataclass
class _Session:
    created: float
    seen: float


class Sessions:
    """Launch codes and sessions of one running server. Thread-safe; the clock can be replaced in tests."""

    def __init__(self, clock: Callable[[], float] = awake_and_asleep, *, idle: float = IDLE_TIMEOUT,
                 absolute: float = ABSOLUTE_TIMEOUT, launch_ttl: float = LAUNCH_TTL) -> None:
        self._clock, self.idle, self.absolute, self.launch_ttl = clock, idle, absolute, launch_ttl
        self._key = secrets.token_bytes(32)
        self._codes: dict[str, float] = {}        # sha256(code) -> expiry
        self._live: dict[str, _Session] = {}      # session id -> times
        self._lock = threading.Lock()

    # ---------- launch codes ----------
    def new_code(self) -> str:
        code = secrets.token_urlsafe(16)          # 128 bits
        with self._lock:
            now = self._clock()
            self._codes = {h: t for h, t in self._codes.items() if t > now}
            while len(self._codes) >= MAX_CODES:
                del self._codes[min(self._codes, key=self._codes.get)]
            self._codes[_digest(code)] = now + self.launch_ttl
        return code

    def exchange(self, code: object) -> str | None:
        """The token for a valid launch code, or None. The code is spent either way."""
        if not isinstance(code, str) or not 16 <= len(code) <= 64:
            return None
        with self._lock:
            expiry = self._codes.pop(_digest(code), None)
            now = self._clock()
            if expiry is None or expiry <= now:
                return None
            self._prune(now)
            while len(self._live) >= MAX_SESSIONS:
                del self._live[min(self._live, key=lambda s: self._live[s].created)]
            sid = secrets.token_urlsafe(16)
            self._live[sid] = _Session(created=now, seen=now)
        return f"{sid}.{self._mac(sid)}"

    # ---------- sessions ----------
    def check(self, token: object) -> bool:
        """True for the token of a live session; that session's idle clock restarts."""
        sid = self._sid(token)
        if sid is None:
            return False
        with self._lock:
            now = self._clock()
            entry = self._live.get(sid)
            if entry is None:
                return False
            if now - entry.seen >= self.idle or now - entry.created >= self.absolute:
                del self._live[sid]
                return False
            entry.seen = now
            return True

    def end(self, token: object) -> bool:
        sid = self._sid(token)
        with self._lock:
            return sid is not None and self._live.pop(sid, None) is not None

    def end_all(self) -> int:
        with self._lock:
            count = len(self._live)
            self._live.clear()
            self._codes.clear()
            return count

    def live(self) -> int:
        with self._lock:
            self._prune(self._clock())
            return len(self._live)

    # ---------- internals ----------
    def _prune(self, now: float) -> None:
        self._live = {s: e for s, e in self._live.items() if now - e.seen < self.idle and now - e.created < self.absolute}

    def _mac(self, sid: str) -> str:
        tag = hmac.new(self._key, _CONTEXT + sid.encode("ascii"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(tag).rstrip(b"=").decode("ascii")

    def _sid(self, token: object) -> str | None:
        if not isinstance(token, str) or len(token) > 128 or token.count(".") != 1:
            return None
        sid, tag = token.split(".")
        if not sid or not sid.isascii() or not tag.isascii():
            return None
        return sid if hmac.compare_digest(tag, self._mac(sid)) else None


def _digest(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()
