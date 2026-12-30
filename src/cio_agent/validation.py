"""Verify declared source provenance and immutable-by-content fingerprints."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pydantic import ValidationError

from .loader import InputError, Settings
from .schemas import DataManifest

DATE_NOT_DECLARED = "date not declared: this review cannot be cleared"   # kept for older callers

DATA_FILES = (
    "portfolio.csv",
    "policy.csv",
    "liquidity.csv",
    "managers.csv",
    "compliance.csv",
    "meta.json",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_manifest(data_dir: Path, settings: Settings, *, generated_meta: bool = False) -> DataManifest:
    """The engine's check of the manifest (contract 3.0, sections 3.2 and 3.4).

    ``generated_meta`` is the local server's in-process statement that it wrote ``meta.json`` itself; it is never read from
    a file, an environment variable or a command-line option. That entry is then exported GENERATED."""
    path = data_dir / "data_manifest.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError(f"Manifest invalid or unreadable: {exc}") from exc
    files = raw.get("files") if isinstance(raw, dict) else None
    if isinstance(files, dict) and any(isinstance(r, dict) and r.get("as_of_basis") == "GENERATED" for r in files.values()):
        raise InputError("Manifest declares an as_of_basis of GENERATED: no manifest may (contract 3.0, section 3.2)")
    try:
        manifest = DataManifest.model_validate(raw)
    except (ValueError, ValidationError) as exc:
        raise InputError(f"Manifest invalid or unreadable: {exc}") from exc
    if set(manifest.files) != set(DATA_FILES):
        raise InputError("Manifest must declare exactly the six required source files")
    for filename in DATA_FILES:
        record = manifest.files[filename]
        if record.as_of_basis == "FILE" and filename != "portfolio.csv":
            raise InputError(f"Manifest {filename}: as_of_basis FILE is allowed on portfolio.csv only")
        if generated_meta and filename == "meta.json" and record.as_of_basis != "NOT_DECLARED":
            raise InputError("Manifest meta.json: a file the workspace wrote carries no declared date")
        if record.as_of is not None:
            if record.as_of.tzinfo is None or record.as_of.utcoffset() is None:
                raise InputError(f"Manifest {filename} requires an as_of timestamp with timezone")
            # M3: a date after the cutoff or beyond the age limit still stops the run; only an undated file is exported
            if record.as_of > settings.data_cutoff:
                raise InputError(f"Manifest {filename} is after data cutoff")
            elif (settings.data_cutoff - record.as_of).total_seconds() > settings.max_valuation_age_days * 86400:
                raise InputError(f"Manifest {filename} is stale")
        if record.classification != manifest.classification:
            raise InputError(f"Manifest classification mismatch: {filename}")
        try:
            actual_hash = sha256_file(data_dir / filename)
        except OSError as exc:
            raise InputError(f"Cannot hash manifest input {filename}: {exc}") from exc
        if actual_hash != record.sha256:
            raise InputError(f"SHA-256 mismatch: {filename}; refuse to continue")
    return manifest
