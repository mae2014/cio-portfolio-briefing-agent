"""The real OS keychain (SEC-C §9: "real keychain exercised on macOS and Windows CI"). The first test runs only with
CIO_REAL_KEYCHAIN=1, set by CI on macOS and Windows runners; the second only with CIO_EXPECT_NO_KEYCHAIN=1, on Linux CI. It writes entries under a random workspace id and deletes
them at the end, success or failure; nothing else in the keychain is read or changed."""

from __future__ import annotations

import os
import secrets

import pytest

pytest.importorskip("cryptography")
pytest.importorskip("keyring")

from cio_agent import backup as bk  # noqa: E402
from cio_agent import keystore, reviewers, vault  # noqa: E402


@pytest.mark.skipif(os.environ.get("CIO_REAL_KEYCHAIN") != "1", reason="real keychain: CI on macOS and Windows only")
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


@pytest.mark.skipif(os.environ.get("CIO_EXPECT_NO_KEYCHAIN") != "1", reason="CI on Linux without Secret Service only")
def test_without_an_os_keychain_the_real_default_store_is_refused_by_name(tmp_path):
    """The Linux CI runner has no Secret Service: whatever keyring picks there must be refused, and nothing written."""
    with pytest.raises(keystore.KeyStoreError, match="is not accepted") as why:
        keystore.store_name()
    print("Refused:", why.value)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    with pytest.raises(keystore.KeyStoreError):
        vault.commit_setup(workspace, secrets.token_hex(16), vault.prepare_setup(secrets.token_hex(16))[1])
    assert not (workspace / vault.MARKER).exists()
