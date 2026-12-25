"""SEC-C stage 1: encrypted backups (docs/security/SEC-C-ENCRYPTION-ARCHITECTURE.md §9). Temporary folders and an
in-memory keychain only. The live workspace is not encrypted (stage 2 is not authorised)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import shutil
import tracemalloc
from pathlib import Path

import pytest

pytest.importorskip("cryptography")
pytest.importorskip("keyring")

import keychain_helpers  # noqa: E402
from workspace_helpers import files, workspace  # noqa: E402

from cio_agent import backup as bk  # noqa: E402
from cio_agent import encryption, keystore, signing, vault  # noqa: E402
from cio_agent.server import _backup, main  # noqa: E402

memory_keychain = keychain_helpers.memory_keychain
ROOT = Path(__file__).resolve().parents[1]
PINNED = ROOT / "tests" / "fixtures" / "sec-c"
SECRET = b"Awa Ndiaye"                 # a value of the test workspace that must not be readable in an archive


@pytest.fixture()
def office(tmp_path, memory_keychain):
    made = workspace(tmp_path)
    ws = made["ws"]
    ws_id = signing.workspace_id(ws, create=True)
    code, entry = vault.prepare_setup(ws_id)
    vault.commit_setup(ws, ws_id, entry)
    return {**made, "id": ws_id, "code": vault.parse_code(code), "text": code, "keychain": memory_keychain}


def by_key(ws_id):
    return lambda archive, out: vault.open_to(archive, out, entry=vault.current_key(ws_id))


def by_code(code):
    return lambda archive, out: vault.open_to(archive, out, code=code)


def chunked(path: Path) -> tuple[bytes, list[bytes]]:
    """(everything before the first chunk, the chunks with their length bytes)."""
    raw = path.read_bytes()
    with open(path, "rb") as f:
        vault.read_head(f)
        at = f.tell()
    head, rest, parts = raw[:at], raw[at:], []
    while rest:
        n = 4 + int.from_bytes(rest[:4], "big")
        parts.append(rest[:n])
        rest = rest[n:]
    return head, parts


# ---------- the archive ----------

def test_an_encrypted_backup_holds_no_readable_client_value_and_restores_exactly(office, tmp_path):
    archive = _backup(office["ws"], None)
    assert archive.suffix == ".cioenc" and archive.read_bytes().startswith(vault.MAGIC)
    assert SECRET not in archive.read_bytes() and b"decisions.jsonl" not in archive.read_bytes()
    assert oct(archive.stat().st_mode & 0o777) == "0o600" or os.name == "nt"
    bk.restore(archive, tmp_path / "back", opener=by_key(office["id"]))
    assert files(tmp_path / "back") == files(office["ws"])


def test_with_the_code_alone_on_an_empty_keychain(office, tmp_path):
    archive = _backup(office["ws"], None)
    office["keychain"].entries.clear()
    with pytest.raises(bk.BackupError, match="holds no backup key"):
        bk.restore(archive, tmp_path / "x", opener=by_key(office["id"]))
    result = encryption.drill(archive, office["code"])
    assert result["files"] and result["reviews"] == 2
    (tmp_path / "new").mkdir()                       # a new computer: the workspace key goes back into its keychain
    vault.adopt(tmp_path / "new", office["id"], archive, office["code"])
    assert vault.current_key(office["id"])["version"] == 1
    assert vault.enabled(tmp_path / "new") == office["id"]


@pytest.mark.parametrize("damage", ["magic", "header", "keyblock-mac", "wrapped-dek", "chunk", "truncated", "last-removed",
                                    "reordered", "duplicated", "extended", "length"])
def test_any_change_is_refused_and_nothing_is_restored(office, tmp_path, damage):
    (office["ws"] / "large.bin").write_bytes(os.urandom(int(2.5 * vault.CHUNK)))     # three chunks
    archive = _backup(office["ws"], None)
    head, parts = chunked(archive)
    assert len(parts) == 3
    raw = bytearray(archive.read_bytes())
    if damage == "magic":
        raw[0] ^= 1
    elif damage == "header":
        at = raw.index(b'"chunkSize"')
        raw[at + 1] = ord("C")
    elif damage == "keyblock-mac":
        at = raw.index(b'"mac":"') + 7
        raw[at] = ord("0") if raw[at] != ord("0") else ord("1")
    elif damage == "wrapped-dek":
        at = raw.index(b'"wrappedDek":"') + 14
        raw[at] = ord("A") if raw[at] != ord("A") else ord("B")
    elif damage == "chunk":
        raw[len(head) + 100] ^= 1
    elif damage == "truncated":
        raw = raw[:-10]
    elif damage == "last-removed":
        raw = bytearray(head + parts[0] + parts[1])
    elif damage == "reordered":
        raw = bytearray(head + parts[1] + parts[0] + parts[2])
    elif damage == "duplicated":
        raw = bytearray(head + parts[0] + parts[0] + parts[1] + parts[2])
    elif damage == "extended":
        raw += b"\x00\x00\x00\x10" + bytes(16)
    elif damage == "length":
        raw[len(head)] = 0xFF
    archive.write_bytes(bytes(raw))
    with pytest.raises(bk.BackupError, match="cannot be opened" if damage == "magic" else "nothing was restored"):
        bk.restore(archive, tmp_path / "back", opener=by_key(office["id"]))     # no magic: read, and refused, as a ZIP
    assert not (tmp_path / "back").exists() and not list(tmp_path.glob(".cio-decrypt-*"))


def test_a_wrong_code_or_another_workspace_key_is_refused(office, tmp_path):
    archive = _backup(office["ws"], None)
    _, other = vault.new_code()
    with pytest.raises(bk.BackupError, match="recovery code does not open"):
        bk.restore(archive, tmp_path / "a", opener=by_code(other))
    stranger = "f" * 32
    _, entry = vault.prepare_setup(stranger)
    with pytest.raises(bk.BackupError, match="does not open"):
        bk.restore(archive, tmp_path / "b", opener=lambda a, out: vault.open_to(a, out, entry=entry))
    with pytest.raises(bk.BackupError, match="another workspace"):
        bk.restore(archive, tmp_path / "c", opener=lambda a, out: vault.open_to(a, out, entry=entry, workspace_id=stranger))


# ---------- no plaintext fallback ----------

def test_no_plaintext_archive_is_written_when_the_key_is_missing_or_the_store_refused(office, monkeypatch):
    out = office["ws"].parent / "backups"
    office["keychain"].entries.clear()
    with pytest.raises(bk.BackupError, match="No plaintext archive was written"):
        _backup(office["ws"], None)
    assert not out.exists() or not any(out.iterdir())
    import keyring
    monkeypatch.setattr(keyring, "get_keyring", lambda: type("Keyring", (), {"__module__": "keyrings.alt.file"})())
    with pytest.raises(bk.BackupError, match="not accepted"):
        _backup(office["ws"], None)
    assert not out.exists() or not any(out.iterdir())


def test_a_damaged_marker_stops_backups_instead_of_writing_plain_ones(office):
    (office["ws"] / vault.MARKER).write_text("{", encoding="utf-8")
    with pytest.raises(bk.BackupError, match="damaged"):
        _backup(office["ws"], None)


def test_a_plaintext_archive_only_when_asked_by_name_and_it_still_restores(office, tmp_path, capsys):
    plain = _backup(office["ws"], None, plaintext=True)
    assert plain.suffix == ".zip" and "NOT encrypted" in capsys.readouterr().err
    bk.restore(plain, tmp_path / "back")
    assert files(tmp_path / "back") == files(office["ws"])


def test_an_encrypted_archive_without_a_key_is_refused_not_read_as_a_zip(office, tmp_path):
    archive = _backup(office["ws"], None)
    with pytest.raises(bk.BackupError, match="is encrypted"):
        bk.restore(archive, tmp_path / "back")


# ---------- rotation, a new code, adoption ----------

def test_rotation_rewrites_only_key_blocks_and_old_copies_still_open_with_the_code(office, tmp_path):
    archive = _backup(office["ws"], None)
    copy = tmp_path / "elsewhere.cioenc"
    shutil.copy(archive, copy)
    _, before = chunked(archive)
    result = vault.rotate(office["id"], archive.parent, office["code"])
    assert result["version"] == 2 and result["rewritten"] == [archive] and vault.describe(archive)["kekVersion"] == 2
    assert chunked(archive)[1] == before                           # the data is not re-encrypted
    bk.restore(archive, tmp_path / "a", opener=by_key(office["id"]))
    with pytest.raises(bk.BackupError, match="key version 1"):
        bk.restore(copy, tmp_path / "b", opener=by_key(office["id"]))
    bk.restore(copy, tmp_path / "c", opener=by_code(office["code"]))
    assert "previous" not in vault.current_key(office["id"])


def test_rotation_needs_the_right_code(office):
    _backup(office["ws"], None)
    _, wrong = vault.new_code()
    with pytest.raises(vault.VaultError, match="does not open"):
        vault.rotate(office["id"], office["ws"].parent / "backups", wrong)
    assert vault.current_key(office["id"])["version"] == 1


def test_a_new_code_replaces_the_old_one_for_the_archives_it_rewraps(office, tmp_path):
    archive = _backup(office["ws"], None)
    text, entry = vault.prepare_new_code(office["id"])
    vault.commit_new_code(office["id"], archive.parent, entry)
    new = vault.parse_code(text)
    with pytest.raises(bk.BackupError):
        bk.restore(archive, tmp_path / "a", opener=by_code(office["code"]))
    bk.restore(archive, tmp_path / "b", opener=by_code(new))
    vault.check_code(vault.current_key(office["id"]), new, office["id"])
    with pytest.raises(vault.VaultError):
        vault.check_code(vault.current_key(office["id"]), office["code"], office["id"])


def test_setup_stores_nothing_until_the_code_is_typed_back(tmp_path, memory_keychain):
    ws = workspace(tmp_path)["ws"]
    shown: list[str] = []
    assert encryption.main(["--workspace", str(ws), "setup"], ws, read=lambda _: "0000", out=shown.append) == 1
    assert memory_keychain.entries == {} and not (ws / vault.MARKER).exists()
    code = {}

    def read(prompt):
        return code["text"]

    def out(line):
        shown.append(line)
        for word in line.split():
            if word.count("-") == 13:
                code["text"] = word
    assert encryption.main(["--workspace", str(ws), "setup"], ws, read=read, out=out) == 0
    assert vault.enabled(ws) and len(memory_keychain.entries) == 1
    assert code["text"] not in (ws / vault.MARKER).read_text() and code["text"] not in str(memory_keychain.entries)


def test_the_recovery_drill_and_status_from_the_command_line(office, capsys):
    archive = _backup(office["ws"], None)
    assert main(["encryption", "--workspace", str(office["ws"]), "status"]) == 0
    assert f"{archive.name}: encrypted, key version 1" in capsys.readouterr().out
    lines: list[str] = []
    assert encryption.main(["--workspace", str(office["ws"]), "verify-recovery", "--archive", str(archive)], office["ws"],
                           read=lambda _: office["text"], out=lines.append) == 0
    assert "opens with the code alone" in lines[-1] and "2 review(s)" in lines[-1]


def test_restore_with_the_recovery_code_from_the_command_line(office, tmp_path, monkeypatch, capsys):
    archive = _backup(office["ws"], None)
    office["keychain"].entries.clear()
    monkeypatch.setattr("getpass.getpass", lambda _: office["text"].lower())
    assert main(["restore", str(archive), "--workspace", str(tmp_path / "back"), "--recovery-code"]) == 0
    assert files(tmp_path / "back") == files(office["ws"])


# ---------- the recovery code ----------

def test_the_recovery_code_catches_typing_errors_and_forgives_case_and_look_alikes():
    text, raw = vault.new_code()
    assert len(text) == 69 and vault.parse_code(text.lower().replace("-", " ")) == raw
    assert vault.parse_code(text.replace("0", "O").replace("1", "I")) == raw
    groups = text.split("-")
    groups[3] = groups[3][::-1] if groups[3] != groups[3][::-1] else "ZZZZ"
    with pytest.raises(vault.VaultError, match="typing error|56"):
        vault.parse_code("-".join(groups))
    with pytest.raises(vault.VaultError):
        vault.parse_code(text[:-1])


# ---------- memory, format, primitives ----------

def test_memory_stays_constant_whatever_the_archive_size(tmp_path, memory_keychain):
    ws_id = "d" * 32
    _, entry = vault.prepare_setup(ws_id)
    block = os.urandom(64 * 1024)

    class Count(io.RawIOBase):
        n = 0

        def writable(self):
            return True

        def write(self, b):
            self.n += len(b)
            return len(b)

    def peaks(chunks: int) -> tuple[int, int]:
        path = tmp_path / f"{chunks}.cioenc"
        tracemalloc.start()
        with open(path, "wb") as out:
            sink = vault.seal(out, ws_id, entry)
            for _ in range(chunks * vault.CHUNK // len(block)):
                sink.write(block)
            sink.close()
        _, write = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        count = Count()
        vault.open_to(path, count, entry=entry)
        _, read = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert count.n == chunks * vault.CHUNK
        return write, read
    small, large = peaks(4), peaks(32)
    assert all(p < 6 * vault.CHUNK for p in (*small, *large))
    assert abs(large[0] - small[0]) < vault.CHUNK and abs(large[1] - small[1]) < vault.CHUNK      # eight times the size


def test_the_pinned_archive_always_opens(tmp_path):
    code = vault.parse_code((PINNED / "pinned-v2.code.txt").read_text())
    result = bk.restore(PINNED / "pinned-v2.cioenc", tmp_path / "back", opener=by_code(code))
    assert result["files"] == 2
    assert (tmp_path / "back" / "pinned.txt").read_text() == "CIO Control encrypted archive, format v2, pinned on 21 December 2026.\n"
    assert vault.describe(PINNED / "pinned-v2.cioenc")["workspaceId"] == "5ec0c0de" * 4


def test_published_vectors_for_each_primitive():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.primitives.keywrap import aes_key_wrap
    h = bytes.fromhex
    # AES-GCM, McGrew and Viega, "The Galois/Counter Mode of Operation", test case 16 (256-bit key, with AAD)
    key = h("feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308")
    plain = h("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b39")
    sealed = AESGCM(key).encrypt(h("cafebabefacedbaddecaf888"), plain, h("feedfacedeadbeeffeedfacedeadbeefabaddad2"))
    assert sealed.hex() == ("522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662"
                            "76fc6ece0f4e1768cddf8853bb2d551b")
    # AES key wrap, RFC 3394 section 4.6 (256-bit key data with a 256-bit KEK)
    assert aes_key_wrap(h("000102030405060708090A0B0C0D0E0F101112131415161718191A1B1C1D1E1F"),
                        h("00112233445566778899AABBCCDDEEFF000102030405060708090A0B0C0D0E0F")).hex().upper() == \
        "28C9F404C4B810F4CBCCB35CFB87F8263F5786E2D80ED326CBC7F0E71A99F43BFB988B9B7A02DD21"
    # HKDF-SHA256, RFC 5869 test case 1
    okm = HKDF(algorithm=hashes.SHA256(), length=42, salt=h("000102030405060708090a0b0c"), info=h("f0f1f2f3f4f5f6f7f8f9")).derive(b"\x0b" * 22)
    assert okm.hex() == "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"
    # HMAC-SHA256, RFC 4231 test case 1
    assert hmac.new(b"\x0b" * 20, b"Hi There", hashlib.sha256).hexdigest() == \
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"


def test_stage_two_is_not_active_the_live_workspace_stays_as_it_is(office):
    before = files(office["ws"])
    _backup(office["ws"], None)
    assert files(office["ws"]) == before and SECRET in b"".join(before.values())


def test_a_new_code_also_replaces_the_workspace_key_so_an_exposed_code_opens_nothing_newer(office, tmp_path):
    """Independent review F-02: new-code used to re-wrap the same workspace key. The exposed code and any older copy then
    gave that key, which opened every archive written afterwards. The key is now replaced with the code."""
    from cryptography.hazmat.primitives.keywrap import aes_key_unwrap
    first = _backup(office["ws"], None)
    stolen = tmp_path / "old-copy.cioenc"
    stolen.write_bytes(first.read_bytes())
    before = vault.current_key(office["id"])
    text, entry = vault.prepare_new_code(office["id"])
    assert vault.current_key(office["id"]) == before                   # nothing stored before the code is confirmed
    vault.commit_new_code(office["id"], first.parent, entry)
    after = vault.current_key(office["id"])
    assert after["version"] == before["version"] + 1 and after["kek"] != before["kek"] and "previous" not in after
    later = tmp_path / "later"
    later.mkdir()
    newer = _backup(office["ws"], later)
    with open(stolen, "rb") as s:
        _, _, _, block = vault.read_head(s)
    old_kek = aes_key_unwrap(vault.recovery_key(office["code"], office["id"]), base64.b64decode(block["wrappedKek"]))
    with pytest.raises(vault.VaultError):
        vault.open_to(newer, io.BytesIO(), entry={"version": before["version"], "kek": keystore.b64(old_kek),
                                                  "recovery": after["recovery"]})
    for n, archive in enumerate((first, newer)):                       # the new code opens both
        bk.restore(archive, tmp_path / f"by-code-{n}", opener=by_code(vault.parse_code(text)))
    bk.restore(stolen, tmp_path / "old-copy", opener=by_code(office["code"]))   # copies elsewhere: the old code, as listed


def test_an_interrupted_new_code_leaves_every_archive_openable(office, tmp_path, monkeypatch):
    archive = _backup(office["ws"], None)
    text, entry = vault.prepare_new_code(office["id"])
    real = vault._rewrite
    monkeypatch.setattr(vault, "_rewrite", lambda *a, **k: (_ for _ in ()).throw(OSError("disk removed")))
    with pytest.raises(OSError):
        vault.commit_new_code(office["id"], archive.parent, entry)
    held = vault.current_key(office["id"])
    assert held["previous"]["version"] == held["version"] - 1           # both keys kept until every archive is re-wrapped
    bk.restore(archive, tmp_path / "a", opener=by_key(office["id"]))
    bk.restore(archive, tmp_path / "b", opener=by_code(office["code"]))
    with pytest.raises(vault.VaultError, match="interrupted"):
        vault.prepare_new_code(office["id"])                            # no third key on top of an unfinished change
    monkeypatch.setattr(vault, "_rewrite", real)
    assert vault.finish(office["id"], archive.parent)["rewritten"] == [archive]
    assert not vault.interrupted(office["id"])
    bk.restore(archive, tmp_path / "c", opener=by_key(office["id"]))
    bk.restore(archive, tmp_path / "d", opener=by_code(vault.parse_code(text)))


# ---------- F-06 (independent review): no silent plaintext backup ----------

def test_restoring_an_archive_older_than_encryption_keeps_backups_encrypted(tmp_path, memory_keychain, capsys):
    """Attack C2: a plaintext archive from before encryption is restored over the workspace. The marker is carried
    over, so the next backup is still encrypted."""
    made = workspace(tmp_path)
    ws = made["ws"]
    signing.workspace_id(ws, create=True)
    old = _backup(ws, tmp_path / "before")
    ws_id = signing.workspace_id(ws)
    code, entry = vault.prepare_setup(ws_id)
    vault.commit_setup(ws, ws_id, entry)
    result = bk.restore(old, ws, force=True)
    assert vault.MARKER in result["securityKept"] and (ws / vault.MARKER).exists()
    assert _backup(ws, tmp_path / "after").suffix == ".cioenc"


def test_deleting_the_marker_stops_backups_and_repair_marker_brings_it_back(office, capsys):
    """Attack C3: the marker is deleted while the key is in the keychain. No plaintext archive is written."""
    (office["ws"] / vault.MARKER).unlink()
    with pytest.raises(bk.BackupError, match="marker encryption.json is missing"):
        _backup(office["ws"], None)
    assert not list((office["ws"].parent / "backups").glob("*.zip")) if (office["ws"].parent / "backups").exists() else True
    shown: list[str] = []
    assert encryption.main(["--workspace", str(office["ws"]), "repair-marker"], office["ws"], out=shown.append) == 0
    assert vault.enabled(office["ws"]) == office["id"] and _backup(office["ws"], None).suffix == ".cioenc"
    assert encryption.main(["--workspace", str(office["ws"]), "repair-marker"], office["ws"], out=shown.append) == 1


def test_every_plaintext_archive_says_so(tmp_path, capsys):
    made = workspace(tmp_path)
    assert _backup(made["ws"], None).suffix == ".zip"
    assert "NOT encrypted" in capsys.readouterr().err


def test_a_restore_never_rolls_back_the_reviewer_register(office, tmp_path):
    """An archive whose register is an earlier state keeps this workspace's newer register (no revocation is undone);
    an archive whose register is not an earlier state of it is refused."""
    ws = office["ws"]
    (ws / "reviewers.jsonl").write_bytes(b'{"seq":1}\n{"seq":2}\n')     # raw bytes: only the prefix rule is tested here
    restored = tmp_path / "restored"
    for name in ("reviewers.jsonl", "workspace.json"):
        restored.mkdir(exist_ok=True)
        (restored / name).write_bytes((ws / name).read_bytes())
    (restored / "reviewers.jsonl").write_bytes(b'{"seq":1}\n')
    assert bk._carry_security_state(ws, restored) == [vault.MARKER, "reviewers.jsonl"]
    assert (restored / "reviewers.jsonl").read_bytes() == (ws / "reviewers.jsonl").read_bytes()
    (restored / "reviewers.jsonl").write_bytes(b'{"seq":9}\n')
    with pytest.raises(bk.BackupError, match="not an earlier state"):
        bk._carry_security_state(ws, restored)


def test_an_archive_of_another_workspace_carries_nothing(office, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "workspace.json").write_text('{"format": "cio-control-workspace", "workspaceId": "' + "f" * 32 + '"}', encoding="utf-8")
    assert bk._carry_security_state(office["ws"], other) == [] and not (other / vault.MARKER).exists()
