"""Rebuild the two base files of the shared 3.0 cases from contract/examples (synthetic, both cleared).

    python contract/cases/v3/build_bases.py

findings.json  valid_with_findings.json completed with the 3.0.0 fields
limits.json    the two classes of the specification, section 4.3, inside a complete review of 100,000,000 USD
The exposure figures come from cio_agent.exposure, the reference calculation, not from the validators under test.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from v3_support import block_of, cell, upgrade  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"


def write(name: str, d: dict) -> None:
    (HERE / name).write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def limits() -> dict:
    d = json.loads((EXAMPLES / "zero_exceptions.json").read_text(encoding="utf-8"))
    rows = [("Public Equity", 46_000_000.0, 45.0, 30.0, 50.0, "OK", "BREACH"), ("Fixed Income", 30_000_000.0, 30.0, 20.0, 40.0, "OK", "OK"),
            ("Cash", 6_000_000.0, 6.0, 3.0, 10.0, "OK", "OK"), ("Legacy Holdings", 40_000.0, 0.0, 0.0, 1e-300, "BREACH", "OK"),
            ("Credit", 17_960_000.0, 19.0, 10.0, 25.0, "OK", "OK")]
    d["reporting"]["totalMarketValue"] = 100_000_000.0
    d["policy"] = [{"asset": a, "target": t, "current": mv / 1e6, "min": lo, "max": hi, "drift": round(mv / 1e6 - t, 6), "status": s,
                    "concentrationStatus": c, "marketValue": mv} for a, mv, t, lo, hi, s, c in rows]
    d["concentration"] = [{"limit": "Asset-class concentration cap", "rule": "concentration_cap", "observed": p["current"], "limitPct": 45.0,
                           "status": "breach" if p["concentrationStatus"] == "BREACH" else "within", "holder": p["asset"]} for p in d["policy"]]
    d["validationPolicy"]["concentrationCapPct"] = 45.0
    d = upgrade(d, {})
    d["economicExposure"] = block_of(d, {(3, "maximumPct"): {"reason": "INVALID", "error": "TOO_LONG", "lexeme": "1e-300"}})
    for i, record in enumerate((3, 5, 2, 4, 6)):          # the portfolio file has its own order
        d["economicExposure"]["assets"][i]["marketValue"]["pointer"] = cell("portfolio.csv", record, "market_value")
    return d


if __name__ == "__main__":
    write("findings.json", upgrade(json.loads((EXAMPLES / "valid_with_findings.json").read_text(encoding="utf-8"))))
    write("limits.json", limits())
