"""An in-memory keychain for tests. The product refuses it by name (it is in no accepted module); the fixture adds it
to the accepted list for the test only, so no test ever writes into the real keychain of this computer."""

from __future__ import annotations

import pytest


@pytest.fixture()
def memory_keychain(monkeypatch):
    keyring = pytest.importorskip("keyring")
    from keyring.backend import KeyringBackend
    from keyring.errors import PasswordDeleteError

    from cio_agent import keystore

    class MemoryKeyring(KeyringBackend):
        priority = 1

        def __init__(self) -> None:
            super().__init__()
            self.entries: dict[tuple[str, str], str] = {}

        def get_password(self, service, username):
            return self.entries.get((service, username))

        def set_password(self, service, username, password):
            self.entries[(service, username)] = password

        def delete_password(self, service, username):
            if self.entries.pop((service, username), None) is None:
                raise PasswordDeleteError(username)

    store = MemoryKeyring()
    # the product checks a store by class identity (F-09): the module must really define this class under its name
    monkeypatch.setattr(__import__("sys").modules[__name__], "MemoryKeyring", MemoryKeyring, raising=False)
    monkeypatch.setattr(keyring, "get_keyring", lambda: store)
    monkeypatch.setattr(keystore, "ACCEPTED", keystore.ACCEPTED | {(MemoryKeyring.__module__, "MemoryKeyring")})
    return store
