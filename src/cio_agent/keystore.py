"""Keys kept in the operating system's keychain (SEC-B2 signing keys, SEC-C backup keys). Fail closed.

Only three stores are accepted, by name: macOS Keychain, Windows Credential Manager and an unlocked Secret Service
(GNOME Keyring, KWallet through its Secret Service interface). Every other ``keyring`` backend is refused, by name: the
file and plaintext stores of ``keyrings.alt``, the null and fail backends, or anything unknown. When ``keyring`` chains
several stores, only the first store of the chain is used, and only if it is one of the three (``_first_of_chain``).
A store is accepted by class identity, not by name: its class must be the very class that ``keyring`` defines under
that name (``_genuine``), so a class that only declares an accepted module and name is refused (F-09). Whatever the
environment or a keyring configuration file selects, nothing but these three classes is ever used.
There is no fallback: if no accepted store is available, signing and encrypted backups cannot be used, and nothing is
written in plain text instead.

The secrets are 32 random bytes, kept as base64 text under the service ``cio-control``. A program running as the user
can read them (LIM-01): the keychain protects them from other accounts, from copies of the disk and from backups.
"""

from __future__ import annotations

import base64
import binascii
import importlib
import json
import re

SERVICE = "cio-control"
ACCEPTED = frozenset({
    ("keyring.backends.macOS", "Keyring"),
    ("keyring.backends.Windows", "WinVaultKeyring"),
    ("keyring.backends.SecretService", "Keyring"),
})
_NAME = re.compile(r"(sign|kek|state):[0-9a-f]{32}(:[a-z0-9][a-z0-9-]{1,39})?\Z")


class KeyStoreError(RuntimeError):
    """No accepted keychain, or the keychain refused the operation. Nothing was written."""


def _backend():
    try:
        import keyring
        from keyring.errors import KeyringError  # noqa: F401  (part of the dependency check)
    except ImportError as exc:
        raise KeyStoreError("Signing and encrypted backups need the [secure] extra: pip install 'cio-portfolio-briefing-agent[secure]'") from exc
    backend = keyring.get_keyring()
    backend = _first_of_chain(backend)
    found = (type(backend).__module__, type(backend).__name__)
    if found not in ACCEPTED:
        raise KeyStoreError(f"The key store {found[0]}.{found[1]} is not accepted: keys are kept only in the macOS Keychain, "
                            "Windows Credential Manager or an unlocked Secret Service. Nothing was written.")
    if not _genuine(backend):
        raise KeyStoreError(f"The key store {found[0]}.{found[1]} is not accepted: its class only carries that name, it is not "
                            "the keychain keyring defines under it. Nothing was written.")
    return backend


def _genuine(backend) -> bool:
    """The backend's class is the class its module really defines under its name (identity, not name)."""
    try:
        real = getattr(importlib.import_module(type(backend).__module__), type(backend).__name__)
    except (ImportError, AttributeError):
        return False
    return type(backend) is real


def _first_of_chain(backend):
    """When several stores are available, ``keyring`` picks its chain, which writes to the first store that accepts and
    reads from every store in turn (macOS CI runners do this). The chain itself is never used: only its first store,
    by priority, and only if that store is accepted. The other stores are never read or written, so a value planted in
    a weaker store is never returned. A chain led by a store that is not accepted is refused under that store's name."""
    from keyring.backends.chainer import ChainerBackend
    if isinstance(backend, ChainerBackend):
        chained = list(backend.backends)
        if chained:
            return chained[0]
    return backend


def store_name() -> str:
    """The accepted store in use, for messages; KeyStoreError when there is none."""
    backend = _backend()
    return f"{type(backend).__module__}.{type(backend).__name__}"


def _checked(name: str) -> str:
    if not _NAME.match(name):
        raise ValueError("Unknown key name")
    return name


def get(name: str) -> dict | None:
    """The entry ``name`` (a JSON object), or None when there is none."""
    from keyring.errors import KeyringError
    try:
        text = _backend().get_password(SERVICE, _checked(name))
    except KeyringError as exc:
        raise KeyStoreError(f"The keychain refused to read a key: {type(exc).__name__}") from exc
    if text is None:
        return None
    try:
        entry = json.loads(text)
    except ValueError as exc:
        raise KeyStoreError(f"The keychain entry {name} is not readable") from exc
    if not isinstance(entry, dict):
        raise KeyStoreError(f"The keychain entry {name} is not readable")
    return entry


def put(name: str, entry: dict, *, replace: bool = False) -> None:
    """Write the entry, then read it back. An existing entry is never replaced unless ``replace``."""
    from keyring.errors import KeyringError
    backend = _backend()
    if not replace and get(name) is not None:
        raise KeyStoreError(f"The keychain already holds {name}; it is never overwritten")
    text = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    try:
        backend.set_password(SERVICE, _checked(name), text)
    except KeyringError as exc:
        raise KeyStoreError(f"The keychain refused to store a key: {type(exc).__name__}") from exc
    if get(name) != json.loads(text):
        raise KeyStoreError(f"The keychain did not keep {name}")


def delete(name: str) -> None:
    from keyring.errors import KeyringError, PasswordDeleteError
    try:
        _backend().delete_password(SERVICE, _checked(name))
    except PasswordDeleteError:
        return
    except KeyringError as exc:
        raise KeyStoreError(f"The keychain refused to delete a key: {type(exc).__name__}") from exc


def key_bytes(entry: dict, field: str = "key", size: int = 32) -> bytes:
    """A key of ``size`` bytes from an entry, or KeyStoreError."""
    try:
        raw = base64.b64decode(entry[field], validate=True)
    except (KeyError, TypeError, binascii.Error, ValueError) as exc:
        raise KeyStoreError("A keychain entry holds no valid key") from exc
    if len(raw) != size:
        raise KeyStoreError("A keychain entry holds no valid key")
    return raw


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


# ---------- signing keys (SEC-B2) ----------

def signing_name(workspace_id: str, reviewer: str) -> str:
    return _checked(f"sign:{workspace_id}:{reviewer}")


def create_signing_key(workspace_id: str, reviewer: str) -> bytes:
    """A new Ed25519 key for ``reviewer`` in ``workspace_id``, kept in this account's keychain. Returns the public key.
    Refused if this account already holds one: a key is never replaced (it would orphan its signatures)."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat
    private = Ed25519PrivateKey.generate()
    raw = private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    put(signing_name(workspace_id, reviewer), {"algorithm": "Ed25519", "key": b64(raw), "public": b64(public)})
    return public


def signer(workspace_id: str, reviewer: str):
    """(sign, public key) for a reviewer whose key is in this account's keychain."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    entry = get(signing_name(workspace_id, reviewer))
    if entry is None or entry.get("algorithm") != "Ed25519":
        raise KeyStoreError(f"This account holds no signing key for {reviewer} in workspace {workspace_id}")
    private = Ed25519PrivateKey.from_private_bytes(key_bytes(entry))
    public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    if b64(public) != entry.get("public"):
        raise KeyStoreError("The signing key in the keychain does not match its public key")
    return private.sign, public
