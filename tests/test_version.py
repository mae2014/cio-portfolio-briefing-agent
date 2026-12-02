"""One version, said the same way in the package, its metadata and the changelog."""

from __future__ import annotations

import re
from pathlib import Path

import tomllib
from packaging.version import Version

from cio_agent import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_the_package_and_pyproject_carry_the_same_version():
    declared = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert declared == __version__
    assert str(Version(declared)) == declared            # already in its normalized PEP 440 form


def test_the_changelog_has_a_section_for_this_version():
    v = Version(__version__)
    semver = f"{v.base_version}-{v.pre[0]}{v.pre[1]}" if v.pre else v.base_version   # 1.0.0rc1 -> 1.0.0-rc1
    heads = re.findall(r"^## \[([^\]]+)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert heads[0] == "Unreleased" and heads[1] == semver, heads[:2]
