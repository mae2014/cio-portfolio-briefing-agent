"""The approval gate of contract 3.0 (docs/CONTRACT-3.0-SPEC.md, section 3.4; lot 2).

One function, ``gate``, decides whether a decision may be written on a saved review. Every writer of the unsigned
decision register calls it under the register's lock, just before writing (cio_agent.decisions.append_decision, which
the HTTP route, and so the page, use). The replay (``register_state``, used by ``cio-control verify``, ``serve``,
``backup``, ``restore``, ``/api/integrity`` and the decisions route) applies the same rule to every ``APPROVE`` line
already written.

- ``APPROVE`` is accepted only if the verdict recomputed by the 3.0 validator on the bytes of the saved run file is
  ``DATA_QUALITY_CLEARED`` and the validator read the file as 3.0.0; never on a 2.x review (O-2). Otherwise
  ``REVIEW_NOT_CLEARED``, nothing written. A verdict that cannot be computed (the validator failed: an installation
  fault) refuses ``APPROVE`` too.
- ``DEFER``, ``REJECT`` and ``ESCALATE`` stay open on every review whose run file can be parsed (remediation). A run
  file that cannot be parsed refuses every decision: a new run is needed (code ``RUN_FILE_UNREADABLE``, proposed, not
  in section 8). An installation fault is not reported as an unreadable file.
- Three results, kept apart: integrity (the chain, computed elsewhere), eligibility of every line that reads as an
  ``APPROVE`` (eligible, ``APPROVED_NOT_CLEARED`` or ``APPROVED_UNDER_2X``), computed independently of integrity, and
  effect (what is in force), which needs both.

Only 2.0.0, 2.1.0 and 2.2.0 are historical versions (owner directive E): ``APPROVED_UNDER_2X`` is for exactly those
three, and the version is the one the validator itself read (``file_version``), never a second, laxer parse.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import contract_v3, errorlog

HISTORICAL = ("2.0.0", "2.1.0", "2.2.0")
CLEARED = "DATA_QUALITY_CLEARED"
NOT_COMPUTED = "VERDICT_NOT_COMPUTED"     # proposed code: the validator failed (installation fault), not the file
RUN_FILE = "run_output.json"
REGISTER = "decisions.jsonl"


class ReviewNotCleared(ValueError):
    """APPROVE refused: the saved review is not cleared under contract 3.0 (code REVIEW_NOT_CLEARED)."""

    code = "REVIEW_NOT_CLEARED"


class RunFileUnreadable(ValueError):
    """The saved run file cannot be parsed: no decision can be bound to it, a new run is needed (proposed code)."""

    code = "RUN_FILE_UNREADABLE"


def _no_constant(name: str) -> None:
    raise ValueError(name)


def _parses(raw: bytes) -> bool:
    """Standard JSON object (no NaN or Infinity; one leading byte order mark allowed, as the readers allow it)."""
    try:
        return isinstance(json.loads(raw.decode("utf-8-sig"), parse_constant=_no_constant), dict)
    except (ValueError, RecursionError):
        return False


def verdict(review: Path) -> dict[str, Any]:
    """The 3.0 verdict on the bytes of the saved run file: {state, version, codes, parsed, computed}.

    ``state`` is the validator's state, or VERDICT_NOT_COMPUTED when the validator failed. ``version`` is the validator's
    own ``file_version``. ``parsed`` is False when the file is absent, UNREADABLE, or not a JSON object."""
    try:
        raw = (Path(review) / RUN_FILE).read_bytes()
    except OSError:
        return {"state": None, "version": None, "codes": [], "parsed": False, "computed": False}
    try:
        report = contract_v3.validate_bytes(raw)
    except Exception as exc:     # an installation fault: APPROVE refused; the file is judged by a strict parse alone
        errorlog.log_exception("VERDICT_NOT_COMPUTED", exc)
        return {"state": NOT_COMPUTED, "version": None, "codes": [], "parsed": _parses(raw), "computed": False}
    version = report.get("file_version")
    state = report.get("state")
    return {"state": state, "version": version if isinstance(version, str) else None, "codes": list(report.get("codes") or []),
            "parsed": state != "UNREADABLE" and _parses(raw), "computed": True}


def approvable(v: dict[str, Any]) -> bool:
    """APPROVE is admissible: cleared by the 3.0 validator, and read as a 3.0.0 file (never 2.x). A verdict that was
    not computed has the state VERDICT_NOT_COMPUTED and no version, so it is never admissible."""
    return v["state"] == CLEARED and v["version"] == contract_v3.VERSION


def describe(v: dict[str, Any]) -> str:
    """Verdict and contract version only (no new sentence): "DATA_QUALITY_CLEARED, contract 2.2.0"."""
    return ", ".join(x for x in (v["state"] or "UNREADABLE", f"contract {v['version']}" if v["version"] else None) if x)


def gate(review: Path, decision: str) -> dict[str, Any]:
    """Called by every writer, under the register's lock, just before writing. Raises ReviewNotCleared or
    RunFileUnreadable; returns the verdict it used otherwise."""
    v = verdict(review)
    if decision == "APPROVE" and not approvable(v):
        raise ReviewNotCleared(f"REVIEW_NOT_CLEARED ({describe(v)})")
    if not v["parsed"]:
        raise RunFileUnreadable(f"RUN_FILE_UNREADABLE ({describe(v)})")
    return v


def eligibility_code(v: dict[str, Any]) -> str | None:
    """None for an eligible APPROVE line; otherwise its code."""
    if approvable(v):
        return None
    return "APPROVED_UNDER_2X" if v["version"] in HISTORICAL else "APPROVED_NOT_CLEARED"


def approve_lines(review: Path) -> list[dict[str, Any]]:
    """Every line of the register that reads as an APPROVE, whatever the chain: {line, item}. ``line`` is the position
    in the file (1-based). Lines that are not JSON objects are skipped: integrity reports them."""
    try:
        raw = (Path(review) / REGISTER).read_bytes()
    except OSError:
        return []
    out = []
    for n, line in enumerate(raw.split(b"\n"), start=1):
        try:
            rec = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            continue
        if isinstance(rec, dict) and rec.get("decision") == "APPROVE":
            item = rec.get("item")
            out.append({"line": n, "item": item if isinstance(item, str) else None})
    return out


def register_state(review: Path, chain: dict[str, Any]) -> dict[str, Any]:
    """Eligibility and effect of an unsigned register; integrity is ``chain`` itself.

    Eligibility is computed independently of integrity, on every line that reads as an APPROVE. When the chain fails at
    line n, line n - 1 may be the altered one (its successor's ``prev`` no longer matches), so every line from n - 1 on
    is flagged ``vouched: False``; it is still named. Effect: nothing is in force when integrity fails; otherwise only
    the latest line of an item can be in force, and an APPROVE line only when it is eligible."""
    v = verdict(review)
    code = eligibility_code(v)
    first_unvouched = None if chain["ok"] else max(1, (chain.get("line") or 1) - 1)
    ineligible = [{"line": a["line"], "item": a["item"], "code": code, "verdict": v["state"] or "UNREADABLE", "version": v["version"],
                   "vouched": first_unvouched is None or a["line"] < first_unvouched}
                  for a in approve_lines(review) if code is not None]
    latest: dict[str, dict] = {}
    for r in chain["records"]:
        latest[r["item"]] = r
    in_force = {item: {"line": r["seq"], "decision": r["decision"]} for item, r in latest.items()
                if chain["ok"] and not (r["decision"] == "APPROVE" and code is not None)}
    approved = sorted(item for item, e in in_force.items() if e["decision"] == "APPROVE")
    return {"integrity": "PASS" if chain["ok"] else "FAIL", "verdict": v["state"], "version": v["version"],
            "ineligible": ineligible, "in_force": in_force, "approved": approved}
