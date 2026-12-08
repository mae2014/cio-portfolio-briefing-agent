"""Consent to send fields of a run to a model provider: per workspace, recorded, revocable, off by default.

A consent covers one provider, one model and one list of fields (``scope_of``). If any of them changes it no longer
applies. A register that fails verification is treated as no consent.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import ledger
from .decisions import MAX_AUTHOR, _clean

FILENAME = "analyst_consent.jsonl"
NOTICE = 2  # version of the text shown before consenting; a new text asks again
FIELDS = {"seq", "prev", "action", "author", "authorStatus", "recordedAt", "scope", "provider", "model"}


def scope_of(config) -> str:
    """Fingerprint of what is consented to. ``sent_fields`` is read now, so a change in code changes the scope."""
    from .analyst import sent_fields
    data = {"provider": config.provider, "model": config.model, "fields": sent_fields(), "notice": NOTICE}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _check(rec: dict, seq: int, _earlier: list) -> str | None:
    if set(rec) != FIELDS or type(rec["seq"]) is not int or rec["seq"] != seq:
        return "unexpected record structure"
    if rec["action"] not in ("GRANT", "REVOKE") or rec["authorStatus"] != "SELF_DECLARED":
        return "unexpected action"
    try:
        if not _clean(rec["author"], "Author", MAX_AUTHOR) or datetime.fromisoformat(rec["recordedAt"]).tzinfo is None:
            return "unexpected author or time"
    except (TypeError, ValueError):
        return "unexpected author or time"
    if not isinstance(rec["scope"], str) or not re.fullmatch(r"[0-9a-f]{64}", rec["scope"]):
        return "unexpected scope"
    if not all(isinstance(rec[k], str) and rec[k] for k in ("provider", "model")):
        return "unexpected provider"
    return None


def verify_register(workspace: Path) -> dict:
    """Verify analyst_consent.jsonl: every fingerprint, every line."""
    return ledger.verify_file(workspace / FILENAME, _check)


def consent_state(workspace: Path, config) -> dict:
    state = verify_register(workspace)
    last = state["records"][-1] if state["ok"] and state["records"] else None
    active = bool(last and last["action"] == "GRANT" and last["scope"] == scope_of(config))
    return {"active": active, "record": last, "history": state["records"], "ok": state["ok"], "error": state["error"]}


def record_consent(workspace: Path, action: object, author: object, scope: object, config) -> dict:
    """Append a grant or a revocation. ``scope`` must be the one shown to the person. Raises ValueError."""
    if action not in ("GRANT", "REVOKE"):
        raise ValueError("Action must be GRANT or REVOKE")
    name = _clean(author, "Author", MAX_AUTHOR)
    if not name:
        raise ValueError("Author is required")
    if scope != scope_of(config):
        raise ValueError("What is sent has changed; read it again before consenting")
    workspace.mkdir(parents=True, exist_ok=True)
    return ledger.append(workspace / FILENAME, lambda _: {
        "action": action, "author": name, "authorStatus": "SELF_DECLARED", "scope": scope, "provider": config.provider, "model": config.model,
        "recordedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}, _check)
