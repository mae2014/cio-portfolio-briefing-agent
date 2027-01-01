"""Include runtime assets in the distributable package."""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent

ASSETS = (
    "frontend/index.html",
    "config/control.yaml",
    "config/analyst.yaml",
    # the 2.x rules and the two schemas, used by cio_agent.contract_v3 (contract 3.0, lot 1)
    "contract/validate_contract.py",
    "contract/run_output.schema.json",
    "contract/run_output.v3.schema.json",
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
