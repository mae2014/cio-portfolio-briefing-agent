"""``cio-control encryption``: encrypted backups, SEC-C stage 1 (cio_agent.vault). Opt-in, per workspace.

- ``setup``: a workspace key in this account's keychain and a recovery code, shown once and typed back. From then on
  every backup of this workspace is encrypted; if the keychain is unavailable, no backup is written (no plaintext
  fallback). ``cio-control backup --plaintext`` still writes a plain archive, only when asked by name.
- ``verify-recovery``: checks a recovery code, and with ``--archive`` opens that archive with the code alone and
  verifies every journal in it. Changes nothing. Required once at set-up, then twice a year (the recovery drill).
- ``rotate``: a new workspace key; the key block of every archive in the backup folder is rewritten.
- ``new-code``: a new recovery code and a new workspace key, when the old code is lost or exposed.
- ``adopt ARCHIVE``: on a new computer, put the workspace key back into this keychain from an archive and the code.
- ``status``: the key store, the key version, and every archive in the backup folder, encrypted or not.
"""

from __future__ import annotations

import argparse
import getpass
import shutil
import sys
import tempfile
from pathlib import Path

from . import keystore, safeio, vault
from .backup import BackupError, restore
from .signing import SigningError, workspace_id


def _code(prompt: str = "Recovery code: ", read=getpass.getpass) -> bytes:
    return vault.parse_code(read(prompt))


def _show_and_confirm(code: str, read=getpass.getpass, out=print) -> None:
    out("\nRecovery code (shown once; write it down and keep it where two people of the institution can find it, not on "
        f"this computer):\n\n    {code}\n\nSystelia cannot recover it. Losing both this code and this keychain makes the "
        "encrypted archives unreadable.\n")
    if vault.parse_code(read("Type the code to confirm it was recorded: ")) != vault.parse_code(code):
        raise vault.VaultError("The code typed does not match; nothing was stored")


def drill(archive: Path, code: bytes, workspace: Path | None = None) -> dict:
    """Open ``archive`` with the code alone, restore it into a temporary folder, verify every journal, delete it."""
    scratch = Path(tempfile.mkdtemp(prefix=".cio-drill-", dir=(Path(workspace).resolve().parent if workspace else None)))
    try:
        safeio.restrict(scratch)
        return restore(archive, scratch / "workspace", opener=lambda a, out: vault.open_to(a, out, code=code))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cio-control encryption", description=__doc__.split("\n\n")[0])
    p.add_argument("--workspace", type=Path, default=None)
    p.add_argument("--backups", type=Path, default=None, help="backup folder (default: backups/ beside the workspace)")
    sub = p.add_subparsers(dest="action", required=True)
    for name in ("setup", "status", "rotate", "new-code", "repair-marker"):
        sub.add_parser(name)
    v = sub.add_parser("verify-recovery")
    v.add_argument("--archive", type=Path)
    a = sub.add_parser("adopt")
    a.add_argument("archive", type=Path)
    return p


def main(argv: list[str], default_workspace: Path, read=getpass.getpass, out=print) -> int:
    args = parser().parse_args(argv)
    workspace = args.workspace or default_workspace
    backups = args.backups or Path(workspace).resolve().parent / "backups"
    try:
        if args.action == "setup":
            ws_id = workspace_id(workspace, create=True)
            if vault.enabled(workspace):
                raise vault.VaultError("Encrypted backups are already set up for this workspace")
            out(f"Key store: {keystore.store_name()}")
            code, entry = vault.prepare_setup(ws_id)
            _show_and_confirm(code, read, out)
            vault.commit_setup(workspace, ws_id, entry)
            out("Set up. Every backup of this workspace is now encrypted. Run the recovery drill once now:\n"
                "  cio-control backup, then cio-control encryption verify-recovery --archive <that archive>")
        elif args.action == "status":
            ws_id = vault.enabled(workspace)
            out(f"Encrypted backups: {'on' if ws_id else 'off'}")
            if ws_id:
                out(f"Key store: {keystore.store_name()}; key version {vault.current_key(ws_id)['version']}")
            for item in map(vault.describe, vault.archives(backups) + sorted(Path(backups).glob("*.zip"))):
                out(f"  {item['path'].name}: " + (f"encrypted, key version {item['kekVersion']}" if item["encrypted"]
                                                  else "UNENCRYPTED archive"))
        elif args.action == "verify-recovery":
            ws_id = vault.enabled(workspace)
            code = _code(read=read)
            if ws_id:
                vault.check_code(vault.current_key(ws_id), code, ws_id)
                out("The code opens this workspace's key.")
            if args.archive:
                result = drill(args.archive, code, workspace)
                out(f"The archive opens with the code alone: {result['files']} file(s), {result['reviews']} review(s), every chain "
                    "verified. Nothing was changed. Record the date, the archive and the people present.")
            elif not ws_id:
                raise vault.VaultError("Encrypted backups are not set up here; give --archive to test a code on an archive")
        elif args.action == "rotate":
            ws_id = _required(workspace)
            result = vault.rotate(ws_id, backups, _code(read=read))
            _report(result, out)
            out(f"Key version {result['version']}. Copies made earlier elsewhere still open with the old key and the code.")
        elif args.action == "new-code":
            ws_id = _required(workspace)
            if vault.interrupted(ws_id):
                _report(vault.finish(ws_id, backups), out)
                out("An interrupted change of key was finished first.")
            code, entry = vault.prepare_new_code(ws_id)
            _show_and_confirm(code, read, out)
            result = vault.commit_new_code(ws_id, backups, entry)
            _report(result, out)
            out(f"Key version {result['version']}: the workspace key was replaced with the code, so the old code opens no "
                "archive written from now on. Archives listed as skipped, and copies elsewhere, still open with the "
                "previous code: treat them as exposed.")
        elif args.action == "repair-marker":
            ws_id = vault.held(workspace)
            if not ws_id:
                raise vault.VaultError("Nothing to repair: the marker is present, or this keychain holds no key for this workspace")
            vault.mark(workspace, ws_id)
            out("The marker is back: every backup of this workspace is encrypted again.")
        elif args.action == "adopt":
            ws_id = workspace_id(workspace)
            vault.adopt(workspace, ws_id, args.archive, _code(read=read))
            out(f"The workspace key is in this keychain ({keystore.store_name()}). Backups are encrypted again.")
    except (vault.VaultError, keystore.KeyStoreError, SigningError, BackupError, ValueError) as exc:
        (out if out is not print else lambda m: print(m, file=sys.stderr))(f"Refused: {exc}. Nothing was changed.")
        return 1
    return 0


def _required(workspace: Path) -> str:
    ws_id = vault.enabled(workspace)
    if not ws_id:
        raise vault.VaultError("Encrypted backups are not set up for this workspace")
    return ws_id


def _report(result: dict, out) -> None:
    out(f"{len(result['rewritten'])} archive(s) re-wrapped.")
    for path, why in result["skipped"]:
        out(f"  skipped {path.name}: {why}")
