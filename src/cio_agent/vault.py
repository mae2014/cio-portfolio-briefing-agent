"""Encrypted backup archives: SEC-C stage 1 (docs/security/SEC-C-ENCRYPTION-ARCHITECTURE.md). Opt-in, per workspace.

Only new archives are encrypted. The live workspace is not (stage 2 is not authorised: full-disk encryption remains its
control), existing plaintext archives are never rewritten or deleted, and they still restore.

Keys, all 256 bits, all from the ``cryptography`` library (no home-made primitive):

- a data key (DEK) per archive: AES-256-GCM, chunk by chunk;
- the workspace key (KEK), kept in the OS keychain (cio_agent.keystore): it wraps each data key (AES key wrap, RFC 3394);
- the recovery key (RK), derived with HKDF-SHA256 from a 256-bit recovery code shown once and kept by the institution,
  never stored: it wraps the KEK. The keychain keeps that wrapped KEK, not the code.

Archive format v2::

    "CIOENC2\\n" · header length (4 bytes) · header · key block length · key block · chunk · chunk · ... · final chunk

- The header (JSON: format, algorithm, workspace, archive id, chunk size, nonce prefix) is the associated data of every
  chunk: changing it makes every chunk fail.
- The key block (JSON: archive id, KEK version, wrapped DEK, wrapped KEK) is authenticated by an HMAC-SHA256 under a key
  derived from the DEK, over the header's digest too. Rotation rewrites this block only.
- A chunk is 4 length bytes and the AES-GCM output of at most 1 MiB. Its nonce is the prefix, its counter and a flag
  for the last chunk (the STREAM construction): truncation, reordering, duplication and extension are detected. A chunk
  is used only after its tag verifies, so memory stays constant whatever the archive's size.

Lose the keychain: restore with the code. Lose the code: issue a new one from the keychain. Lose both: the encrypted
archives cannot be read by anyone, Systelia included.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import io
import json
import os
import re
import secrets
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from . import keystore, safeio

MAGIC = b"CIOENC2\n"
FORMAT = "cio-control-backup-encrypted"
FORMAT_VERSION = 2
ALGORITHM = "AES-256-GCM-STREAM"
CHUNK = 1 << 20
TAG = 16
MAX_BLOCK = 4096
MAX_CHUNKS = 1 << 32
SUFFIX = ".cioenc"
MARKER = "encryption.json"
_HEX32 = re.compile(r"[0-9a-f]{32}\Z")
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"          # Crockford base 32: no I, L, O or U
_LABEL_RK = b"cio-control/recovery/v2"
_LABEL_MAC = b"cio-control/keyblock/v2"


class VaultError(RuntimeError):
    """The archive cannot be written or opened. Nothing usable was produced."""


def _crypto():
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
        from cryptography.hazmat.primitives.keywrap import InvalidUnwrap, aes_key_unwrap, aes_key_wrap
    except ImportError as exc:
        raise VaultError("Encrypted backups need the [secure] extra: pip install 'cio-portfolio-briefing-agent[secure]'") from exc
    return AESGCM, InvalidTag, HKDF, hashes, aes_key_wrap, aes_key_unwrap, InvalidUnwrap


def _canonical(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def _hkdf(material: bytes, info: bytes, salt: bytes | None = None) -> bytes:
    _, _, HKDF, hashes, *_ = _crypto()
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=info).derive(material)


# ---------- the recovery code ----------

def _encode(raw: bytes) -> str:
    number, bits = int.from_bytes(raw, "big"), len(raw) * 8
    text = "".join(_ALPHABET[(number >> (bits - 5 * (i + 1))) & 31] for i in range(bits // 5))
    return "-".join(text[i:i + 4] for i in range(0, len(text), 4))


def new_code() -> tuple[str, bytes]:
    """(the code as shown, its 32 random bytes). 56 characters: 256 random bits and a 24-bit check against typing errors."""
    raw = secrets.token_bytes(32)
    return _encode(raw + hashlib.sha256(raw).digest()[:3]), raw


def parse_code(text: str) -> bytes:
    """The 32 bytes of a code as typed: case, spaces and hyphens do not matter; O is read 0, I and L are read 1."""
    clean = re.sub(r"[\s-]", "", text.upper()).translate(str.maketrans("OIL", "011"))
    if len(clean) != 56 or any(c not in _ALPHABET for c in clean):
        raise VaultError("A recovery code has 56 letters and digits")
    number = 0
    for c in clean:
        number = number * 32 + _ALPHABET.index(c)
    raw = number.to_bytes(35, "big")
    if hashlib.sha256(raw[:32]).digest()[:3] != raw[32:]:
        raise VaultError("This recovery code has a typing error")
    return raw[:32]


def recovery_key(code: bytes, workspace_id: str) -> bytes:
    """HKDF, not a slow hash: the code is 256 random bits, not a chosen passphrase (correction 3 of the architecture)."""
    return _hkdf(code, _LABEL_RK, bytes.fromhex(workspace_id))


# ---------- the workspace key, in the keychain ----------

def kek_name(workspace_id: str) -> str:
    return f"kek:{workspace_id}"


def prepare_setup(workspace_id: str) -> tuple[str, dict]:
    """A new workspace key and recovery code. Nothing is stored: the code is shown and confirmed first, then commit_setup."""
    _check_id(workspace_id)
    _, _, _, _, wrap, *_ = _crypto()
    code, raw = new_code()
    kek = secrets.token_bytes(32)
    return code, {"version": 1, "kek": keystore.b64(kek), "recovery": keystore.b64(wrap(recovery_key(raw, workspace_id), kek))}


def commit_setup(workspace: Path, workspace_id: str, entry: dict, now: datetime | None = None) -> None:
    """Store the key in the keychain (refused if one exists), then mark the workspace: its backups are encrypted."""
    keystore.put(kek_name(workspace_id), entry)
    mark(workspace, workspace_id, now)


def mark(workspace: Path, workspace_id: str, now: datetime | None = None) -> None:
    """Write the marker: this workspace's backups are encrypted."""
    _check_id(workspace_id)
    marker = {"format": "cio-control-encryption", "workspaceId": workspace_id, "stage": 1,
              "since": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")}
    safeio.write_private(Path(workspace) / MARKER, json.dumps(marker, indent=2, sort_keys=True) + "\n")


def held(workspace: Path) -> str | None:
    """F-06: the workspace id when the marker is missing but this keychain holds the workspace's key, so its backups
    were encrypted: a missing marker must then stop backups, never turn them plain. None otherwise, and when no
    keychain can be read here (nothing can be told: the marker alone decides)."""
    if (Path(workspace) / MARKER).exists():
        return None
    try:
        workspace_id = json.loads(safeio.read_text(Path(workspace) / "workspace.json"))["workspaceId"]
        _check_id(workspace_id)
    except (OSError, ValueError, KeyError, TypeError, VaultError):
        return None
    try:
        return workspace_id if keystore.get(kek_name(workspace_id)) is not None else None
    except keystore.KeyStoreError:
        return None


def enabled(workspace: Path) -> str | None:
    """The workspace id when this workspace's backups must be encrypted, else None. A damaged marker is an error: it is
    never read as "not enabled", which would write a plaintext archive."""
    path = Path(workspace) / MARKER
    if not path.exists():
        return None
    try:
        marker = json.loads(safeio.read_text(path))
        workspace_id = marker["workspaceId"]
        _check_id(workspace_id)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise VaultError(f"{MARKER} is damaged: no backup is written until it is repaired") from exc
    return workspace_id


def _check_id(workspace_id: object) -> None:
    if not isinstance(workspace_id, str) or not _HEX32.match(workspace_id):
        raise VaultError("Not a workspace id")


def current_key(workspace_id: str) -> dict:
    entry = keystore.get(kek_name(workspace_id))
    if entry is None:
        raise VaultError("This account's keychain holds no backup key for this workspace. Nothing is written in plain "
                         "text instead: restore with the recovery code, or set encryption up again")
    keystore.key_bytes(entry, "kek")
    keystore.key_bytes(entry, "recovery", 40)
    return entry


def _keks(entry: dict) -> dict[int, bytes]:
    found = {entry["version"]: keystore.key_bytes(entry, "kek")}
    if isinstance(entry.get("previous"), dict):                 # during a rotation only
        found[entry["previous"]["version"]] = keystore.key_bytes(entry["previous"], "kek")
    return found


def check_code(entry: dict, code: bytes, workspace_id: str) -> None:
    """VaultError unless ``code`` opens the workspace key in the keychain. Reads only."""
    *_, unwrap, InvalidUnwrap = _crypto()
    try:
        kek = unwrap(recovery_key(code, workspace_id), keystore.key_bytes(entry, "recovery", 40))
    except InvalidUnwrap as exc:
        raise VaultError("This recovery code does not open this workspace's key") from exc
    if not hmac.compare_digest(kek, keystore.key_bytes(entry, "kek")):
        raise VaultError("This recovery code does not open this workspace's key")


# ---------- writing ----------

def _nonce(prefix: bytes, counter: int, last: bool) -> bytes:
    if counter >= MAX_CHUNKS:
        raise VaultError("The archive is too large")
    return prefix + counter.to_bytes(4, "big") + (b"\x01" if last else b"\x00")


def _mac(dek: bytes, prefix_bytes: bytes, block: dict) -> str:
    return hmac.new(_hkdf(dek, _LABEL_MAC), hashlib.sha256(prefix_bytes).digest() + _canonical(block), "sha256").hexdigest()


def _block(prefix_bytes: bytes, archive_id: str, dek: bytes, kek: bytes, version: int, recovery: str) -> bytes:
    _, _, _, _, wrap, *_ = _crypto()
    block = {"archiveId": archive_id, "kekVersion": version, "wrappedDek": keystore.b64(wrap(kek, dek)), "wrappedKek": recovery}
    return _canonical({**block, "mac": _mac(dek, prefix_bytes, block)})


class _Sealer(io.RawIOBase):
    """A write-only stream that encrypts what it receives, one chunk at a time. Close it to write the final chunk."""

    def __init__(self, out: BinaryIO, aead, prefix: bytes, aad: bytes) -> None:
        super().__init__()
        self.out, self.aead, self.prefix, self.aad = out, aead, prefix, aad
        self.buffer, self.counter = bytearray(), 0

    def writable(self) -> bool:
        return True

    def write(self, data) -> int:
        if self.closed:
            raise ValueError("write to a closed archive")
        self.buffer += data
        while len(self.buffer) > CHUNK:                # the last chunk is held back: only close() knows it is the last
            self._emit(bytes(self.buffer[:CHUNK]), last=False)
            del self.buffer[:CHUNK]
        return len(data)

    def _emit(self, plain: bytes, last: bool) -> None:
        sealed = self.aead.encrypt(_nonce(self.prefix, self.counter, last), plain, self.aad)
        self.out.write(len(sealed).to_bytes(4, "big") + sealed)
        self.counter += 1

    def close(self) -> None:
        if not self.closed:
            self._emit(bytes(self.buffer), last=True)
            self.buffer = bytearray()
        super().close()


def seal(out: BinaryIO, workspace_id: str, entry: dict) -> _Sealer:
    """Write the header and key block of a new archive to ``out``; return the stream that takes its content."""
    AESGCM, *_ = _crypto()
    _check_id(workspace_id)
    dek, prefix, archive_id = secrets.token_bytes(32), secrets.token_bytes(7), secrets.token_hex(16)
    header = _canonical({"format": FORMAT, "formatVersion": FORMAT_VERSION, "algorithm": ALGORITHM, "workspaceId": workspace_id,
                         "archiveId": archive_id, "chunkSize": CHUNK, "noncePrefix": prefix.hex()})
    aad = MAGIC + len(header).to_bytes(4, "big") + header
    block = _block(aad, archive_id, dek, keystore.key_bytes(entry, "kek"), entry["version"], entry["recovery"])
    out.write(aad + len(block).to_bytes(4, "big") + block)
    return _Sealer(out, AESGCM(dek), prefix, aad)


# ---------- reading ----------

def _read(stream: BinaryIO, size: int, what: str) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise VaultError(f"The archive is truncated ({what})")
    return data


def _json_part(stream: BinaryIO, what: str) -> tuple[bytes, dict]:
    size = int.from_bytes(_read(stream, 4, what), "big")
    if not 2 <= size <= MAX_BLOCK:
        raise VaultError(f"The archive's {what} is not valid")
    raw = _read(stream, size, what)
    try:
        value = json.loads(raw)
    except ValueError as exc:
        raise VaultError(f"The archive's {what} is not valid") from exc
    if not isinstance(value, dict) or _canonical(value) != raw:
        raise VaultError(f"The archive's {what} is not valid")
    return raw, value


def is_encrypted(path: Path) -> bool:
    with open(path, "rb") as f:
        return f.read(len(MAGIC)) == MAGIC


def read_head(stream: BinaryIO) -> tuple[bytes, dict, bytes, dict]:
    """(associated data, header, key block bytes, key block) of an archive, its stream left at the first chunk."""
    if stream.read(len(MAGIC)) != MAGIC:
        raise VaultError("This is not an encrypted CIO Control archive")
    raw, header = _json_part(stream, "header")
    if (set(header) != {"format", "formatVersion", "algorithm", "workspaceId", "archiveId", "chunkSize", "noncePrefix"}
            or header["format"] != FORMAT or header["formatVersion"] != FORMAT_VERSION or header["algorithm"] != ALGORITHM
            or header["chunkSize"] != CHUNK or not isinstance(header["noncePrefix"], str)
            or not re.fullmatch(r"[0-9a-f]{14}", header["noncePrefix"])
            or not isinstance(header["archiveId"], str) or not _HEX32.match(header["archiveId"])):
        raise VaultError("This archive's format is not supported")
    _check_id(header["workspaceId"])
    block_raw, block = _json_part(stream, "key block")
    if (set(block) != {"archiveId", "kekVersion", "wrappedDek", "wrappedKek", "mac"} or block["archiveId"] != header["archiveId"]
            or type(block["kekVersion"]) is not int or block["kekVersion"] < 1):
        raise VaultError("The archive's key block is not valid")
    return MAGIC + len(raw).to_bytes(4, "big") + raw, header, block_raw, block


def _b64(value: object, size: int) -> bytes:
    try:
        raw = base64.b64decode(value, validate=True) if isinstance(value, str) else b""
    except (binascii.Error, ValueError):
        raw = b""
    if len(raw) != size:
        raise VaultError("The archive's key block is not valid")
    return raw


def _dek(aad: bytes, header: dict, block: dict, entry: dict | None, code: bytes | None) -> bytes:
    """The archive's data key, through the keychain or the recovery code; its key block authenticated."""
    *_, unwrap, InvalidUnwrap = _crypto()
    try:
        if code is not None:
            kek = unwrap(recovery_key(code, header["workspaceId"]), _b64(block["wrappedKek"], 40))
        else:
            keks = _keks(entry or {})
            if block["kekVersion"] not in keks:
                raise VaultError(f"This archive was written with key version {block['kekVersion']}; this keychain holds "
                                 f"version {entry['version']}: open it with the recovery code")
            kek = keks[block["kekVersion"]]
        dek = unwrap(kek, _b64(block["wrappedDek"], 40))
    except InvalidUnwrap as exc:
        raise VaultError("The " + ("recovery code" if code is not None else "key in this keychain")
                         + " does not open this archive") from exc
    if not hmac.compare_digest(_mac(dek, aad, {k: v for k, v in block.items() if k != "mac"}), str(block["mac"])):
        raise VaultError("The archive's key block was altered")
    return dek


def chunks(stream: BinaryIO, aead, prefix: bytes, aad: bytes) -> Iterator[bytes]:
    """The verified plaintext, chunk by chunk. Any change, removal, reordering or addition raises VaultError."""
    _, InvalidTag, *_ = _crypto()
    counter = 0
    while True:
        head = stream.read(4)
        if len(head) < 4:
            raise VaultError("The archive is truncated: its last part is missing")
        size = int.from_bytes(head, "big")
        if not TAG <= size <= CHUNK + TAG:
            raise VaultError("The archive was altered")
        sealed = _read(stream, size, "content")
        for last in (False, True):
            try:
                plain = aead.decrypt(_nonce(prefix, counter, last), sealed, aad)
                break
            except InvalidTag:
                continue
        else:
            raise VaultError("The archive was altered, or this key does not open it")
        if not last and len(plain) != CHUNK:
            raise VaultError("The archive was altered")
        yield plain
        counter += 1
        if last:
            if stream.read(1):
                raise VaultError("The archive was extended after its last part")
            return


def open_to(archive: Path, dest: BinaryIO, *, entry: dict | None = None, code: bytes | None = None,
            workspace_id: str | None = None) -> dict:
    """Decrypt ``archive`` into ``dest``; return its header. On VaultError, ``dest`` holds a partial result and must
    be discarded (callers use a private temporary file)."""
    AESGCM, *_ = _crypto()
    if (entry is None) == (code is None):
        raise ValueError("Open with the keychain entry or the recovery code")
    with open(archive, "rb") as stream:
        aad, header, _, block = read_head(stream)
        if workspace_id is not None and header["workspaceId"] != workspace_id:
            raise VaultError("This archive belongs to another workspace")
        aead = AESGCM(_dek(aad, header, block, entry, code))
        for plain in chunks(stream, aead, bytes.fromhex(header["noncePrefix"]), aad):
            dest.write(plain)
    return header


# ---------- rotation and a new recovery code: only the key block of each archive changes ----------

def _rewrite(path: Path, block: bytes) -> None:
    """Replace the key block of one archive file. The header and chunks are copied unchanged; atomic replacement."""
    partial = path.with_name(path.name + ".partial")
    try:
        with open(path, "rb") as src:
            aad, _, _, _ = read_head(src)
            with safeio.open_private_new(partial) as out:
                out.write(aad + len(block).to_bytes(4, "big") + block)
                while data := src.read(CHUNK):
                    out.write(data)
                out.flush()
                safeio.sync_fd(out.fileno())
        os.replace(partial, path)      # after closing the original: Windows refuses to replace a file that is open
        safeio.fsync_dir(path.parent)
    finally:
        partial.unlink(missing_ok=True)


def archives(folder: Path) -> list[Path]:
    return sorted(p for p in Path(folder).glob(f"*{SUFFIX}") if p.is_file() and not p.is_symlink()) if Path(folder).is_dir() else []


def _rewrap_all(folder: Path, workspace_id: str, entry: dict, open_with, kek: bytes, version: int) -> dict:
    """Re-wrap the data key of every archive of this workspace in ``folder`` under ``kek`` and ``entry['recovery']``."""
    done, skipped = [], []
    for path in archives(folder):
        try:
            with open(path, "rb") as stream:
                aad, header, _, block = read_head(stream)
            if header["workspaceId"] != workspace_id:
                skipped.append((path, "another workspace"))
                continue
            dek = open_with(aad, header, block)
            _rewrite(path, _block(aad, header["archiveId"], dek, kek, version, entry["recovery"]))
            done.append(path)
        except VaultError as exc:
            skipped.append((path, str(exc)))
    return {"rewritten": done, "skipped": skipped}


def rotate(workspace_id: str, folder: Path, code: bytes) -> dict:
    """A new workspace key. Every archive of this workspace in ``folder`` gets a new key block; its data is not
    re-encrypted. Copies made earlier elsewhere still open with the old key and with the recovery code (which is
    unchanged). The recovery code is required, so that rotation never needs the code to be stored."""
    _, _, _, _, wrap, *_ = _crypto()
    entry = current_key(workspace_id)
    check_code(entry, code, workspace_id)
    rk, old = recovery_key(code, workspace_id), keystore.key_bytes(entry, "kek")
    kek, version = secrets.token_bytes(32), entry["version"] + 1
    pending = {"version": version, "kek": keystore.b64(kek), "recovery": keystore.b64(wrap(rk, kek)),
               "previous": {"version": entry["version"], "kek": keystore.b64(old)}}
    keystore.put(kek_name(workspace_id), pending, replace=True)       # an interruption leaves both keys usable
    result = _rewrap_all(folder, workspace_id, pending, lambda aad, header, block: _dek(aad, header, block, None, code), kek, version)
    keystore.put(kek_name(workspace_id), {k: v for k, v in pending.items() if k != "previous"}, replace=True)
    return {**result, "version": version}


def prepare_new_code(workspace_id: str) -> tuple[str, dict]:
    """A new recovery code **and a new workspace key** (the old code is lost or exposed). Re-wrapping the same key would
    not help: the exposed code and any older archive give that key, which would open every later archive (independent
    review F-02). Nothing is stored yet: the code is shown and typed back first, then commit_new_code."""
    _, _, _, _, wrap, *_ = _crypto()
    entry = current_key(workspace_id)
    if isinstance(entry.get("previous"), dict):
        raise VaultError("A change of key was interrupted: finish it first (cio-control encryption new-code does)")
    code, raw = new_code()
    kek = secrets.token_bytes(32)
    return code, {"version": entry["version"] + 1, "kek": keystore.b64(kek),
                  "recovery": keystore.b64(wrap(recovery_key(raw, workspace_id), kek)),
                  "previous": {"version": entry["version"], "kek": entry["kek"]}}


def commit_new_code(workspace_id: str, folder: Path, entry: dict) -> dict:
    """Store the new key with the previous one, re-wrap every archive of the previous key version in ``folder`` under
    the new key and code, then forget the previous key. An interruption leaves both keys usable. Archives of older key
    versions, and copies elsewhere, still need the old code: they are listed. Data is never re-encrypted."""
    if not isinstance(entry.get("previous"), dict) or entry["version"] != entry["previous"]["version"] + 1:
        raise VaultError("Not a prepared new code")
    held = current_key(workspace_id)
    if held["version"] != entry["previous"]["version"] or held["kek"] != entry["previous"]["kek"]:
        raise VaultError("The workspace key changed since this code was prepared: prepare a new code again")
    keystore.put(kek_name(workspace_id), entry, replace=True)
    result = _rewrap_all(folder, workspace_id, entry, lambda aad, header, block: _dek(aad, header, block, entry, None),
                         keystore.key_bytes(entry, "kek"), entry["version"])
    keystore.put(kek_name(workspace_id), {k: v for k, v in entry.items() if k != "previous"}, replace=True)
    return {**result, "version": entry["version"]}


def interrupted(workspace_id: str) -> bool:
    """True while the keychain still holds the previous key of an interrupted rotation or new code."""
    return isinstance(current_key(workspace_id).get("previous"), dict)


def finish(workspace_id: str, folder: Path) -> dict:
    """Finish an interrupted rotation or new code: re-wrap what is left in ``folder``, then forget the previous key."""
    entry = current_key(workspace_id)
    if not isinstance(entry.get("previous"), dict):
        return {"rewritten": [], "skipped": [], "version": entry["version"]}
    result = _rewrap_all(folder, workspace_id, entry, lambda aad, header, block: _dek(aad, header, block, entry, None),
                         keystore.key_bytes(entry, "kek"), entry["version"])
    keystore.put(kek_name(workspace_id), {k: v for k, v in entry.items() if k != "previous"}, replace=True)
    return {**result, "version": entry["version"]}


def adopt(workspace: Path, workspace_id: str, archive: Path, code: bytes) -> dict:
    """On a new computer: the workspace key, recovered from an archive with the code, goes into this keychain (refused
    if it already holds one). The archive's data is checked to open before anything is stored."""
    *_, unwrap, InvalidUnwrap = _crypto()
    with open(archive, "rb") as stream:
        aad, header, _, block = read_head(stream)
        if header["workspaceId"] != workspace_id:
            raise VaultError("This archive belongs to another workspace")
        _dek(aad, header, block, None, code)                 # the code opens it and its key block is authentic
    try:
        kek = unwrap(recovery_key(code, workspace_id), _b64(block["wrappedKek"], 40))
    except InvalidUnwrap as exc:
        raise VaultError("The recovery code does not open this archive") from exc
    entry = {"version": block["kekVersion"], "kek": keystore.b64(kek), "recovery": block["wrappedKek"]}
    if enabled(workspace):
        keystore.put(kek_name(workspace_id), entry)
    else:
        commit_setup(workspace, workspace_id, entry)
    return entry


def describe(path: Path) -> dict:
    """What can be read of an archive without a key: format, workspace, archive id, key version, size."""
    with open(path, "rb") as stream:
        if stream.read(len(MAGIC)) != MAGIC:
            return {"path": path, "encrypted": False, "size": path.stat().st_size}
        stream.seek(0)
        _, header, _, block = read_head(stream)
    return {"path": path, "encrypted": True, "workspaceId": header["workspaceId"], "archiveId": header["archiveId"],
            "kekVersion": block["kekVersion"], "size": path.stat().st_size}
