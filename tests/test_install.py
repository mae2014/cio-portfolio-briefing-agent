"""Installation: `cio-control serve` opens the browser (not with --no-browser) and says what to do when the port is taken."""

from __future__ import annotations

import re
import socket
from unittest import mock

from cio_agent import server


def run_serve(argv):
    real = server.make_server

    def make(*a, **k):
        srv = real(*a, **k)
        srv.serve_forever = mock.Mock(side_effect=KeyboardInterrupt)
        return srv
    with mock.patch.object(server, "make_server", make), mock.patch.object(server.webbrowser, "open") as opened:
        code = server.main(argv)
    return code, opened


def test_serve_opens_the_browser_on_the_local_address(tmp_path, capsys):
    code, opened = run_serve(["serve", "--port", "0", "--workspace", str(tmp_path)])
    assert code == 0 and opened.call_count == 1
    url = opened.call_args.args[0]
    assert re.fullmatch(r"http://127\.0\.0\.1:\d+/#c=[A-Za-z0-9_-]{22}", url)      # a one-time opening link (SEC-001)
    assert url in capsys.readouterr().out


def test_no_browser_opens_nothing(tmp_path):
    code, opened = run_serve(["serve", "--port", "0", "--no-browser", "--workspace", str(tmp_path)])
    assert code == 0 and opened.call_count == 0


def test_a_port_in_use_is_explained(tmp_path, capsys):
    taken = socket.socket()
    taken.bind(("127.0.0.1", 0))
    taken.listen()
    port = taken.getsockname()[1]
    try:
        with mock.patch.object(server.webbrowser, "open") as opened:
            assert server.main(["serve", "--port", str(port), "--workspace", str(tmp_path)]) == 2
        err = capsys.readouterr().err
        assert f"Port {port} is already in use" in err and f"cio-control serve --port {port + 1}" in err and opened.call_count == 0
    finally:
        taken.close()


def test_the_python_version_is_the_one_the_install_guide_names():
    from pathlib import Path

    import tomllib
    root = Path(__file__).resolve().parents[1]
    required = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["requires-python"]
    guide = (root / "docs" / "INSTALL.md").read_text(encoding="utf-8")
    assert required == ">=3.11" and "Python 3.11" in guide
    for words in ("macOS", "Windows", "cio-control serve", "--no-browser", "already in use", "python3 --version", "py --version",
                  "cio-control backup", "cio-control verify", "127.0.0.1"):
        assert words in guide, words
