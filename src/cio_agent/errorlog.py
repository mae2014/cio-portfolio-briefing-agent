"""Local error log: workspace/logs/cio-control.log, rotated (5 files of 1 MB at most). It never leaves the computer.

What a line may hold is closed: an event code and a few named fields, each with its own shape (an integer, a route,
a journal name, a run id, an exception class name). No message text of an exception is ever written, since one can quote a file;
a traceback is reduced to ``file.py:line function``. So no content of a client file, no amount, no institution name,
no person's name and no key can reach the log: a value that does not fit is written ``?``. Request paths are written
as their route (``/api/reviews/{id}/decisions``).
"""

from __future__ import annotations

import logging
import os
import re
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import safeio

MAX_BYTES = 1024 * 1024
FILES = 5                      # the current file and 4 older ones
FIELDS = ("route", "method", "status", "error", "journal", "review", "line", "count", "frames", "port", "version")
CODE = re.compile(r"[A-Z][A-Z0-9_]{1,40}\Z")
RUN_ID = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}")
ROUTES = (
    (re.compile(r"^/api/reviews/[^/]+/decisions\Z"), "/api/reviews/{id}/decisions"),
    (re.compile(r"^/api/reviews/[^/]+/analyst/preview\Z"), "/api/reviews/{id}/analyst/preview"),
    (re.compile(r"^/api/reviews/[^/]+/analyst\Z"), "/api/reviews/{id}/analyst"),
    (re.compile(r"^/api/reviews/[^/]+\Z"), "/api/reviews/{id}"),
)
KNOWN = {"/", "/index.html", "/api/health", "/api/integrity", "/api/reviews", "/api/run", "/api/analyst", "/api/analyst/consent"}
NAME = "cio_control.errors"


def route(path: str) -> str:
    """The route of a request path; anything unknown is ``other``."""
    path = path.split("?", 1)[0]
    if path in KNOWN:
        return path
    return next((name for pattern, name in ROUTES if pattern.match(path)), "other")


JOURNALS = {"decisions", "controls", "analyst_calls", "analyst_consent", "review", "reviewers"}
ALLOWED = {
    # each field has its own closed shape: a free word such as a name or a figure fits none of them
    "route": lambda v: v in KNOWN or v == "other" or v in {name for _, name in ROUTES},
    "method": lambda v: v in {"GET", "POST"},
    "error": lambda v: re.fullmatch(r"[A-Z][A-Za-z0-9]{0,60}(?:Error|Exception|Full|Interrupt|Exit)", v) is not None,
    "journal": lambda v: v in JOURNALS,
    "review": lambda v: RUN_ID.fullmatch(v) is not None,
    "version": lambda v: re.fullmatch(r"[0-9][0-9a-z.]{0,20}", v) is not None,
}
FRAME = re.compile(r"[A-Za-z0-9_]{1,60}\.py:[0-9]{1,6}:[A-Za-z0-9_<>]{1,60}\Z")


def _value(key: str, value: object) -> str:
    if key in ("status", "line", "count", "port"):
        return str(value) if type(value) is int else "?"
    if key == "frames":
        return ",".join(v if isinstance(v, str) and FRAME.match(v) else "?" for v in value[-8:]) if isinstance(value, list) and value else "?"
    return value if isinstance(value, str) and ALLOWED[key](value) else "?"


def line(code: str, **fields: object) -> str:
    """The text of one log line. Unknown fields are dropped; unsafe values become ``?``."""
    parts = [code if CODE.match(code) else "UNKNOWN_EVENT"]
    parts += [f"{k}={_value(k, fields[k])}" for k in FIELDS if k in fields and fields[k] is not None]
    return " ".join(parts)


def frames(exc: BaseException) -> list[str]:
    """``file.py:line function`` for each frame, without the file's folder or any source text."""
    return [f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in traceback.extract_tb(exc.__traceback__)]


def setup(workspace: Path) -> logging.Logger:
    """Attach the rotating file to the error logger, once per folder. Returns the logger."""
    logger = logging.getLogger(NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    root = Path(workspace).resolve()
    folder = root / "logs"
    target = folder / "cio-control.log"
    for handler in list(logger.handlers):
        if getattr(handler, "baseFilename", None) == str(target):
            return logger
        logger.removeHandler(handler)
        handler.close()
    safeio.private_root(root)
    safeio.private_dir(root, folder)
    handler = _PrivateFile(target, maxBytes=MAX_BYTES, backupCount=FILES - 1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S%z"))
    logger.addHandler(handler)
    return logger



class _PrivateFile(RotatingFileHandler):
    """Each log file, including after rotation, is created 0600 and never through a link."""

    def _open(self):
        fd = os.open(self.baseFilename, os.O_WRONLY | os.O_APPEND | os.O_CREAT | safeio.NOFOLLOW, safeio.PRIVATE_FILE)
        return open(fd, self.mode, encoding=self.encoding, errors=self.errors)


def close(workspace: Path) -> None:
    """Release this workspace's log file, including on Windows."""
    logger = logging.getLogger(NAME)
    target = (Path(workspace) / "logs" / "cio-control.log").resolve()
    for handler in list(logger.handlers):
        if getattr(handler, "baseFilename", None) == str(target):
            logger.removeHandler(handler)
            handler.close()


def log(code: str, level: int = logging.ERROR, **fields: object) -> None:
    """Write one line, if a log file is attached. Never raises."""
    logger = logging.getLogger(NAME)
    if not logger.handlers:                  # no workspace log attached (verify, backup, tests): nothing is written
        return
    try:
        logger.log(level, "%s", line(code, **fields))
    except Exception:  # the log must never break the tool
        pass


def log_exception(code: str, exc: BaseException, **fields: object) -> None:
    """An unexpected failure: its class name and frames, never its message."""
    log(code, error=type(exc).__name__, frames=frames(exc), **fields)
