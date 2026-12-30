"""Contract 3.0, group 20 (a): O-4, independent threshold tests, in the engine and both validators (lot 3).

Every expected status, concentration status and exposure amount below is written by hand, in exact decimals, from the
rule of the specification (section 2.8): BREACH when the exact weight is below the minimum or above the maximum by more
than 1e-9 point; WATCH within the watch buffer plus 1e-9 point of a bound; a cap breach above the cap by more than 1e-9
point. Nothing here is computed by the code under test.

Books of 100,000,000,000: one percentage point is 1,000,000,000, so 1e-9 point is exactly 1 of money, and a weight of
threshold + k x 1e-9 point is a market value of threshold x 1,000,000,000 + k.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from lot3_books import book, three

from cio_agent.contract_v3 import validate_bytes
from cio_agent.server import run_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "contract" / "tests"))
from v3_support import NODE, javascript_views, view  # noqa: E402

T = "100000000000"
ONE_POINT = 1_000_000_000


def value(threshold: int, k: int) -> str:
    return str(threshold * ONE_POINT + k)


# (case, class value text, total, target, minimum, maximum, cap, expected status, concentration status,
#  expected upper, lower and concentration amounts). Band 35-45, watch buffer 1, cap 50 unless stated.
BAND = [
    # the minimum, 35: below it by more than 1e-9 point is a breach; within 36 + 1e-9 it is a watch
    ("minimum -2e-9", value(35, -2), "BREACH", "0", "2", "0"),
    ("minimum -1e-9", value(35, -1), "WATCH", "0", "1", "0"),
    ("minimum exact", value(35, 0), "WATCH", "0", "0", "0"),
    ("minimum +1e-9", value(35, 1), "WATCH", "0", "0", "0"),
    ("minimum +2e-9", value(35, 2), "WATCH", "0", "0", "0"),
    # the lower watch line, minimum + buffer = 36
    ("lower watch -2e-9", value(36, -2), "WATCH", "0", "0", "0"),
    ("lower watch -1e-9", value(36, -1), "WATCH", "0", "0", "0"),
    ("lower watch exact", value(36, 0), "WATCH", "0", "0", "0"),
    ("lower watch +1e-9", value(36, 1), "WATCH", "0", "0", "0"),
    ("lower watch +2e-9", value(36, 2), "OK", "0", "0", "0"),
    # the upper watch line, maximum - buffer = 44
    ("upper watch -2e-9", value(44, -2), "OK", "0", "0", "0"),
    ("upper watch -1e-9", value(44, -1), "WATCH", "0", "0", "0"),
    ("upper watch exact", value(44, 0), "WATCH", "0", "0", "0"),
    ("upper watch +1e-9", value(44, 1), "WATCH", "0", "0", "0"),
    ("upper watch +2e-9", value(44, 2), "WATCH", "0", "0", "0"),
    # the maximum, 45
    ("maximum -2e-9", value(45, -2), "WATCH", "0", "0", "0"),
    ("maximum -1e-9", value(45, -1), "WATCH", "0", "0", "0"),
    ("maximum exact", value(45, 0), "WATCH", "0", "0", "0"),
    ("maximum +1e-9", value(45, 1), "WATCH", "1", "0", "0"),
    ("maximum +2e-9", value(45, 2), "BREACH", "2", "0", "0"),
]
# the concentration cap, 50, on a class of band 40-60 (watch lines 41 and 59, so the band is OK throughout)
CAP = [
    ("cap -2e-9", value(50, -2), "OK", "0"),
    ("cap -1e-9", value(50, -1), "OK", "0"),
    ("cap exact", value(50, 0), "OK", "0"),
    ("cap +1e-9", value(50, 1), "OK", "1"),
    ("cap +2e-9", value(50, 2), "BREACH", "2"),
]

# L-3R2 section 4, Public Equity on a book of 120,000,000, band 35-45, watch buffer 1, cap 45 unless stated, and the
# book of 116,000,000,000 with a maximum of 30. (case, value, total, minimum, maximum, cap, status, concentration status,
# upper, lower, concentration)
L3R2 = [
    ("54,000,000.10", "54000000.10", "120000000", "35", "45", "45", "BREACH", "BREACH", "0.1", "0", "0.1"),
    ("41,999,999.90", "41999999.90", "120000000", "35", "45", "45", "BREACH", "OK", "0", "0.1", "0"),
    ("52,799,999.90", "52799999.90", "120000000", "35", "45", "45", "OK", "OK", "0", "0", "0"),
    ("43,200,000.10", "43200000.10", "120000000", "35", "45", "45", "OK", "OK", "0", "0", "0"),
    ("54,000,000.66, maximum 45.0000006, cap 60", "54000000.66", "120000000", "35", "45.0000006", "60", "WATCH", "OK",
     "0", "0", "0"),
    ("54,000,000.0012", "54000000.0012", "120000000", "35", "45", "45", "WATCH", "OK", "0.0012", "0", "0.0012"),
    ("34,800,000,001.16 of 116,000,000,000, maximum 30", "34800000001.16", "116000000000", "20", "30", "45", "WATCH", "OK",
     "1.16", "0", "0"),
]


def run(classes, cap):
    settings, files = book(classes, cap=cap)
    status, body = run_engine(settings, files)
    assert status == 200, body
    return body["run"]


def x_of(run_output: dict, name: str = "X") -> tuple[dict, dict, dict]:
    p = next(p for p in run_output["policy"] if p["asset"] == name)
    c = next(c for c in run_output["concentration"] if c["holder"] == name)
    a = next(a for a in run_output["economicExposure"]["assets"] if a["asset"] == name)
    return p, c, a


def amounts(a: dict) -> tuple[str, str, str]:
    return a["upper"]["amount"], a["lower"]["amount"], a["concentration"]["amount"]


def both(docs: list[dict], tmp_path: Path) -> list[tuple[dict, dict]]:
    texts = [json.dumps(d).encode("utf-8") for d in docs]
    py = [view(validate_bytes(t)) for t in texts]
    js = javascript_views(texts, tmp_path) if NODE else py
    return list(zip(py, js))


def band_book(v: str) -> list:
    return three("X", v, T, "40", "35", "45", cash="5000000000", other="30000000000", other_target="30")


def cap_book(v: str) -> list:
    return three("X", v, T, "50", "40", "60", cash="5000000000", other="30000000000", other_target="30")


ENGINE_CASES = (
    [(f"band, {name}", band_book(v), "50", status, "OK", (up, low, conc)) for name, v, status, up, low, conc in BAND]
    + [(f"cap, {name}", cap_book(v), "50", "OK", cs, ("0", "0", conc)) for name, v, cs, conc in CAP]
    + [(f"L-3R2, {name}", three("X", v, total, "40" if low == "35" else "25", low, high, cash=str(int(total) // 20),
                                other=str(int(total) * 3 // 10), other_target="30"), cap, status, cs, (up, lo, conc))
       for name, v, total, low, high, cap, status, cs, up, lo, conc in L3R2])


@pytest.fixture(scope="module")
def outputs():
    return {name: run(classes, cap) for name, classes, cap, *_ in ENGINE_CASES}


@pytest.mark.parametrize("name, classes, cap, status, concentration, figures", ENGINE_CASES, ids=[c[0] for c in ENGINE_CASES])
def test_the_engine_classifies_and_measures_the_exact_weight(outputs, name, classes, cap, status, concentration, figures):
    p, c, a = x_of(outputs[name])
    assert (p["status"], p["concentrationStatus"], c["status"]) == (status, concentration,
                                                                      "breach" if concentration == "BREACH" else "within")
    assert amounts(a) == figures


def test_both_validators_accept_every_engine_output(outputs, tmp_path):
    views = both(list(outputs.values()), tmp_path)
    for name, (py, js) in zip(outputs, views):
        assert (py["state"], py["codes"]) == ("DATA_QUALITY_CLEARED", []), name
        assert js == py, name


def _mutations(name: str, d: dict) -> list[tuple[str, dict, list[str]]]:
    """For a BREACH, the statuses edited to hide it, each alone, then with current and observed set to the weight
    rounded to six decimals (R3-9); the expected whole list of codes, written by hand from section 8."""
    p, c, _ = x_of(d)
    out = []
    i = d["policy"].index(p)
    j = d["concentration"].index(c)
    rounded = round(p["current"], 6)

    def edited(**changes) -> dict:
        e = copy.deepcopy(d)
        for path, v in changes.items():
            where, key = path.split(".")
            (e["policy"][i] if where == "policy" else e["concentration"][j])[key] = v
        return e

    if p["status"] == "BREACH":
        for to in ("WATCH", "OK"):
            out.append((f"{name}: band status {to}", edited(**{"policy.status": to}), ["C12"]))
            out.append((f"{name}: band status {to}, rounded weight", edited(**{"policy.status": to, "policy.current": rounded,
                                                                                  "concentration.observed": rounded}), ["C12"]))
    if c["status"] == "breach":
        out.append((f"{name}: cap row within", edited(**{"concentration.status": "within"}), ["C10"]))
        out.append((f"{name}: cap status OK", edited(**{"policy.concentrationStatus": "OK"}), ["CONCENTRATION_STATUS"]))
        out.append((f"{name}: cap row within and status OK", edited(**{"concentration.status": "within",
                                                                         "policy.concentrationStatus": "OK"}), ["C10"]))
        out.append((f"{name}: cap row within, rounded weight", edited(**{"concentration.status": "within", "policy.current": rounded,
                                                                           "concentration.observed": rounded}), ["C10"]))
        if p["status"] == "BREACH":
            out.append((f"{name}: band WATCH and cap row within", edited(**{"policy.status": "WATCH",
                                                                              "concentration.status": "within"}), ["C10", "C12"]))
    return out


def test_no_hidden_breach_is_accepted_by_either_validator(outputs, tmp_path):
    cases = [m for name, d in outputs.items() for m in _mutations(name, d)]
    assert len(cases) >= 20                                      # every BREACH above is edited
    views = both([d for _, d, _ in cases], tmp_path)
    for (name, _, expected), (py, js) in zip(cases, views):
        assert (py["state"], py["codes"]) == ("REJECTED", expected), name
        assert js == py, name
