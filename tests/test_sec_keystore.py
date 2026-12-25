"""The keychain store (SEC-B2, SEC-C): three OS keychains accepted by name, every other store refused, no fallback."""

from __future__ import annotations

import pytest

keyring = pytest.importorskip("keyring")

import keychain_helpers  # noqa: E402

from cio_agent import keystore  # noqa: E402

memory_keychain = keychain_helpers.memory_keychain


def real(module: str, name: str):
    """An instance of the class keyring really defines under that name. Built only: no test reads or writes through it
    unless the test replaces its methods first, so this computer's keychain is never touched."""
    import importlib
    return getattr(importlib.import_module(module), name)()


def backend(module: str, name: str):
    cls = type(name, (), {"get_password": lambda *a: None, "set_password": lambda *a: None})
    cls.__module__ = module
    return cls()


@pytest.mark.parametrize("module, name", [
    ("keyrings.alt.file", "PlaintextKeyring"), ("keyrings.alt.file", "EncryptedKeyring"), ("keyring.backends.null", "Keyring"),
    ("keyring.backends.fail", "Keyring"), ("keyring.backends.chainer", "ChainerBackend"), ("keyring.backends.kwallet", "DBusKeyring"),
    ("somebody.else", "Keyring"),
])
def test_every_other_store_is_refused_by_name_and_nothing_is_written(monkeypatch, module, name):
    store = backend(module, name)
    written = []
    store.set_password = lambda *a: written.append(a)
    monkeypatch.setattr(keyring, "get_keyring", lambda: store)
    with pytest.raises(keystore.KeyStoreError, match=f"{module}.{name} is not accepted"):
        keystore.put("kek:" + "0" * 32, {"key": "x"})
    with pytest.raises(keystore.KeyStoreError):
        keystore.create_signing_key("0" * 32, "ada")
    assert written == []


@pytest.mark.parametrize("module, name", sorted(keystore.ACCEPTED))
def test_the_three_os_keychains_are_accepted(monkeypatch, module, name):
    monkeypatch.setattr(keyring, "get_keyring", lambda: real(module, name))
    assert keystore.store_name() == f"{module}.{name}"


def test_without_the_secure_extra_the_message_says_how_to_install_it(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "keyring", None)
    with pytest.raises(keystore.KeyStoreError, match=r"\[secure\] extra"):
        keystore.store_name()


def test_a_key_is_never_overwritten_and_names_are_fixed(memory_keychain):
    keystore.put("kek:" + "a" * 32, {"key": "one"})
    with pytest.raises(keystore.KeyStoreError, match="never overwritten"):
        keystore.put("kek:" + "a" * 32, {"key": "two"})
    assert keystore.get("kek:" + "a" * 32) == {"key": "one"}
    for bad in ("kek:short", "sign:" + "a" * 32 + ":Ada", "other:" + "a" * 32, "kek:" + "a" * 32 + "\n"):
        with pytest.raises(ValueError):
            keystore.get(bad)


def test_a_signing_key_is_created_once_and_signs(memory_keychain):
    pytest.importorskip("cryptography")
    from cio_agent.reviewers import ed25519_verify
    public = keystore.create_signing_key("b" * 32, "ada")
    with pytest.raises(keystore.KeyStoreError):
        keystore.create_signing_key("b" * 32, "ada")
    sign, again = keystore.signer("b" * 32, "ada")
    assert again == public and ed25519_verify(public, sign(b"line"), b"line") and not ed25519_verify(public, sign(b"line"), b"other")
    with pytest.raises(keystore.KeyStoreError, match="no signing key"):
        keystore.signer("b" * 32, "pam")
    stored = memory_keychain.entries[(keystore.SERVICE, "sign:" + "b" * 32 + ":ada")]
    assert "private" not in stored and keystore.b64(public) in stored


def test_a_damaged_entry_is_an_error_not_an_empty_key(memory_keychain):
    memory_keychain.entries[(keystore.SERVICE, "kek:" + "c" * 32)] = "not json"
    with pytest.raises(keystore.KeyStoreError, match="not readable"):
        keystore.get("kek:" + "c" * 32)
    with pytest.raises(keystore.KeyStoreError):
        keystore.key_bytes({"key": "AAAA"})



def _chain(monkeypatch, *stores):
    from keyring.backends.chainer import ChainerBackend
    monkeypatch.setattr(ChainerBackend, "backends", list(stores))
    chain = ChainerBackend()
    monkeypatch.setattr(keyring, "get_keyring", lambda: chain)
    return chain


def test_a_chain_led_by_an_os_keychain_uses_only_that_keychain(monkeypatch):
    """macOS CI runners make keyring chain several stores. Only the first, an accepted keychain, is ever used: the
    weaker store behind it is neither written nor read (a value planted there is never returned)."""
    good, weak = real("keyring.backends.macOS", "Keyring"), backend("keyrings.alt.file", "PlaintextKeyring")
    kept, planted = {}, []
    good.set_password = lambda service, name, value: kept.__setitem__(name, value)
    good.get_password = lambda service, name: kept.get(name)
    weak.set_password = lambda *a: planted.append(a)
    weak.get_password = lambda service, name: '{"key": "planted"}'
    _chain(monkeypatch, good, weak)
    assert keystore.store_name() == "keyring.backends.macOS.Keyring"
    assert keystore.get("kek:" + "b" * 32) is None
    keystore.put("kek:" + "b" * 32, {"key": "mine"})
    assert keystore.get("kek:" + "b" * 32) == {"key": "mine"} and planted == []


def test_a_chain_led_by_another_store_is_refused_under_that_stores_name(monkeypatch):
    weak, good = backend("keyrings.alt.file", "PlaintextKeyring"), real("keyring.backends.macOS", "Keyring")
    written = []
    weak.set_password = good.set_password = lambda *a: written.append(a)
    _chain(monkeypatch, weak, good)
    with pytest.raises(keystore.KeyStoreError, match="keyrings.alt.file.PlaintextKeyring is not accepted"):
        keystore.put("kek:" + "c" * 32, {"key": "x"})
    assert written == []


def test_an_empty_chain_is_refused(monkeypatch):
    _chain(monkeypatch)
    with pytest.raises(keystore.KeyStoreError, match="chainer.ChainerBackend is not accepted"):
        keystore.store_name()


# ---------- F-09 (independent review): accepted by class identity, not by name ----------

@pytest.mark.parametrize("module, name", sorted(keystore.ACCEPTED))
def test_a_class_that_only_carries_an_accepted_name_is_refused(monkeypatch, module, name):
    """Attack K1: a store declares the module and name of an OS keychain. It is refused and nothing is written."""
    store = backend(module, name)
    written = []
    store.set_password = lambda *a: written.append(a)
    monkeypatch.setattr(keyring, "get_keyring", lambda: store)
    with pytest.raises(keystore.KeyStoreError, match="only carries that name"):
        keystore.put("kek:" + "d" * 32, {"key": "x"})
    with pytest.raises(keystore.KeyStoreError, match="is not accepted"):
        keystore.store_name()
    assert written == []


def test_a_subclass_of_an_os_keychain_is_refused(monkeypatch):
    from keyring.backends import macOS
    sub = type("Keyring", (macOS.Keyring,), {"__module__": "keyring.backends.macOS"})
    monkeypatch.setattr(keyring, "get_keyring", lambda: sub())
    with pytest.raises(keystore.KeyStoreError, match="only carries that name"):
        keystore.store_name()


def test_a_chain_led_by_a_store_that_only_carries_an_accepted_name_is_refused(monkeypatch):
    fake, written = backend("keyring.backends.macOS", "Keyring"), []
    fake.set_password = lambda *a: written.append(a)
    _chain(monkeypatch, fake)
    with pytest.raises(keystore.KeyStoreError, match="only carries that name"):
        keystore.put("kek:" + "e" * 32, {"key": "x"})
    assert written == []
