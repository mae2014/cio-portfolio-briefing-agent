"""Resolve resources in a source checkout or an installed wheel."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]

SOURCE_CHECKOUT = (
    PACKAGE.parent.name == "src"
    and (ROOT / "pyproject.toml").is_file()
)


def asset_path(name: str) -> Path:
    """Use source assets in development and packaged assets after installation."""
    base = ROOT if SOURCE_CHECKOUT else PACKAGE / "_assets"
    return base / name


def default_workspace() -> Path:
    """Never store user reviews inside an installed Python package."""
    if SOURCE_CHECKOUT:
        return ROOT / "workspace"
    return Path.home() / "CIO-Control" / "workspace"
