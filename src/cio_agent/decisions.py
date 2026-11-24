"""Append-only, hash-chained register of committee decisions for one saved review.

Each line of ``decisions.jsonl`` is one JSON object. ``prev`` is the SHA-256 of the exact bytes of the previous
line (without its newline); the first line uses 64 zeros. Nothing is ever edited or removed: a correction is a new
record for the same item, and the latest record for an item is the one in force.

What the chain proves: changing, inserting, reordering or removing a line before the last one is detected.
What it cannot prove alone: removal of the final lines, a change to the last line that stays valid, or a complete
rewrite with recomputed hashes. Recording ``head`` outside this computer (for example in the minutes) and passing
it back as ``expected_head`` closes that gap.

A record states what a person declared. It approves nothing in the engine output and authorizes no transaction.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

FILENAME = "decisions.jsonl"
DECISIONS = ("APPROVE", "REJECT", "DEFER", "ESCALATE")
COMMENT_REQUIRED = frozenset({"REJECT", "DEFER", "ESCALATE"})
GENESIS = "0" * 64
MAX_AUTHOR = 120
MAX_COMMENT = 2000
MAX_LOG_BYTES = 5 * 1024 * 1024
FIELDS = {"seq", "item", "decision", "author", "authorStatus", "recordedAt", "comment", "supersedes", "prev"}

try:
    import fcntl
except ImportError:  # Windows: one server per workspace is assumed (the in-process lock still applies)
    fcntl = None

_lock = threading.Lock()


@contextlib.contextmanager
def _exclusive(review: Path):
    """One writer at a time: between threads, and between server processes where file locks exist."""
    with _lock:
        if fcntl is None:
            yield
            return
        fd = os.open(review, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


class DecisionError(ValueError):
    """The submitted decision is not acceptable (HTTP 400)."""


class ChainError(RuntimeError):
    """The stored register fails verification; nothing may be added to it (HTTP 409)."""


def _clean(value: object, name: str, limit: int, *, multiline: bool = False) -> str:
    if not isinstance(value, str):
        raise DecisionError(f"{name} must be text")
    value = value.replace("\r\n", "\n").strip()
    if len(value) > limit:
        raise DecisionError(f"{name} is longer than {limit} characters")
    for ch in value:
        # Cc: control characters; Cf: invisible/bidirectional formatting; Cs: lone surrogates (not valid UTF-8)
        if unicodedata.category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"} and not (multiline and ch == "\n"):
            raise DecisionError(f"{name} contains unsupported characters")
    return value


def parse_request(body: object, item_ids: set[str]) -> dict[str, str]:
    """Check a submitted decision. The time, author status and chain fields are never taken from the client."""
    if not isinstance(body, dict):
        raise DecisionError("Expected a JSON object")
    unknown = set(body) - {"item", "decision", "author", "comment"}
    if unknown:
        raise DecisionError(f"Unexpected field(s): {', '.join(sorted(unknown))}")
    item, decision = body.get("item"), body.get("decision")
    if not isinstance(item, str) or item not in item_ids:
        raise DecisionError("Unknown review item")
    if not isinstance(decision, str) or decision not in DECISIONS:
        raise DecisionError(f"Decision must be one of {', '.join(DECISIONS)}")
    author = _clean(body.get("author"), "Author", MAX_AUTHOR)
    if not author:
        raise DecisionError("Author is required")
    comment = _clean(body.get("comment", ""), "Comment", MAX_COMMENT, multiline=True)
    if decision in COMMENT_REQUIRED and not comment:
        raise DecisionError(f"A comment is required to {decision.lower()}")
    return {"item": item, "decision": decision, "author": author, "comment": comment}


def _record_problem(rec: object, seq: int, latest: dict[str, int], item_ids: set[str] | None) -> str | None:
    if not isinstance(rec, dict) or set(rec) != FIELDS:
        return "unexpected record structure"
    if type(rec["seq"]) is not int or rec["seq"] != seq:
        return f"sequence number is not {seq}"
    if not isinstance(rec["item"], str) or (item_ids is not None and rec["item"] not in item_ids):
        return "item is not in this review"
    if rec["authorStatus"] != "SELF_DECLARED":
        return "unexpected author status"
    try:
        parse_request({k: rec[k] for k in ("item", "decision", "author", "comment")}, {rec["item"]})
        when = datetime.fromisoformat(rec["recordedAt"])
    except (TypeError, ValueError) as exc:  # DecisionError is a ValueError
        return str(exc)
    if when.tzinfo is None:
        return "recording time has no timezone"
    if rec["supersedes"] != latest.get(rec["item"]):
        return "supersedes does not match the previous decision on this item"
    return None


def verify_bytes(raw: bytes, item_ids: set[str] | None = None, expected_head: str | None = None) -> dict:
    """Verify a register. Returns records up to the first problem, the head hash and a precise error if any."""
    records: list[dict] = []
    latest: dict[str, int] = {}
    prev = GENESIS

    def result(error: str | None = None, line: int | None = None) -> dict:
        return {"ok": error is None, "error": error, "line": line, "records": records, "head": prev, "count": len(records)}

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
            problem = _record_problem(rec, n, latest, item_ids)
            if problem:
                return result(f"Line {n}: {problem}", n)
            records.append(rec)
            latest[rec["item"]] = n
            prev = hashlib.sha256(line).hexdigest()
    if expected_head is not None and expected_head != prev:
        return result("The register does not end with the expected fingerprint (lines removed or rewritten)")
    return result()


def verify_chain(review: Path, item_ids: set[str] | None = None, expected_head: str | None = None) -> dict:
    path = review / FILENAME
    if path.is_symlink():
        return {"ok": False, "error": "The register is a symbolic link", "line": None, "records": [], "head": GENESIS, "count": 0}
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raw = b""
    return verify_bytes(raw, item_ids, expected_head)


def append_decision(review: Path, request: dict[str, str], item_ids: set[str], now: datetime | None = None) -> dict:
    """Verify the register, then append one record. Refuses to extend a register that fails verification."""
    with _exclusive(review):
        path = review / FILENAME
        state = verify_chain(review, item_ids)
        if not state["ok"]:
            raise ChainError(state["error"])
        previous = [r["seq"] for r in state["records"] if r["item"] == request["item"]]
        record = {
            "seq": state["count"] + 1, **request, "authorStatus": "SELF_DECLARED",
            "recordedAt": (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds"),
            "supersedes": previous[-1] if previous else None, "prev": state["head"],
        }
        line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
        size = path.stat().st_size if path.exists() else 0
        if size + len(line) > MAX_LOG_BYTES:
            raise DecisionError("The decision register has reached its size limit")
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        try:
            if os.write(fd, line) != len(line):
                os.ftruncate(fd, size)  # undo our own partial write only; no complete record is ever removed
                raise OSError("The decision could not be written completely")
            os.fsync(fd)
        finally:
            os.close(fd)
        return record
