"""Shared test set-up: every local server started by a test is registered, so tests can open a real session
(tests/live_session.py). Registration only records the server; it changes nothing in how the server behaves.
It is installed at import, before any fixture of any scope starts a server."""

import live_session

from cio_agent import server as _server

_activate = _server.WorkspaceServer.server_activate


def _activate_and_register(self):
    _activate(self)
    live_session.register(self)


_server.WorkspaceServer.server_activate = _activate_and_register
