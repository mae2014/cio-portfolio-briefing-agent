"""Verify declared source provenance and immutable-by-content fingerprints."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pydantic import ValidationError

from .loader import InputError, Settings
from .schemas import DataManifest

DATE_NOT_DECLARED = "date not declared: this review cannot be cleared"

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


def validate_manifest(data_dir: Path, settings: Settings) -> DataManifest:
    path = data_dir / "data_manifest.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        manifest = DataManifest.model_validate(raw)
    except (OSError, ValueError, ValidationError) as exc:
        raise InputError(f"Manifest invalid or unreadable: {exc}") from exc
    if set(manifest.files) != set(DATA_FILES):
        raise InputError("Manifest must declare exactly the six required source files")
    for filename in DATA_FILES:
        record = manifest.files[filename]
        if record.as_of.tzinfo is None or record.as_of.utcoffset() is None:
            raise InputError(f"Manifest {filename} requires an as_of timestamp with timezone")
        if record.as_of_basis == "NOT_DECLARED":
            # C-1 (owner decision, 22 Dec 2026): contract 2.2 cannot say "date unknown" (asOf is a required timestamp),
            # so an undated required input stops the run instead of being exported as received at the cutoff.
            raise InputError(f"Manifest {filename}: {DATE_NOT_DECLARED}")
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
