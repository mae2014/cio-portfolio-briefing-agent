"""The pre-push hook (scripts/hooks/pre-push) picks an interpreter that has pytest, or refuses the push and says why.

Each case runs the real hook in a throw-away git repository whose Makefile only records the interpreter it was given,
with fake interpreters that can or cannot import pytest.

Every git call here runs without the GIT_* variables of the parent process: the hook runs make check, and git exports
GIT_DIR to a hook (always from a linked worktree), so an inherited GIT_DIR would point these calls at the real repository.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "scripts" / "hooks" / "pre-push"
pytestmark = pytest.mark.skipif(not (shutil.which("git") and shutil.which("make") and shutil.which("sh")), reason="needs git, make and sh")


def fake_python(path: Path, has_pytest: bool) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n[ \"$1\" = \"-c\" ] && exit {0 if has_pytest else 1}\nexit 0\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]


def clean_env() -> dict[str, str]:
    """The parent environment without CIO_PY and without any GIT_* variable (GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE...)."""
    return {k: v for k, v in os.environ.items() if k != "CIO_PY" and not k.startswith("GIT_")}


def make_repo(root: Path) -> Path:
    (root / "scripts" / "hooks").mkdir(parents=True)
    shutil.copy(HOOK, root / "scripts" / "hooks" / "pre-push")
    (root / "Makefile").write_text("check:\n\t@echo \"$(PY)\" > used.txt\n")
    (root / ".gitignore").write_text(".venv/\nused.txt\n")
    env = clean_env()
    subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
    subprocess.run([*GIT, "add", "-A"], cwd=root, env=env, check=True)
    subprocess.run([*GIT, "commit", "-q", "-m", "start"], cwd=root, env=env, check=True)
    return root


@pytest.fixture()
def repo(tmp_path):
    return make_repo(tmp_path / "repo")


def run(repo: Path, tmp_path: Path, system_has_pytest: bool, cio_py: str | None = None, pushed: str = ""):
    bin_dir = tmp_path / "bin"
    fake_python(bin_dir / "python3", system_has_pytest)
    env = clean_env()
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    if cio_py:
        env["CIO_PY"] = cio_py
    done = subprocess.run(["sh", "scripts/hooks/pre-push"], cwd=repo, env=env, input=pushed, capture_output=True, text=True, timeout=60)
    used = (repo / "used.txt").read_text().strip() if (repo / "used.txt").exists() else None
    return done, used


# ---------- which interpreter ----------

def test_without_a_venv_the_system_python3_is_used(repo, tmp_path):
    done, used = run(repo, tmp_path, system_has_pytest=True)
    assert done.returncode == 0 and used == "python3", done.stderr


def test_the_project_venv_is_used_when_it_exists(repo, tmp_path):
    fake_python(repo / ".venv" / "bin" / "python", True)
    done, used = run(repo, tmp_path, system_has_pytest=True)
    assert done.returncode == 0 and used == ".venv/bin/python", done.stderr


def test_cio_py_comes_before_the_venv(repo, tmp_path):
    fake_python(repo / ".venv" / "bin" / "python", True)
    chosen = fake_python(tmp_path / "chosen" / "python", True)
    done, used = run(repo, tmp_path, system_has_pytest=True, cio_py=str(chosen))
    assert done.returncode == 0 and used == str(chosen), done.stderr


# ---------- refused, with the reason ----------

def test_a_venv_without_pytest_refuses_the_push_and_says_why(repo, tmp_path):
    """Regression: the hook called the system python3 although .venv had only the [llm] extra, and failed without a reason."""
    fake_python(repo / ".venv" / "bin" / "python", False)
    done, used = run(repo, tmp_path, system_has_pytest=True)   # no silent fallback to python3
    assert done.returncode == 1 and used is None                  # make check never ran
    assert "push refused: .venv/bin/python (the project's .venv) cannot import pytest" in done.stderr
    assert 'uv pip install --python .venv/bin/python -e ".[dev,ui-test]"' in done.stderr and "CIO_PY" in done.stderr


def test_a_system_python3_without_pytest_is_refused(repo, tmp_path):
    done, used = run(repo, tmp_path, system_has_pytest=False)
    assert done.returncode == 1 and used is None and "python3" in done.stderr and "cannot import pytest" in done.stderr


def test_a_cio_py_without_pytest_is_refused_not_replaced(repo, tmp_path):
    fake_python(repo / ".venv" / "bin" / "python", True)
    chosen = fake_python(tmp_path / "chosen" / "python", False)
    done, used = run(repo, tmp_path, system_has_pytest=True, cio_py=str(chosen))
    assert done.returncode == 1 and used is None and f"{chosen} (CIO_PY) cannot import pytest" in done.stderr


def test_a_missing_cio_py_is_refused(repo, tmp_path):
    done, used = run(repo, tmp_path, system_has_pytest=True, cio_py=str(tmp_path / "nowhere" / "python"))
    assert done.returncode == 1 and used is None and "nowhere" in done.stderr


# ---------- the folder must hold what is pushed ----------

@pytest.mark.parametrize("change", ["modified", "staged", "new file"])
def test_changes_not_committed_refuse_the_push(repo, tmp_path, change):
    fake_python(repo / ".venv" / "bin" / "python", True)
    if change == "new file":
        (repo / "tests_new.py").write_text("x = 1\n")
    else:
        (repo / "Makefile").write_text((repo / "Makefile").read_text() + "# edited\n")
        if change == "staged":
            subprocess.run([*GIT, "add", "Makefile"], cwd=repo, env=clean_env(), check=True)
    done, used = run(repo, tmp_path, system_has_pytest=True)
    assert done.returncode == 1 and used is None
    assert "push refused: the folder has changes that are not committed" in done.stderr
    assert ("tests_new.py" if change == "new file" else "Makefile") in done.stderr


def test_ignored_files_do_not_count_as_changes(repo, tmp_path):
    fake_python(repo / ".venv" / "bin" / "python", True)      # .venv/ is ignored
    done, used = run(repo, tmp_path, system_has_pytest=True)
    assert done.returncode == 0 and used == ".venv/bin/python", done.stderr


# ---------- only what the folder holds can be pushed ----------

ZERO = "0" * 40


def git(repo: Path, *args: str) -> str:
    return subprocess.run([*GIT, *args], cwd=repo, env=clean_env(), check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def other(repo):
    """A branch "other" one commit ahead, while the folder stays on the first branch."""
    here = git(repo, "symbolic-ref", "--short", "HEAD")
    git(repo, "checkout", "-q", "-b", "other")
    (repo / "more.txt").write_text("more\n")
    git(repo, "add", "more.txt")
    git(repo, "commit", "-q", "-m", "more")
    sha = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", here)
    return here, sha


def test_pushing_the_branch_the_folder_is_on_runs_the_check(repo, tmp_path):
    fake_python(repo / ".venv" / "bin" / "python", True)
    head, here = git(repo, "rev-parse", "HEAD"), git(repo, "symbolic-ref", "--short", "HEAD")
    done, used = run(repo, tmp_path, True, pushed=f"refs/heads/{here} {head} refs/heads/{here} {ZERO}\n")
    assert done.returncode == 0 and used == ".venv/bin/python", done.stderr


@pytest.mark.parametrize("remote", ["refs/heads/other", "refs/heads/main"])   # git push origin other / other:main
def test_pushing_another_branch_than_the_folder_is_refused(repo, tmp_path, other, remote):
    fake_python(repo / ".venv" / "bin" / "python", True)
    here, sha = other
    done, used = run(repo, tmp_path, True, pushed=f"refs/heads/other {sha} {remote} {ZERO}\n")
    assert done.returncode == 1 and used is None                  # make check never ran
    assert "push refused: refs/heads/other" in done.stderr and f"The folder is on {here}" in done.stderr
    assert "git checkout other" in done.stderr


def test_one_ref_out_of_several_that_is_not_head_refuses_the_push(repo, tmp_path, other):
    fake_python(repo / ".venv" / "bin" / "python", True)
    here, sha = other
    head = git(repo, "rev-parse", "HEAD")
    lines = f"refs/heads/{here} {head} refs/heads/{here} {ZERO}\nrefs/heads/other {sha} refs/heads/other {ZERO}\n"
    done, used = run(repo, tmp_path, True, pushed=lines)
    assert done.returncode == 1 and used is None and "git checkout other" in done.stderr


def test_a_tag_on_head_is_accepted_and_a_tag_elsewhere_refused(repo, tmp_path, other):
    fake_python(repo / ".venv" / "bin" / "python", True)
    _, sha = other
    git(repo, "tag", "-a", "-m", "here", "v1")                 # annotated: its own object, peeled to HEAD
    git(repo, "tag", "-a", "-m", "there", "v2", sha)
    ok, used = run(repo, tmp_path, True, pushed=f"refs/tags/v1 {git(repo, 'rev-parse', 'v1')} refs/tags/v1 {ZERO}\n")
    assert ok.returncode == 0 and used == ".venv/bin/python", ok.stderr
    (repo / "used.txt").unlink()
    no, used = run(repo, tmp_path, True, pushed=f"refs/tags/v2 {git(repo, 'rev-parse', 'v2')} refs/tags/v2 {ZERO}\n")
    assert no.returncode == 1 and used is None and "git checkout v2" in no.stderr


def test_deleting_a_remote_branch_sends_no_commit_and_is_not_refused(repo, tmp_path, other):
    fake_python(repo / ".venv" / "bin" / "python", True)
    _, sha = other
    done, used = run(repo, tmp_path, True, pushed=f"(delete) {ZERO} refs/heads/other {sha}\n")
    assert done.returncode == 0 and used is None, done.stderr       # no code sent: make check is not run


def test_a_push_of_deletions_only_passes_with_changes_not_committed(repo, tmp_path, other):
    """Regression: git push origin --delete ... was refused when the folder held work not committed, though it sends no code."""
    fake_python(repo / ".venv" / "bin" / "python", False)          # not even an interpreter with pytest is needed
    _, sha = other
    (repo / "Makefile").write_text((repo / "Makefile").read_text() + "# edited\n")
    (repo / "tests_new.py").write_text("x = 1\n")
    lines = f"(delete) {ZERO} refs/heads/other {sha}\n(delete) {ZERO} refs/tags/v0 {sha}\n"
    done, used = run(repo, tmp_path, True, pushed=lines)
    assert done.returncode == 0 and used is None, done.stderr
    assert "only deletions of remote refs, no code sent" in done.stderr


def test_a_deletion_with_a_commit_sent_is_still_checked(repo, tmp_path, other):
    fake_python(repo / ".venv" / "bin" / "python", True)
    here, sha = other
    head = git(repo, "rev-parse", "HEAD")
    lines = f"(delete) {ZERO} refs/heads/other {sha}\nrefs/heads/{here} {head} refs/heads/{here} {ZERO}\n"
    (repo / "tests_new.py").write_text("x = 1\n")
    refused, used = run(repo, tmp_path, True, pushed=lines)
    assert refused.returncode == 1 and used is None and "changes that are not committed" in refused.stderr
    (repo / "tests_new.py").unlink()
    done, used = run(repo, tmp_path, True, pushed=lines)
    assert done.returncode == 0 and used == ".venv/bin/python", done.stderr


# ---------- never the real repository ----------

def test_an_inherited_git_dir_never_reaches_another_repository(tmp_path, monkeypatch):
    """Regression: pushed from a linked worktree, the hook exported GIT_DIR to make check, and these tests ran git init
    and git commit in the real repository: core.bare became true and a commit "start" landed on its branch."""
    victim = make_repo(tmp_path / "victim")
    before = (git(victim, "rev-parse", "HEAD"), git(victim, "config", "--get", "core.bare"))
    monkeypatch.setenv("GIT_DIR", str(victim / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(victim))
    monkeypatch.setenv("GIT_INDEX_FILE", str(victim / ".git" / "index"))
    built = make_repo(tmp_path / "built")
    head = git(built, "rev-parse", "HEAD")
    fake_python(built / ".venv" / "bin" / "python", True)
    done, used = run(built, tmp_path, True, pushed=f"refs/heads/x {head} refs/heads/x {ZERO}\n")
    assert done.returncode == 0 and used == ".venv/bin/python", done.stderr
    monkeypatch.delenv("GIT_DIR")
    monkeypatch.delenv("GIT_WORK_TREE")
    monkeypatch.delenv("GIT_INDEX_FILE")
    assert (git(victim, "rev-parse", "HEAD"), git(victim, "config", "--get", "core.bare")) == before == (before[0], "false")
    assert (built / ".git").is_dir() and git(built, "log", "--format=%s") == "start"


def test_staged_fixture_never_changes_parent_index(repo, tmp_path, monkeypatch):
    victim = make_repo(tmp_path / "parent-repo")
    index = victim / ".git" / "index"
    before = index.read_bytes()

    monkeypatch.setenv("GIT_DIR", str(victim / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(victim))
    monkeypatch.setenv("GIT_INDEX_FILE", str(index))

    test_changes_not_committed_refuse_the_push(repo, tmp_path, "staged")

    assert index.read_bytes() == before
    assert git(victim, "status", "--porcelain") == ""
