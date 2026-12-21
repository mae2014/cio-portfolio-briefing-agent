"""The real OS keychain (SEC-C §9: "real keychain exercised on macOS and Windows CI"). Runs only with
CIO_REAL_KEYCHAIN=1, set by CI on macOS and Windows runners. It writes entries under a random workspace id and deletes
them at the end, success or failure; nothing else in the keychain is read or changed."""

from __future__ import annotations

import os
import secrets

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("CIO_REAL_KEYCHAIN") != "1", reason="real keychain: CI on macOS and Windows only")
pytest.importorskip("cryptography")
pytest.importorskip("keyring")

from cio_agent import backup as bk  # noqa: E402
from cio_agent import keystore, reviewers, vault  # noqa: E402


def test_signing_and_an_encrypted_backup_through_the_real_keychain(tmp_path):
    ws_id = secrets.token_hex(16)
    names = [keystore.signing_name(ws_id, "ci-reviewer"), vault.kek_name(ws_id)]
    try:
        print("Key store:", keystore.store_name())
        public = keystore.create_signing_key(ws_id, "ci-reviewer")
        sign, again = keystore.signer(ws_id, "ci-reviewer")
        assert again == public and reviewers.ed25519_verify(public, sign(b"line"), b"line")
        workspace = tmp_path / "ws"
        workspace.mkdir()
        (workspace / "note.txt").write_text("synthetic\n", encoding="utf-8")
        code, entry = vault.prepare_setup(ws_id)
        vault.commit_setup(workspace, ws_id, entry)
        archive = bk.backup(workspace, tmp_path / "b", encrypt=(ws_id, vault.current_key(ws_id)))
        bk.restore(archive, tmp_path / "back", opener=lambda a, out: vault.open_to(a, out, entry=vault.current_key(ws_id)))
        keystore.delete(vault.kek_name(ws_id))                      # the keychain is lost: the code alone opens it
        bk.restore(archive, tmp_path / "again", opener=lambda a, out: vault.open_to(a, out, code=vault.parse_code(code)))
        assert (tmp_path / "again" / "note.txt").read_text(encoding="utf-8") == "synthetic\n"
    finally:
        for name in names:
            keystore.delete(name)
    assert all(keystore.get(name) is None for name in names)
