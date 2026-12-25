"""Supply chain (Package D1-D3): pinned actions, hash-locked dependencies, the static-analysis gate. Reads files only."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)(.*)$")


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_full_commit_sha(workflow):
    uses = [USES.match(line) for line in workflow.read_text(encoding="utf-8").splitlines() if USES.match(line)]
    assert uses, "no action found"
    for m in uses:
        ref, rest = m.group(1), m.group(2)
        assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref), f"{workflow.name}: {ref} is not pinned to a commit SHA"
        assert re.match(r"\s+# v\d", rest), f"{workflow.name}: {ref} has no tag comment"


def _lock() -> dict[str, list[str]]:
    blocks, current = {}, None
    for line in (ROOT / "requirements.lock").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+)==\S+", line)
        if m:
            current = (m.group(1).lower().replace("_", "-"), line)
            blocks.setdefault(current, [])
        elif current and "--hash=sha256:" in line:
            blocks[current].append(line)
    return blocks


def test_every_locked_package_carries_hashes():
    blocks = _lock()
    assert blocks
    assert all(hashes for hashes in blocks.values()), [k[1] for k, v in blocks.items() if not v]


def test_every_declared_requirement_is_locked():
    locked = {name for name, _ in _lock()}
    for source in ("requirements.txt", "requirements-llm.txt", "requirements-secure.txt"):
        for line in (ROOT / source).read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if line:
                name = re.match(r"[A-Za-z0-9_.-]+", line).group(0).lower().replace("_", "-")
                assert name in locked, f"{source}: {name} is not in requirements.lock (uv pip compile --universal --generate-hashes)"


def test_static_analysis_is_part_of_the_gate():
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert re.search(r"^check:.*\bsast\b", makefile, re.M) and "bandit -q -r src scripts -ll" in makefile
    assert "bandit" in (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert (ROOT / ".github" / "workflows" / "codeql.yml").exists()
