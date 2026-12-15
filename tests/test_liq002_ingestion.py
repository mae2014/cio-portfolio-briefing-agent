"""LIQ-002a: exact monetary ingestion or explicit refusal."""

import runpy
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from cio_agent.loader import InputError, _numeric
from cio_agent.server import run_engine

COLUMNS = [
    ("portfolio", "market_value"),
    ("liquidity", "expected_inflows"),
    ("liquidity", "expected_outflows"),
]


@pytest.mark.parametrize("name,column", COLUMNS)
@pytest.mark.parametrize("raw", [
    "0",
    "0.001",
    "0.0099999999",
    "2007000",
    "2006999.99",
    "1234567890123.45",
    "1000000000000000",
    "9007199254740992",
])
def test_exact_amount_is_preserved(name, column, raw):
    frame = pd.DataFrame({column: [raw]})

    _numeric(frame, name, [column], minimum=0)

    actual = Decimal(repr(float(frame.iloc[0][column])))

    assert actual == Decimal(raw)


@pytest.mark.parametrize("name,column", COLUMNS)
@pytest.mark.parametrize("raw", [
    "9007199254740993",
    "12345678901234567.89",
    "1000000000000000.01",
])
def test_lossy_amount_is_refused(name, column, raw):
    frame = pd.DataFrame({column: ["1000", raw]})

    with pytest.raises(InputError) as exc:
        _numeric(frame, name, [column], minimum=0)

    message = str(exc.value)

    assert f"{name}.{column}" in message
    assert "row 3" in message
    assert raw in message


@pytest.mark.parametrize("name,column", COLUMNS)
@pytest.mark.parametrize("raw", [
    "1e3",
    "1,000",
    "NaN",
    "Infinity",
    "-0.01",
    "",
])
def test_invalid_money_is_refused(name, column, raw):
    frame = pd.DataFrame({column: [raw]})

    with pytest.raises(InputError):
        _numeric(frame, name, [column], minimum=0)


def test_refused_review_leaves_no_saved_output(tmp_path):
    fixture = runpy.run_path(
        str(Path.cwd() / "scripts/check_installed.py")
    )

    files = dict(fixture["FILES"])

    files["portfolio.csv"] = files["portfolio.csv"].replace(
        "Cash,8750000",
        "Cash,9007199254740993",
    )

    workspace = tmp_path / "workspace"

    status, body = run_engine(
        fixture["SETTINGS"],
        files,
        workspace,
    )

    assert status == 422
    assert body["ok"] is False
    assert body["state"] == "BLOCKED_DATA_QUALITY"
    assert "portfolio.market_value" in body["error"]
    assert not list(workspace.rglob("run_output.json"))
    assert not list(workspace.rglob("briefing.md"))


def test_deterministic_precision_sweep():
    import random

    from cio_agent.loader import exact_money

    rng = random.Random(260215)

    accepted = 0
    refused = 0

    for _ in range(50000):
        digits = rng.randint(1, 18)
        integer = rng.randrange(10 ** (digits - 1), 10 ** digits)
        places = rng.randint(0, 8)

        raw = format(
            Decimal(integer).scaleb(-places),
            "f",
        )

        original = Decimal(raw)
        representable = Decimal(repr(float(raw))) == original

        if representable:
            result = exact_money(raw, "precision_sweep")
            assert Decimal(repr(result)) == original
            accepted += 1
        else:
            with pytest.raises(InputError):
                exact_money(raw, "precision_sweep")
            refused += 1

    assert accepted + refused == 50000
    assert accepted > 0
    assert refused > 0

    print(
        f"PRECISION SWEEP: {accepted} accepted, "
        f"{refused} refused, zero silent alterations"
    )
