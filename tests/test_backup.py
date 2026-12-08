"""`cio-control backup` and `restore`: a manifest checked file by file, every chain verified, never half written."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
from workspace_helpers import SECOND, files, flip, workspace

from cio_agent import backup as bk
from cio_agent.server import main


@pytest.fixture()
def ws(tmp_path):
    return workspace(tmp_path)


def rewrite(archive: Path, target: Path, change) -> Path:
    """A copy of the archive where ``change(name, data) -> data | None`` edits or drops each member."""
    with zipfile.ZipFile(archive) as src, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = change(info.filename, src.read(info.filename))
            if data is not None:
                dst.writestr(info.filename, data)
    return target


def test_the_archive_holds_every_file_and_its_fingerprint(ws, tmp_path):
    (ws["ws"] / "logs").mkdir()
    (ws["ws"] / "logs" / "cio-control.log").write_text("x\n", encoding="utf-8")
    archive = bk.backup(ws["ws"], tmp_path / "out")
    assert archive.name.startswith("cio-control-backup-") and archive.suffix == ".zip"
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("MANIFEST.json"))
        names = set(z.namelist())
    expected = {k: v for k, v in files(ws["ws"]).items() if not k.startswith("logs/")}
    assert manifest["format"] == "cio-control-backup" and {e["path"] for e in manifest["files"]} == set(expected)
    assert names == {"MANIFEST.json"} | {"workspace/" + k for k in expected}
    assert {"reviews/20261125T100719Z-3e10da74a686/decisions.jsonl", f"reviews/{SECOND}/decisions.jsonl", "analyst_consent.jsonl",
            "reviews/20261125T100719Z-3e10da74a686/settings.json"} <= set(expected)
    assert not list((tmp_path / "out").glob("*.partial"))


def test_a_full_restore_is_identical_byte_for_byte(ws, tmp_path):
    before = files(ws["ws"])
    archive = bk.backup(ws["ws"], tmp_path / "out")
    target = tmp_path / "elsewhere" / "workspace"
    result = bk.restore(archive, target)
    assert files(target) == before and result["reviews"] == 2 and result["files"] == len(before) and result["keptAside"] is None


def test_restore_refuses_to_overwrite_without_force_and_keeps_the_old_one_with_it(ws, tmp_path):
    archive = bk.backup(ws["ws"], tmp_path / "out")
    before = files(ws["ws"])
    (ws["ws"] / "note.txt").write_text("added after the backup", encoding="utf-8")
    current = files(ws["ws"])
    with pytest.raises(bk.BackupError, match="--force"):
        bk.restore(archive, ws["ws"])
    assert files(ws["ws"]) == current
    result = bk.restore(archive, ws["ws"], force=True)
    assert files(ws["ws"]) == before and files(result["keptAside"]) == current


@pytest.mark.parametrize("change, message", [
    (lambda n, d: d.replace(b"Awa", b"Awx", 1) if n.endswith("decisions.jsonl") else d, "altered"),          # one byte of a journal
    (lambda n, d: d + b" " if n.endswith("run_output.json") else d, "altered"),                              # a byte added
    (lambda n, d: None if n.endswith("settings.json") else d, "missing"),                                    # a file removed
    (lambda n, d: d.replace(b'"sha256"', b'"sha"', 1) if n == "MANIFEST.json" else d, "not valid"),          # manifest broken
    (lambda n, d: b"{}" if n == "MANIFEST.json" else d, "known format"),
    (lambda n, d: None if n == "MANIFEST.json" else d, "no manifest"),
])
def test_an_altered_archive_is_refused_and_nothing_is_written(ws, tmp_path, change, message):
    archive = rewrite(bk.backup(ws["ws"], tmp_path / "out"), tmp_path / "altered.zip", change)
    target = tmp_path / "restored"
    with pytest.raises(bk.BackupError, match=message):
        bk.restore(archive, target)
    assert not target.exists() and not list(tmp_path.glob(".cio-restore-*"))


def test_a_damaged_zip_is_refused(ws, tmp_path):
    raw = bytearray(bk.backup(ws["ws"], tmp_path / "out").read_bytes())
    raw[200] ^= 0xFF                                           # inside the first compressed member
    (tmp_path / "damaged.zip").write_bytes(bytes(raw))
    with pytest.raises(bk.BackupError):
        bk.restore(tmp_path / "damaged.zip", tmp_path / "restored")
    assert not (tmp_path / "restored").exists() and not list(tmp_path.glob(".cio-restore-*"))


def test_an_extra_file_or_a_path_outside_the_workspace_is_refused(ws, tmp_path):
    archive = bk.backup(ws["ws"], tmp_path / "out")
    extra = rewrite(archive, tmp_path / "extra.zip", lambda n, d: d)
    with zipfile.ZipFile(extra, "a") as z:
        z.writestr("workspace/../../evil.txt", "x")
    with pytest.raises(bk.BackupError, match="exactly the files"):
        bk.restore(extra, tmp_path / "restored")

    def escape(n, d):
        if n != "MANIFEST.json":
            return d
        m = json.loads(d)
        m["files"][0]["path"] = "../evil.txt"
        return json.dumps(m).encode()
    with pytest.raises(bk.BackupError, match="not valid"):
        bk.restore(rewrite(archive, tmp_path / "escape.zip", escape), tmp_path / "restored")
    assert not (tmp_path / "evil.txt").exists() and not (tmp_path / "restored").exists()


def test_a_journal_rewritten_with_its_fingerprint_is_still_refused_by_its_chain(ws, tmp_path):
    archive = bk.backup(ws["ws"], tmp_path / "out")
    flip(ws["b"] / "decisions.jsonl", 1)                       # the manifest is rebuilt to match: only the chain can tell
    forged = bk.backup(ws["ws"], tmp_path / "forged")
    assert archive != forged
    with pytest.raises(bk.BackupError, match=f"fails verification: decisions.jsonl of review {SECOND}"):
        bk.restore(forged, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()


def test_a_failure_while_writing_leaves_the_workspace_as_it_was(ws, tmp_path, monkeypatch):
    archive = bk.backup(ws["ws"], tmp_path / "out")
    (ws["ws"] / "note.txt").write_text("current", encoding="utf-8")
    current = files(ws["ws"])
    calls = []
    real = bk.os.replace

    def failing(src, dst):
        calls.append((Path(src).name, Path(dst).name))
        if len(calls) == 2:                                    # the copy cannot take the workspace's place
            raise OSError("disk full")
        return real(src, dst)
    monkeypatch.setattr(bk.os, "replace", failing)
    with pytest.raises(OSError):
        bk.restore(archive, ws["ws"], force=True)
    monkeypatch.undo()
    assert files(ws["ws"]) == current and not list(ws["ws"].parent.glob(".cio-restore-*"))
    assert not list(ws["ws"].parent.glob("workspace.before-restore-*"))


def test_the_commands(ws, tmp_path, capsys):
    out = tmp_path / "archives"
    assert main(["backup", "--workspace", str(ws["ws"]), "--out", str(out)]) == 0
    archive = next(out.glob("*.zip"))
    assert "Nothing was sent anywhere" in capsys.readouterr().out
    assert main(["restore", str(archive), "--workspace", str(ws["ws"])]) == 1
    assert "--force" in capsys.readouterr().err
    assert main(["restore", str(archive), "--workspace", str(tmp_path / "new")]) == 0
    assert "every chain verified" in capsys.readouterr().out and files(tmp_path / "new") == files(ws["ws"])
    with pytest.raises(SystemExit):
        main(["restore", "--workspace", str(ws["ws"])])        # an archive is required


def test_an_altered_workspace_is_backed_up_but_says_so(ws, tmp_path, capsys):
    flip(ws["b"] / "decisions.jsonl", 1)
    assert main(["backup", "--workspace", str(ws["ws"]), "--out", str(tmp_path / "a")]) == 1
    err = capsys.readouterr().err
    assert "refused at restore" in err and SECOND in err and len(list((tmp_path / "a").glob("*.zip"))) == 1
