"""Include runtime assets in the distributable package."""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent

ASSETS = (
    "frontend/index.html",
    "config/control.yaml",
    "config/analyst.yaml",
)


class BuildWithAssets(build_py):
    def run(self):
        super().run()
        for name in ASSETS:
            source = ROOT / name
            target = Path(self.build_lib) / "cio_agent" / "_assets" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            self.copy_file(str(source), str(target))


setup(cmdclass={"build_py": BuildWithAssets})
