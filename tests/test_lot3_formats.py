"""Lot 3: two engine changes outside the contract, in formats.py (coordinating session's conditions).

- ``_pct`` counts instead of comparing every pair (10,000 classes took 11 minutes): the same text as the pairwise version
  of f7b9615, quoted below, on ties, repeated limits and signed zeros.
- ``_fixed`` uses a wide decimal context: the default 28 digits raised InvalidOperation on amounts the loader accepts.
  The largest finite double, written in full, goes through the server and the command line, briefing included.
"""

from __future__ import annotations

import random
import sys
from collections.abc import Iterable
from pathlib import Path

import pytest
from lot3_books import book

from cio_agent import formats
from cio_agent.cli import main as engine
from cio_agent.server import run_engine

ROOT = Path(__file__).resolve().parents[1]


def pairwise(value: float, decimals: int, lang: str, limits: Iterable[float]) -> str:
    """formats._pct as it was at f7b9615, unchanged."""
    limits = [x for x in limits if x != value]
    while decimals < 6 and any(formats._fixed(x, decimals) == formats._fixed(value, decimals) for x in limits):
        decimals += 1
    return formats.number(value, decimals, lang)


HAND = [
    (10.04, [10.04, 10.04, 10.0, 10.1]),          # the value repeated among the limits, a neighbour printing alike
    (10.0, [10.0, 10.0, 10.0]),                   # only ties: never more decimals
    (0.0, [-0.0, 0.0, 0.04]),                     # signed zeros are equal values
    (-0.0, [0.0, 0.00001]),
    (33.333333, [33.3333333, 33.33333, 33.333333]),
    (12.5, [12.45, 12.55, 12.5, 12.5]),           # half-up neighbours on both sides
    (1e-7, [2e-7, 0.0]),                          # nothing tells them apart within six decimals
    (99.99995, [99.99994, 100.0]),
]


@pytest.mark.parametrize("value, limits", HAND)
@pytest.mark.parametrize("decimals", [1, 2])
@pytest.mark.parametrize("lang", ["en", "fr"])
def test_pct_prints_what_the_pairwise_version_printed(value, limits, decimals, lang):
    assert formats._pct(value, decimals, lang, limits) == pairwise(value, decimals, lang, limits)


def test_pct_agrees_with_the_pairwise_version_on_random_lists_with_ties():
    rng = random.Random(20261230)
    grid = [round(rng.uniform(0, 100), rng.choice([0, 1, 2, 3, 4, 6, 7])) for _ in range(60)]
    for _ in range(4000):
        limits = [rng.choice(grid) for _ in range(rng.randint(0, 12))]
        limits += limits[: rng.randint(0, len(limits))]                       # repeated limits
        value = rng.choice(limits + [rng.choice(grid)]) if limits else rng.choice(grid)
        decimals = rng.choice([1, 2])
        assert formats._pct(value, decimals, "en", limits) == pairwise(value, decimals, "en", limits), (value, limits)


# The loader accepts at most 15 significant digits (a value it can hold exactly): the largest amount it accepts is
# 999,999,999,999,999 followed by 293 zeros, 308 digits written in full, beyond the 28 digits of the default context.
LARGEST = "999999999999999" + "0" * 293


def test_the_largest_accepted_amount_goes_through_the_server_with_its_briefing():
    assert len(LARGEST) == 308 and float(LARGEST) < sys.float_info.max
    over = "9999999999999999" + "0" * 292                 # 16 significant digits: refused by the loader, as before
    settings, files = book([("Equity", over, "60", "0", "100"), ("Cash", "40", "40", "0", "100")], cap="100")
    assert run_engine(settings, files)[0] == 422
    settings, files = book([("Equity", LARGEST, "60", "0", "100"), ("Cash", "40", "40", "0", "100")], cap="100")
    status, body = run_engine(settings, files)
    assert status == 200, body
    assert body["briefing"] and body["run"]["economicExposure"]["status"] == "NOT_CALCULATED"


def test_the_largest_accepted_amount_goes_through_the_command_line_with_its_briefing(tmp_path):
    """The bundled synthetic sample (the command line takes only synthetic data), its first class at the largest amount,
    the manifest's fingerprint following (test_evi001d.copy_sample)."""
    from test_evi001d import copy_sample
    lines = (ROOT / "data" / "sample" / "portfolio.csv").read_text(encoding="utf-8").splitlines()
    first = lines[1].split(",")
    first[1] = LARGEST
    data = copy_sample(tmp_path, portfolio="\n".join([lines[0], ",".join(first), *lines[2:]]) + "\n")
    out = tmp_path / "out"
    code = engine(["--config", str(ROOT / "config" / "example.yaml"), "--data-dir", str(data),
                   "--output", str(out / "briefing.md"), "--run-output", str(out / "run_output.json")])
    assert code == 0
    assert (out / "briefing.md").read_text(encoding="utf-8") and (out / "run_output.json").is_file()
