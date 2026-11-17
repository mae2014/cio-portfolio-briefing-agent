"""Create audit evidence. Local files are NOT WORM/immutable storage."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from . import __version__
from .validation import DATA_FILES, sha256_file


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_audit(
    audit_dir: Path,
    *,
    status: str,
    config_path: Path,
    data_dir: Path,
    briefing: str | None,
    exceptions: list[dict[str, object]],
    errors: list[str] | None = None,
) -> Path:
    """Write-once filename with exclusive creation; host admins can still alter local files."""
    audit_dir.mkdir(parents=True, exist_ok=True)
    observed_hashes: dict[str, str] = {}
    for filename in (*DATA_FILES, "data_manifest.json"):
        path = data_dir / filename
        if path.is_file():
            observed_hashes[filename] = sha256_file(path)
    if config_path.is_file():
        observed_hashes["config"] = sha256_file(config_path)
    stamp = datetime.now(timezone.utc)
    run_id = f"{stamp.strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:12]}"
    payload = {
        "run_id": run_id,
        "created_at_utc": stamp.isoformat(),
        "status": status,
        "approval_status": "DRAFT_UNAPPROVED" if briefing is not None else ("NOT_APPLICABLE" if status == "VALIDATED_ONLY" else "BLOCKED"),
        "rule_version": __version__,
        "source_sha256": observed_hashes,
        "briefing_sha256": sha256_text(briefing) if briefing is not None else None,
        "exception_count": len(exceptions),
        "exceptions": exceptions,
        "errors": errors or [],
        "audit_storage_note": "Local JSON is not immutable/WORM; use a governed append-only store for production.",
    }
    path = audit_dir / f"{run_id}.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return path
