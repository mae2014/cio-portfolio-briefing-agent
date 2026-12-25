"""Append-only, hash-chained JSON-lines file, shared by the decision register and the control journal.

``prev`` in each line is the SHA-256 of the exact bytes of the previous line (64 zeros for the first). Changing,
inserting, reordering or removing a line before the last one is detected. Removing the final lines, changing only
the last line, or rewriting everything is detected only against a ``head`` recorded elsewhere: a receipt
(cio_agent.receipt), kept in the minutes or an e-mail.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
from collections.abc import Callable
from pathlib import Path

from . import safeio

GENESIS = "0" * 64
MAX_LOG_BYTES = 5 * 1024 * 1024

Check = Callable[[dict, int, list], "str | None"]
"""(record, expected sequence number, earlier records) -> problem, or None when the record is valid."""

try:
    import fcntl
except ImportError:  # Windows: one server per workspace is assumed (the in-process lock still applies)
    fcntl = None

_lock = threading.RLock()     # re-entrant: a signed decision holds the register's folder, then its own


class ChainError(RuntimeError):
    """The stored file fails verification; nothing may be added to it."""


class LedgerFull(RuntimeError):
    """The file has reached its size limit."""


@contextlib.contextmanager
def _exclusive(folder: Path):
    """One writer at a time: between threads, and between processes where file locks exist."""
    with _lock:
        if fcntl is None:
            yield
            return
        fd = os.open(folder, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


def exclusive(folder: Path):
    """Hold ``folder``'s writer lock around several steps (cio_agent.reviewers: the register while a decision is written).
    Always the workspace before a review, never the reverse."""
    return _exclusive(folder)


def verify_bytes(raw: bytes, check: Check, expected_head: str | None = None) -> dict:
    """Verify a chain. Returns records up to the first problem, the head hash and a precise error if any."""
    records: list[dict] = []
    heads: list[str] = []   # heads[k - 1]: the head once line k was written (what a receipt taken then holds)
    prev = GENESIS

    def result(error: str | None = None, line: int | None = None) -> dict:
        return {"ok": error is None, "error": error, "line": line, "records": records, "head": prev, "count": len(records),
                "heads": heads}

    if raw:
        if not raw.endswith(b"\n"):
            return result("The last line is incomplete", raw.count(b"\n") + 1)
        for n, line in enumerate(raw[:-1].split(b"\n"), start=1):
            try:
                rec = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError):
                return result(f"Line {n} is not valid JSON", n)
            if not isinstance(rec, dict) or rec.get("prev") != prev:
                return result(f"Line {n} does not match the fingerprint of the previous line", n)
            problem = check(rec, n, records)
            if problem:
                return result(f"Line {n}: {problem}", n)
            records.append(rec)
            prev = hashlib.sha256(line).hexdigest()
            heads.append(prev)
    if expected_head is not None and expected_head != prev:
        return result("The register does not end with the expected fingerprint (lines removed or rewritten)")
    return result()


def verify_file(path: Path, check: Check, expected_head: str | None = None) -> dict:
    if path.is_symlink():
        return {"ok": False, "error": "The register is a symbolic link", "line": None, "records": [], "head": GENESIS, "count": 0,
                "heads": []}
    try:
        raw = safeio.read_private(path)
    except FileNotFoundError:
        raw = b""
    return verify_bytes(raw, check, expected_head)


class Moved(ChainError):
    """The file gained or lost lines since a prepared line was built for it: that line no longer fits."""


def append(path: Path, build: Callable[[list], dict], check: Check, seal: Callable[[dict], dict] | None = None) -> dict:
    """Verify the file, then append ``build(earlier records)`` plus ``seq`` and ``prev`` as one line, synced to disk.
    ``seal`` receives the complete record, ``seq`` and ``prev`` included, and returns it signed (cio_agent.reviewers)."""
    with _exclusive(path.parent):
        state = verify_file(path, check)
        if not state["ok"]:
            raise ChainError(state["error"])
        record = {**build(state["records"]), "seq": state["count"] + 1, "prev": state["head"]}
        if seal is not None:
            record = seal(record)
        return _write(path, state, record, check)


def append_prepared(path: Path, record: dict, check: Check, before: Callable[[], None] | None = None) -> dict:
    """Append a line built and signed elsewhere (a signed envelope, cio_agent.signing). Its ``seq`` and ``prev`` must be
    the next place in the file at the moment of writing, otherwise Moved and nothing is written. ``before`` runs under
    the same lock, just before the line is checked: it can refuse on other state (the reviewer register)."""
    with _exclusive(path.parent):
        state = verify_file(path, check)
        if not state["ok"]:
            raise ChainError(state["error"])
        if record.get("seq") != state["count"] + 1 or record.get("prev") != state["head"]:
            raise Moved("The register changed since this request was made: make the request again")
        if before is not None:
            before()
        return _write(path, state, record, check)


def _write(path: Path, state: dict, record: dict, check: Check) -> dict:
    """Check, then write one line. The caller holds the lock and has verified the file into ``state``."""
    problem = check(record, record["seq"], state["records"])
    if problem:  # never write a line that would make the file fail its own verification
        raise ValueError(problem)
    line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    size = path.stat().st_size if path.exists() else 0
    if size + len(line) > MAX_LOG_BYTES:
        raise LedgerFull("The register has reached its size limit")
    fd = safeio.open_append(path)
    try:
        if os.write(fd, line) != len(line):
            os.ftruncate(fd, size)  # undo our own partial write only; no complete record is ever removed
            raise OSError("The record could not be written completely")
        safeio.sync_fd(fd)
    finally:
        os.close(fd)
    return record
