"""Append-only, hash-chained register of committee decisions for one saved review.

Each line of ``decisions.jsonl`` is one JSON object. ``prev`` is the SHA-256 of the exact bytes of the previous
line (without its newline); the first line uses 64 zeros. Nothing is ever edited or removed: a correction is a new
record for the same item, and the latest record for an item is the one in force.

What the chain proves: changing, inserting, reordering or removing a line before the last one is detected.
What it cannot prove alone: removal of the final lines, a change to the last line that stays valid, or a complete
rewrite with recomputed hashes. Recording ``head`` outside this computer (for example in the minutes) and passing
it back as ``expected_head`` closes that gap (a receipt, cio_agent.receipt).

Each record also carries ``anchors``: the heads of the review's Control journal (controls.jsonl) and of the workspace's
Analyst call journal (analyst_calls.jsonl) when the decision was recorded. The register thereby commits to both
journals as they stood then: a receipt of the register also reveals a changed last line or removed final lines in
them (cio_agent.integrity compares each anchor with the journal). Records written before 1.0.0rc3 have no anchors and
stay valid.

A record states what a person declared. It approves nothing in the engine output and authorizes no transaction.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from . import approval, ledger
from .approval import ReviewNotCleared, RunFileUnreadable
from .ledger import GENESIS, ChainError

__all__ = ["GENESIS", "ChainError", "DecisionError", "JournalError", "ReviewNotCleared", "RunFileUnreadable", "anchors", "append_decision",
           "parse_request", "verify_bytes", "verify_chain"]

FILENAME = "decisions.jsonl"
DECISIONS = ("APPROVE", "REJECT", "DEFER", "ESCALATE")
COMMENT_REQUIRED = frozenset({"REJECT", "DEFER", "ESCALATE"})
MAX_AUTHOR = 120
MAX_COMMENT = 2000
FIELDS = {"seq", "item", "decision", "author", "authorStatus", "recordedAt", "comment", "supersedes", "prev"}
ANCHORS = ("controls", "analystCalls")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


class DecisionError(ValueError):
    """The submitted decision is not acceptable (HTTP 400)."""


class JournalError(ChainError):
    """Another journal the decision would anchor fails verification (HTTP 409); nothing is recorded."""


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
    if not isinstance(rec, dict) or set(rec) - {"anchors"} != FIELDS:
        return "unexpected record structure"
    if "anchors" in rec and not (isinstance(rec["anchors"], dict) and set(rec["anchors"]) == set(ANCHORS)
                                 and all(isinstance(v, str) and HEX64.match(v) for v in rec["anchors"].values())):
        return "unexpected anchors"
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


def _check(item_ids: set[str] | None) -> ledger.Check:
    def check(rec: dict, seq: int, earlier: list[dict]) -> str | None:
        return _record_problem(rec, seq, {r["item"]: r["seq"] for r in earlier}, item_ids)
    return check


def verify_bytes(raw: bytes, item_ids: set[str] | None = None, expected_head: str | None = None) -> dict:
    """Verify a register. Returns records up to the first problem, the head hash and a precise error if any."""
    return ledger.verify_bytes(raw, _check(item_ids), expected_head)


def verify_chain(review: Path, item_ids: set[str] | None = None, expected_head: str | None = None) -> dict:
    return ledger.verify_file(review / FILENAME, _check(item_ids), expected_head)


def anchors(review: Path) -> dict[str, str]:
    """Current heads of the review's Control journal and of the workspace's Analyst call journal (``review`` is
    workspace/reviews/<run id>). Raises JournalError if either fails verification: the register never vouches for a
    journal that is already altered."""
    from .analyst import verify_calls  # imported here: analyst and control do not depend on this module
    from .control import verify_journal
    heads = {}
    for name, label, state in (("controls", "Control journal", verify_journal(review)),
                               ("analystCalls", "Analyst call journal", verify_calls(review.parent.parent))):
        if not state["ok"]:
            raise JournalError(f"The {label} fails verification ({state['error']})")
        heads[name] = state["head"]
    return heads


def append_decision(review: Path, request: dict[str, str], item_ids: set[str], now: datetime | None = None) -> dict:
    """Verify the register, then append one record with the anchors of the other journals. Refuses to extend a
    register that fails verification, or to anchor a journal that fails it. Under the register's lock, just before
    writing, the approval gate (cio_agent.approval.gate) reads the saved run file again: an APPROVE on a review that is
    not cleared under contract 3.0 raises ReviewNotCleared, and any decision on a run file that cannot be parsed raises
    RunFileUnreadable; nothing is written in either case."""
    def build(earlier: list[dict]) -> dict:
        previous = [r["seq"] for r in earlier if r["item"] == request["item"]]
        record = {
            **request, "authorStatus": "SELF_DECLARED",
            "recordedAt": (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds"),
            "supersedes": previous[-1] if previous else None,
            "anchors": anchors(review),     # a journal that fails integrity is reported first (spec 3.4: integrity blocks)
        }
        approval.gate(review, request["decision"])   # last read before the write, under the register's lock
        return record
    try:
        return ledger.append(review / FILENAME, build, _check(item_ids))
    except ledger.LedgerFull as exc:
        raise DecisionError("The decision register has reached its size limit") from exc
