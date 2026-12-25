"""Back up and restore a workspace: `cio-control backup` and `cio-control restore <archive>`.

The archive is a zip file named cio-control-backup-<UTC time>.zip. It holds every file of the workspace (saved
reviews, their settings, decision registers and Control journals, the Analyst journals) except the error log
(logs/), under ``workspace/``, and ``MANIFEST.json``: format, time, version, and the size and SHA-256 of each file.
It is written beside the workspace by default, never sent anywhere. It holds client data: keep it like the workspace.

Restore, in this order, and nothing is written to the workspace before the last step:
1. the manifest is read; the archive must hold exactly the files it lists, under safe relative paths;
2. every file is extracted into a temporary folder next to the workspace and checked against its size and SHA-256;
3. every chain of that copy is verified (cio_agent.integrity), and each decision register named by a receipt
   (``expect``, cio_agent.receipt) is compared with it;
4. only then the copy replaces the workspace in one rename. An existing workspace is never overwritten without
   ``force``; with it, the existing workspace is kept aside as ``<workspace>.before-restore-<time>``.
Any failure removes the temporary folder and leaves the workspace as it was.

The manifest is not signed: it detects an altered or truncated archive, not a forger who rewrites both a file and its
fingerprint. The hash chains of the journals still reveal an edited register (step 3), except a changed last line or
removed final lines: only a receipt kept elsewhere reveals those.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import unicodedata
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from . import __version__, keystore, safeio, vault
from .integrity import check_workspace

FORMAT = "cio-control-backup"
FORMAT_VERSION = 1
MANIFEST = "MANIFEST.json"
PREFIX = "workspace/"
SKIPPED = ("logs", ".server")   # .server: the running server's hand-off file (a secret), never archived
PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]{0,127}\Z")
MAX_FILES = 20000
MAX_RESTORE_BYTES = 2 * 1024 ** 3   # total a restore may write (SEC-006); cio-control restore --max-size
MAX_RATIO = 200                     # declared total / archive size
FREE_MARGIN = 1.10                  # free space needed: the declared total plus 10 %
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class BackupError(RuntimeError):
    """The backup or the restore is refused; the message says why. Nothing was changed."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stamp(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _safe(rel: str) -> bool:
    """A relative path of plain names: no folder above, no absolute path, no drive, no hidden trick."""
    parts = PurePosixPath(rel).parts
    return bool(parts) and "\\" not in rel and not rel.startswith("/") and all(
        PART.match(p) and p not in (".", "..") and not p.endswith(".") and p.split(".")[0].upper() not in RESERVED for p in parts)


def _collisions(paths: list[str]) -> str | None:
    """A path that would land on another one on some platform: same name ignoring case or Unicode form (macOS,
    Windows), or a file that is also a folder of another entry. Returns the first such path."""
    seen: dict[str, str] = {}
    for rel in paths:
        key = unicodedata.normalize("NFC", rel).casefold()
        if key in seen:
            return rel
        seen[key] = rel
    folders = {"/".join(PurePosixPath(k).parts[:i]) for k in seen for i in range(1, len(PurePosixPath(k).parts))}
    return next((seen[k] for k in seen if k in folders), None)


def _files(workspace: Path) -> list[tuple[str, Path]]:
    out = []
    for path in sorted(workspace.rglob("*")):
        rel = path.relative_to(workspace)
        if rel.parts[0] in SKIPPED or any(part.startswith(safeio.STAGING) for part in rel.parts):
            continue        # an incomplete save is evidence left in place, reported by verify; never archived
        if path.is_symlink():
            raise BackupError(f"The workspace holds a symbolic link, which is not backed up: {rel.as_posix()}")
        if path.is_file():
            if not _safe(rel.as_posix()):
                raise BackupError(f"A file name cannot be backed up safely: {rel.as_posix()}")
            out.append((rel.as_posix(), path))
    return out


def backup(workspace: Path, out_dir: Path | None = None, now: datetime | None = None, *,
           encrypt: tuple[str, dict] | None = None) -> Path:
    """Write the archive and return its path. A workspace whose chains fail is backed up as it is (it may be the
    evidence); `cio-control backup` says so, and such an archive is refused at restore. ``encrypt`` (workspace id,
    keychain entry) writes an encrypted archive (cio_agent.vault, SEC-C stage 1) instead: the same ZIP, sealed as it is
    written, so its plain content never reaches the disk."""
    workspace = Path(workspace)
    if not workspace.is_dir():
        raise BackupError(f"There is no workspace at {workspace}")
    files = _files(workspace)
    stamp = _stamp(now)
    manifest = {"format": FORMAT, "formatVersion": FORMAT_VERSION, "created": stamp, "version": __version__,
                "files": [{"path": rel, "size": path.stat().st_size, "sha256": _sha256(path)} for rel, path in files]}
    out_dir = Path(out_dir) if out_dir else workspace.resolve().parent / "backups"
    safeio.private_root(out_dir)
    target = out_dir / f"cio-control-backup-{stamp}{vault.SUFFIX if encrypt else '.zip'}"
    if target.exists():
        raise BackupError(f"An archive with this name already exists: {target}")
    partial = target.with_name(target.name + ".partial")
    try:
        with safeio.open_private_new(partial) as stream:        # 0600 from creation (SEC-002)
            sink = vault.seal(stream, *encrypt) if encrypt else stream
            with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED) as z:
                for rel, path in files:
                    z.write(path, PREFIX + rel)
                z.writestr(MANIFEST, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
            if encrypt:
                sink.close()                                    # the final, authenticated chunk
            stream.flush()
            safeio.sync_fd(stream.fileno())
        for entry, (rel, path) in zip(manifest["files"], files):     # nothing changed while it was read
            if path.stat().st_size != entry["size"] or _sha256(path) != entry["sha256"]:
                raise BackupError(f"A file changed during the backup: {rel}. Stop the server and try again")
        os.replace(partial, target)
        safeio.fsync_dir(out_dir)
    finally:
        partial.unlink(missing_ok=True)
    return target


def _read_manifest(z: zipfile.ZipFile) -> list[dict]:
    try:
        manifest = json.loads(z.read(MANIFEST).decode("utf-8"))
    except KeyError:
        raise BackupError("The archive has no manifest: it is not a CIO Control backup") from None
    except (ValueError, UnicodeDecodeError):
        raise BackupError("The manifest is not readable") from None
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or manifest.get("formatVersion") != FORMAT_VERSION:
        raise BackupError("The archive is not a CIO Control backup of a known format")
    entries = manifest.get("files")
    if not isinstance(entries, list) or len(entries) > MAX_FILES:
        raise BackupError("The manifest does not list the files")
    for e in entries:
        if (not isinstance(e, dict) or set(e) != {"path", "size", "sha256"} or not isinstance(e["path"], str) or not _safe(e["path"])
                or type(e["size"]) is not int or e["size"] < 0 or not isinstance(e["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", e["sha256"])):
            raise BackupError("The manifest holds an entry that is not valid")
    listed = [PREFIX + e["path"] for e in entries]
    names = [i.filename for i in z.infolist()]
    if len(set(listed)) != len(listed) or len(set(names)) != len(names):
        raise BackupError("The archive lists a file twice")
    clash = _collisions([e["path"] for e in entries])
    if clash:
        raise BackupError(f"The archive holds paths that would collide on some systems: {clash}; nothing was restored")
    if set(names) != set(listed) | {MANIFEST}:
        extra, missing = sorted(set(names) - set(listed) - {MANIFEST}), sorted(set(listed) - set(names))
        raise BackupError("The archive does not hold exactly the files of its manifest"
                          + (f"; not listed: {', '.join(extra[:5])}" if extra else "") + (f"; missing: {', '.join(missing[:5])}" if missing else ""))
    return entries


def _limits(entries: list[dict], archive: Path, parent: Path, max_bytes: int) -> None:
    """Before anything is written: what the archive declares must fit the limits and the free space (SEC-006). The
    sizes actually extracted are checked again, file by file, against these declarations."""
    total = sum(e["size"] for e in entries)
    if total > max_bytes:
        raise BackupError(f"The archive would write {total} bytes, above the restore limit of {max_bytes} bytes "
                          "(cio-control restore --max-size); nothing was restored")
    packed = max(Path(archive).stat().st_size, 1)
    if total > MAX_RATIO * packed:
        raise BackupError(f"The archive expands more than {MAX_RATIO} times its size ({total} bytes from {packed}); "
                          "nothing was restored")
    free = shutil.disk_usage(parent).free
    if free < total * FREE_MARGIN:
        raise BackupError(f"Not enough free space: the restore needs {int(total * FREE_MARGIN)} bytes, {free} are free; "
                          "nothing was restored")


def _extract(z: zipfile.ZipFile, e: dict, temp: Path) -> None:
    """Extract one listed file into the temporary folder and check its size and fingerprint."""
    dest = temp.joinpath(*PurePosixPath(e["path"]).parts)
    safeio.private_dir(temp, dest.parent)
    digest, size = hashlib.sha256(), 0
    if z.getinfo(PREFIX + e["path"]).file_size != e["size"]:
        raise BackupError(f"The archive is altered: {e['path']} does not match its fingerprint; nothing was restored")
    try:
        with z.open(PREFIX + e["path"]) as src, safeio.open_private_new(dest) as f:
            for chunk in iter(lambda: src.read(1 << 20), b""):
                size += len(chunk)
                if size > e["size"]:
                    break
                digest.update(chunk)
                f.write(chunk)
    except (zipfile.BadZipFile, EOFError, zlib.error, ValueError, NotImplementedError):
        size = -1                                 # damaged compressed data or checksum
    if size != e["size"] or digest.hexdigest() != e["sha256"]:
        raise BackupError(f"The archive is altered: {e['path']} does not match its fingerprint; nothing was restored")


def restore(archive: Path, workspace: Path, force: bool = False, now: datetime | None = None,
            expect: dict[str, str] | None = None, max_bytes: int = MAX_RESTORE_BYTES, opener=None) -> dict:
    """Restore the archive into ``workspace``. Returns {workspace, files, reviews, keptAside}. Raises BackupError.

    An encrypted archive needs ``opener(archive, stream)``, which decrypts it (cio_agent.vault). It is decrypted, and
    every part authenticated, into a private temporary folder beside the workspace, restored from there with the same
    checks as any archive, and that folder is deleted whatever happens."""
    archive, workspace = Path(archive), Path(workspace)
    if archive.is_file() and vault.is_encrypted(archive):
        if opener is None:
            raise BackupError("This archive is encrypted: open it with this workspace's keychain or its recovery code")
        parent = workspace.resolve().parent
        parent.mkdir(parents=True, exist_ok=True)
        clear = Path(tempfile.mkdtemp(prefix=".cio-decrypt-", dir=parent))      # 0700
        try:
            safeio.restrict(clear)
            plain = clear / "archive.zip"
            try:
                with safeio.open_private_new(plain) as out:
                    opener(archive, out)
            except (vault.VaultError, keystore.KeyStoreError) as exc:
                raise BackupError(f"{exc}; nothing was restored") from None
            return _restore(plain, workspace, force, now, expect, max_bytes)
        finally:
            shutil.rmtree(clear, ignore_errors=True)
    return _restore(archive, workspace, force, now, expect, max_bytes)


def _workspace_id(folder: Path) -> str | None:
    try:
        return json.loads(safeio.read_text(folder / "workspace.json"))["workspaceId"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _carry_security_state(current: Path, restored: Path) -> list[str]:
    """F-06 and F-05: a restore never turns encryption or signing off. The workspace being replaced keeps, in the
    restored copy, its encryption marker, its signed state (workspace.json) and its reviewer register when the archive's
    is an earlier state of it. An archive whose register is not an earlier state of this workspace's is refused.
    Applies only to the same workspace (same id, or an archive with no id). Returns the names carried over."""
    if not (current / "workspace.json").exists() or _workspace_id(restored) not in (None, _workspace_id(current)):
        return []
    carried = []
    if (current / vault.MARKER).exists() and not (restored / vault.MARKER).exists():
        safeio.write_private(restored / vault.MARKER, safeio.read_private(current / vault.MARKER))
        carried.append(vault.MARKER)
    mine = json.loads(safeio.read_text(current / "workspace.json"))
    theirs = json.loads(safeio.read_text(restored / "workspace.json")) if (restored / "workspace.json").exists() else {}
    if "signedSince" in mine and theirs.get("signedSince") != mine["signedSince"]:
        safeio.replace_private(restored / "workspace.json", json.dumps({**theirs, **mine}, indent=2) + "\n")
        carried.append("workspace.json")
    register = "reviewers.jsonl"
    if (current / register).exists():
        now_raw = safeio.read_private(current / register)
        then_raw = safeio.read_private(restored / register) if (restored / register).exists() else b""
        if not now_raw.startswith(then_raw):
            if not then_raw.startswith(now_raw):
                raise BackupError("The archive's reviewer register is not an earlier state of this workspace's register; "
                                  "nothing was restored")
        elif now_raw != then_raw:
            safeio.replace_private(restored / register, now_raw)   # the newer register: revocations are never rolled back
            carried.append(register)
    return carried


def _restore(archive: Path, workspace: Path, force: bool, now: datetime | None, expect: dict[str, str] | None,
             max_bytes: int) -> dict:
    if workspace.is_symlink():
        raise BackupError("The workspace is a symbolic link; restore into a real folder")
    occupied = workspace.exists() and (not workspace.is_dir() or any(workspace.iterdir()))
    if occupied and not force:
        raise BackupError(f"{workspace} already holds files; nothing was replaced. Add --force to replace it "
                          "(the current workspace is then kept aside, not deleted)")
    try:
        z = zipfile.ZipFile(archive)
    except (OSError, zipfile.BadZipFile) as exc:
        raise BackupError(f"The archive cannot be opened: {type(exc).__name__}") from None
    parent = workspace.resolve().parent
    parent.mkdir(parents=True, exist_ok=True)
    with z:
        entries = _read_manifest(z)
        _limits(entries, archive, parent, max_bytes)
    temp = Path(tempfile.mkdtemp(prefix=".cio-restore-", dir=parent))   # 0700, on the workspace's file system
    try:
        safeio.restrict(temp)                                               # Windows: private ACL, inherited below
        with zipfile.ZipFile(archive) as z:
            for e in entries:
                _extract(z, e, temp)
        carried = _carry_security_state(workspace, temp) if workspace.is_dir() and not workspace.is_symlink() else []
        state = check_workspace(temp, expect)
        if not state["ok"]:
            p = state["problems"][0]
            where = f" of review {p['review']['id']}" if p["review"] else ""
            raise BackupError(f"The archive holds a journal that fails verification: {p['file']}{where} ({p['error']}); nothing was restored")
        kept = None
        if workspace.exists() or workspace.is_symlink():
            kept = workspace.with_name(f"{workspace.name}.before-restore-{_stamp(now)}")
            if kept.exists():
                raise BackupError(f"{kept} already exists; nothing was replaced")
            os.replace(workspace, kept)
        try:
            os.replace(temp, workspace)
        except OSError:
            if kept is not None:
                os.replace(kept, workspace)   # put the workspace back as it was
            raise
        if kept is not None and not any(kept.iterdir()):
            kept.rmdir()
            kept = None
        return {"workspace": workspace, "files": len(entries), "reviews": state["reviews"], "keptAside": kept,
                "securityKept": carried}
    finally:
        if temp.exists():
            shutil.rmtree(temp, ignore_errors=True)
