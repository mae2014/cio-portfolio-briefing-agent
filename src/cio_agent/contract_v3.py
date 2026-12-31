#!/usr/bin/env python3
"""Run-output contract 3.0.0: the Python validator, shipped in the installed package (docs/CONTRACT-3.0-SPEC.md, lot 1).

The browser's twin is frontend/src/contract_v3.js: same stages, same codes, same verdicts. A change here must be made
there, in contract/run_output.v3.schema.json and in contract/cases/v3, in the same commit (spec, group 16).

    python -m cio_agent.contract_v3 output/run_output.json [--report output/validation_report.json] [--inspect]

- 3.0.0 files: the check table of the specification, section 8. All codes of the first failing stage, sorted, no later stage.
- 2.0.0, 2.1.0 and 2.2.0 files: their own rules, unchanged (contract/validate_contract.py), with the listed differences of
  section 9 only. Any other version is UNSUPPORTED_VERSION.
- Exit codes, as in 2.2: 0 DATA_QUALITY_CLEARED, 3 BLOCKED_DATA_QUALITY, 1 REJECTED, 2 UNREADABLE.

Standard library only. Imports nothing from the engine's calculation, loading or export modules. Every amount is an exact
decimal held as an integer and a power of ten; no float takes part in the exposure replay.

C10 and C12 judge the exact weight of each class (O-4, lot 3), as the engine does. The source files are re-read only when
a data folder is given (--data, section 6.5); otherwise sourceCheck is NOT_RUN. A passing result proves neither who wrote
the file nor that its sources are true.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

from cio_agent.resources import asset_path

VERSION = "3.0.0"
VERSIONS_2X = ("2.0.0", "2.1.0", "2.2.0")
UNREADABLE, REJECTED = "UNREADABLE", "REJECTED"
BLOCKED, CLEARED = "BLOCKED_DATA_QUALITY", "DATA_QUALITY_CLEARED"
MAX_DEPTH = 500          # nesting beyond this is UNREADABLE in both validators, instead of a parser's own limit
MAX_LABEL, MAX_CLASSES, MAX_OPERAND, MAX_FIGURE = 200, 10_000, 256, 1_024

# ISO 4217 List One published by SIX on 2026-09-17 (latest amendment then shown: 180), without XXX and XTS.
# Source and check: contract/iso4217.json.
CURRENCIES = frozenset(
    "AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BHD BIF BMD BND BOB BOV BRL BSD BTN BWP BYN BZD CAD CDF CHE CHF CHW "
    "CLF CLP CNY COP COU CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL "
    "HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA "
    "MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD "
    "RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD "
    "USN UYI UYU UYW UZS VED VES VND VUV WST XAD XAF XAG XAU XBA XBB XBC XBD XCD XCG XDR XOF XPD XPF XPT XSU XUA YER ZAR "
    "ZMW ZWG".split())

# ---------- shape of a 3.0.0 file (section 2.7) ----------
# "s" text, "n" number, "m" number of 0 or more, "i" whole number, "b" true or false; "0" after the type: null allowed;
# "?" after the key: may be absent; [x]: array of x. Same notation and same table in contract_v3.js.
SHAPE = {
    "contractVersion": "s",
    "reporting": {"institution?": "s", "period": "s", "asOf": "s", "cutoff": "s", "cutoffLocal?": "s", "committeeDate": "s",
                  "currency": "s", "engineVersion": "s", "runId": "s", "datasetId?": "s", "datasetType?": "s0",
                  "policyVersion": "s0", "sourceVerifiedClaim?": "b", "totalMarketValue": "n", "language?": "s", "place?": "s",
                  "currencyBasis": "s", "currencyList": {"published": "s", "amendment": "s"}},
    "validationPolicy": {"freshnessMaxH": "n", "freshnessSource?": "s", "allocationWatchBufferPp": "n", "liquidityFloor": "n",
                         "concentrationCapPct": "n", "engineChecks?": ["s"]},
    "policy": [{"asset": "s", "target": "n", "current": "n", "min": "n", "max": "n", "drift": "n", "status": "s",
                "concentrationStatus": "s", "marketValue": "m"}],
    "concentration": [{"limit": "s", "rule": "s", "observed": "n", "limitPct": "n", "status": "s", "holder": "s"}],
    "liquidity": [{"period": "s", "inflows": "n", "outflows": "n", "netFlow": "n", "projectedCash": "n", "floor": "n",
                   "status": "s", "note?": "s"}],
    "liquidityOpening": {"asOf": "s", "cash": "n", "floor": "n", "status": "s", "shortfall": "n", "assetClass": "s"},
    "liquidityStress?": [{"name": "s", "description?": "s", "outflowMultiplier": "n", "inflowHaircutPct": "n",
                          "startingCash": "n", "lowestCash": "n", "lowestPeriod": "s", "firstBreach": "s0", "fundingGap": "n",
                          "path": [{"period": "s", "inflows": "n", "outflows": "n", "netFlow": "n", "projectedCash": "n",
                                    "status": "s"}]}],
    "exceptions": [{"id": "s", "title": "s", "category": "s", "severity": "s0", "materiality": "s0", "status": "s", "owner": "s",
                    "rule": "s", "ruleRef": "s", "observed": "s", "permitted": "s", "deviation": "s", "detected": "s",
                    "source": "s", "risk": "s", "action": "s0", "timeline": {"detected": "s", "reviewDue": "s0"},
                    "trail": [{"state": "s", "ts": "s", "note": "s"}], "facts": "facts"}],
    "reviewQueue": [{"id": "s", "item": "s", "nextStep?": "s", "owner": "s", "authority": "s", "due": "s", "rationale?": "s",
                     "linked": "s", "state": "s"}],
    "inputs": [{"file": "s", "kind": "s", "source": "s", "owner": "s", "asOf": "s0", "asOfBasis": "s", "freshness": "s0",
                "classification": "s", "schema": "s", "status": "s", "sha256": "s", "sha256Verified": "b", "completeness?": "s"}],
    "inputsCleared": "b",
    "inputsClearanceCodes": ["s"],
    "manifest": {"fullHash": "s", "inputsHashed": "i", "verified": "i", "generated": "s", "datasetId?": "s", "configSha256?": "s"},
    "runs": [{"id": "s", "status": "s", "engine": "s", "findings": "i", "approval": "s", "briefingHash": "s", "manifest?": "s",
              "artifact?": "s", "started": "s", "errors": "i", "errorDetail?": "s", "period?": "s", "dataset?": "s",
              "reviewItems?": "i"}],
    "artifacts?": {"briefing": "s", "briefingSha256": "s", "audit": "s"},
    "economicExposure": "block",
}
FACTS_COMMON = {"run": "s", "evaluated_by": "s", "input_rows": "s"}
FACTS = {
    "allocation_band": {"weight_pct": "n", "min_pct": "n", "max_pct": "n", "target_pct": "n", "drift_pp": "n"},
    "concentration_cap": {"weight_pct": "n", "cap_pct": "n"},
    "liquidity_floor": {"projected_cash": "n", "floor": "n", "net_flow": "n"},
    "compliance_register": {"category": "s", "source_ref": "s", "materiality_provided": "s"},
    "manager_watchlist": {"asset_class": "s"},
}
FACTS_OPENING = {"opening_cash": "n", "floor": "n", "shortfall": "n"}      # liquidity_floor, on the exception LIQ-OPENING
KEYS_2X = frozenset(("contractVersion", "reporting", "validationPolicy", "policy", "concentration", "liquidity", "exceptions",
                     "reviewQueue", "inputs", "manifest", "runs", "artifacts", "liquidityStress", "liquidityOpening",
                     "economicExposure"))
INPUT_KINDS = {"portfolio.csv": "portfolio", "policy.csv": "policy", "liquidity.csv": "liquidity", "managers.csv": "managers",
               "compliance.csv": "compliance", "meta.json": "meta"}
BASES = ("FILE", "DECLARED", "GENERATED", "NOT_DECLARED")
CURRENCY_BASES = ("SOURCE_COLUMN", "DECLARED")
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
EXC_STATUS = ("OPEN", "INVESTIGATING", "ACKNOWLEDGED", "RESOLVED", "CLOSED")
RUN_STATUS = ("DRAFT_CREATED", "VALIDATED_ONLY", "BLOCKED_DATA_QUALITY")
ALLOC_STATUS = ("OK", "WATCH", "BREACH")
LIQ_STATUS = ("OK", "CONSTRAINT")
# Directive F, point 4: values that the schema refuses and no rule C01-C15 covers are STRUCTURE in a 3.0.0 file.
CATEGORIES = ("Allocation", "Concentration", "Liquidity", "Compliance", "Manager Oversight")
MATERIALITIES = ("HIGH", "MEDIUM", "LOW")                 # or null
REVIEW_STATES = ("PROPOSED",)
INPUT_SCHEMAS = ("VALID", "INVALID")                      # INVALID stays a clearance matter (stage 4), not structure

# ---------- text rules (section 2.2): code points, whole string, ASCII digits, explicit character sets ----------
# Unicode categories Cc and Cf, written out: the two languages, and two versions of one language, carry different tables.
CONTROL = "\\x00-\\x1f\\x7f-\\x9f"
FORMAT = ("\\u00ad\\u0600-\\u0605\\u061c\\u06dd\\u070f\\u0890\\u0891\\u08e2\\u180e\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u2064"
          "\\u2066-\\u206f\\ufeff\\ufff9-\\ufffb\\U000110bd\\U000110cd\\U00013430-\\U0001343f\\U0001bca0-\\U0001bca3"
          "\\U0001d173-\\U0001d17a\\U000e0001\\U000e0020-\\U000e007f")
SPACE = " \\u00a0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000"
LABEL_FAULT = re.compile(f"[{CONTROL}{FORMAT}]|\\A[{SPACE}]|[{SPACE}]\\Z")
CANONICAL = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")
WRITTEN = re.compile(r"([+-]?)([0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?)([0-9]+))?")
COMPLETENESS = re.compile(r"(?:100(?:\.0+)?|[1-9]?[0-9](?:\.[0-9]+)?)%?")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
HEX64 = re.compile(r"[0-9a-f]{64}")
TIMESTAMP = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})[ T]([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?[ \t\n\r\f\v]*(?:UTC|Z)")
HOURS = re.compile(r"([0-9]+(?:\.[0-9]*)?|\.[0-9]+)[ \t\n\r\f\v]*([hd])")

Error = dict[str, str]


def _err(code: str, path: str, message: str) -> Error:
    return {"code": code, "path": path, "message": message}


# ---------- reading (section 2.5) ----------
class Unreadable(ValueError):
    pass


def _whole(text: str) -> float | int:
    """An integer literal is read as the nearest double, like every other number and like the browser."""
    value = float(text)
    return value if math.isinf(value) else int(value)


def _constant(name: str) -> None:
    raise Unreadable(f"{name} is not JSON")


def read(raw: bytes) -> Any:
    """The JSON document of a file, or Unreadable: strict UTF-8 (one byte-order mark allowed), finite numbers only."""
    try:
        data = json.loads(raw.decode("utf-8-sig"), parse_int=_whole, parse_constant=_constant)
    except RecursionError as exc:
        raise Unreadable("nested too deeply") from exc
    except ValueError as exc:
        raise Unreadable(str(exc)) from exc
    stack = [(data, 1)]
    while stack:
        value, depth = stack.pop()
        if isinstance(value, (dict, list)):
            if depth > MAX_DEPTH:
                raise Unreadable("nested too deeply")
            stack.extend((v, depth + 1) for v in (value.values() if isinstance(value, dict) else value))
        elif isinstance(value, float) and not math.isfinite(value):
            raise Unreadable("a number is not finite or overflows a double")
    return data


# ---------- exact decimals: (m, e) is m x 10^e ----------
Dec = tuple[int, int]
ONE: Dec = (1, 0)


def _dec(text: str) -> Dec:
    sign, digits, exp_sign, exp = WRITTEN.fullmatch(text).groups()
    whole, _, part = digits.partition(".")
    value = int((whole + part) or "0")
    return -value if sign == "-" else value, (int(exp) * (-1 if exp_sign == "-" else 1) if exp else 0) - len(part)


def _x(number: float) -> Dec:
    """The decimal a number was written as: its shortest round-trip text (section 6.1)."""
    return _dec(repr(float(number)))


def _align(a: Dec, b: Dec) -> tuple[int, int, int]:
    e = min(a[1], b[1])
    return a[0] * 10 ** (a[1] - e), b[0] * 10 ** (b[1] - e), e


def _add(a: Dec, b: Dec) -> Dec:
    p, q, e = _align(a, b)
    return p + q, e


def _sub(a: Dec, b: Dec) -> Dec:
    p, q, e = _align(a, b)
    return p - q, e


def _mul(a: Dec, b: Dec) -> Dec:
    return a[0] * b[0], a[1] + b[1]


def _cmp(a: Dec, b: Dec) -> int:
    p, q, _ = _align(a, b)
    return (p > q) - (p < q)


def _double(a: Dec) -> float:
    """The nearest double: one correctly rounded conversion. Infinity when it overflows."""
    return float(f"{a[0]}e{a[1]}")


def _canonical(a: Dec) -> str:
    """Canonical text of a value of 0 or more: no exponent, no leading or trailing zero."""
    m, e = a
    if m == 0:
        return "0"
    while e < 0 and m % 10 == 0:
        m, e = m // 10, e + 1
    if e >= 0:
        return str(m * 10 ** e)
    digits = str(m).rjust(1 - e, "0")
    return f"{digits[:e]}.{digits[e:]}"


def _percent_of(total: Dec, pct: Dec) -> Dec:
    m, e = _mul(total, pct)
    return m, e - 2


def _over(a: Dec, b: Dec) -> Dec:
    gap = _sub(a, b)
    return gap if gap[0] > 0 else (0, 0)


# ---------- stage 3: structure ----------
def _has_type(value: Any, kind: str) -> bool:
    if kind.endswith("0"):
        if value is None:
            return True
        kind = kind[:-1]
    if kind == "s":
        return isinstance(value, str)
    if kind == "b":
        return isinstance(value, bool)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return value >= 0 if kind == "m" else float(value).is_integer() if kind == "i" else True


def _walk(spec: Any, value: Any, path: str, errs: list[Error]) -> None:
    if isinstance(spec, list):
        if not isinstance(value, list):
            errs.append(_err("STRUCTURE", path, "expected an array"))
            return
        for i, row in enumerate(value):
            _walk(spec[0], row, f"{path}[{i}]", errs)
    elif isinstance(spec, dict):
        if not isinstance(value, dict):
            errs.append(_err("STRUCTURE", path or "$", "expected an object"))
            return
        known = {key.rstrip("?"): (kind, key.endswith("?")) for key, kind in spec.items()}
        for key, (kind, optional) in known.items():
            at = f"{path}.{key}" if path else key
            if kind in ("facts", "block"):
                continue                                  # checked by _facts and _shape_block
            if key not in value:
                if not optional:
                    errs.append(_err("STRUCTURE", at, "missing"))
            else:
                _walk(kind, value[key], at, errs)
        for key in value:
            if key not in known:
                at = f"{path}.{key}" if path else key
                if at == "validationPolicy.freshnessAppliesTo":
                    errs.append(_err("FRESHNESS_SELECTOR_INVALID", at, "the selector does not exist in contract 3.0"))
                else:
                    errs.append(_err("UNKNOWN_KEY" if path else "UNKNOWN_BLOCK", at, "not defined by contract 3.0"))
    elif not _has_type(value, spec):
        errs.append(_err("STRUCTURE", path, "wrong type or range"))


def _facts(exception: Any, at: str, errs: list[Error]) -> None:
    if not isinstance(exception, dict):
        return
    if "facts" not in exception:
        errs.append(_err("STRUCTURE", f"{at}.facts", "missing"))
        return
    rule, facts = exception.get("rule"), exception["facts"]
    opening = rule == "liquidity_floor" and exception.get("id") == "LIQ-OPENING"
    own = FACTS_OPENING if opening else FACTS.get(rule) if isinstance(rule, str) else None
    if own is None:
        if isinstance(rule, str):
            errs.append(_err("UNKNOWN_KEY", f"{at}.rule", "unknown finding rule"))
        if not isinstance(facts, dict):
            errs.append(_err("STRUCTURE", f"{at}.facts", "expected an object"))
        return
    _walk({**FACTS_COMMON, **own}, facts, f"{at}.facts", errs)


def _label(value: Any, path: str, errs: list[Error]) -> None:
    if isinstance(value, str) and (not value or LABEL_FAULT.search(value)):
        errs.append(_err("TEXT_RULE", path, "empty, or a control, format or outer white-space character"))


def _rows(data: dict, key: str) -> list[tuple[int, dict]]:
    rows = data.get(key)
    return [(i, r) for i, r in enumerate(rows) if isinstance(r, dict)] if isinstance(rows, list) else []


BLOCK_COMMON = {"status": "s", "method": "s", "measure": "s", "additive": "b", "currency": "s"}
BLOCK_KEYS = {
    "CALCULATED": {**BLOCK_COMMON, "portfolioTotal": "x", "concentrationPct": "x", "assets": "x"},
    "NOT_CALCULATED": {**BLOCK_COMMON, "code": "s"},
    "WITHHELD": {**BLOCK_COMMON, "codes": "x"},
}
ASSET_KEYS = {"asset": "s", "marketValue": "x", "minimumPct": "x", "maximumPct": "x", "upper": "x", "lower": "x",
              "concentration": "x", "overlap": "x", "dateBasis": "s"}
ERRORS = ("NEGATIVE", "TOO_LONG", "PERCENT_RANGE", "LIMIT_ORDER")


def _closed(value: Any, keys: dict[str, str], at: str, errs: list[Error]) -> bool:
    """Exactly these keys, texts and booleans typed. Every fault inside the block is EXPOSURE_SHAPE."""
    if not isinstance(value, dict):
        errs.append(_err("EXPOSURE_SHAPE", at, "expected an object"))
        return False
    bad = [k for k in keys if k not in value] + [k for k in value if k not in keys]
    bad += [k for k, kind in keys.items() if k in value and kind != "x" and not _has_type(value[k], kind)]
    errs.extend(_err("EXPOSURE_SHAPE", f"{at}.{k}", "missing, unexpected or wrong type") for k in bad)
    return not bad


def _amount(value: str, limit: int, at: str, errs: list[Error]) -> None:
    if len(value) > limit or not CANONICAL.fullmatch(value):
        errs.append(_err("TEXT_RULE", at, f"not canonical decimal text of at most {limit} characters"))


def _shape_figure(value: Any, at: str, errs: list[Error], total: bool = False) -> None:
    state = value.get("state") if isinstance(value, dict) else None
    if state == "UNAVAILABLE" and not total:
        if _closed(value, {"state": "s", "reason": "s"}, at, errs) and value["reason"] not in ("NOT_EXACT", "INVALID"):
            errs.append(_err("EXPOSURE_SHAPE", f"{at}.reason", "unknown reason"))
        return
    names = ("amount",) if total else ("amount", "limitAmount")
    if not _closed(value, {"state": "s", **dict.fromkeys(names, "s")}, at, errs):
        return
    if state != "AVAILABLE":
        errs.append(_err("EXPOSURE_SHAPE", f"{at}.state", "unknown state"))
        return
    for name in names:
        _amount(value[name], MAX_FIGURE, f"{at}.{name}", errs)


def _shape_operand(value: Any, at: str, errs: list[Error], limit: bool = True) -> None:
    if not isinstance(value, dict):
        errs.append(_err("EXPOSURE_SHAPE", at, "expected an object"))
        return
    reason = value.get("reason") if limit and "text" not in value else None
    if reason == "NOT_EXACT":
        keys = {"reason": "s", "pointer": "x"}
    elif reason == "INVALID":
        keys = {"reason": "s", "error": "s", "pointer": "x", "lexeme" if "lexeme" in value else "lexemeOmitted": "s"}
    else:
        keys = {"text": "s", "pointer": "x"}
    closed = _closed(value, keys, at, errs)
    if closed and "text" in value:
        _amount(value["text"], MAX_OPERAND, f"{at}.text", errs)
    if closed and reason == "INVALID":
        if value["error"] not in ERRORS:
            errs.append(_err("EXPOSURE_SHAPE", f"{at}.error", "unknown error"))
        if value.get("lexemeOmitted", "TOO_LONG") != "TOO_LONG":
            errs.append(_err("EXPOSURE_SHAPE", f"{at}.lexemeOmitted", "must be TOO_LONG"))
        if len(value.get("lexeme", "")) > MAX_OPERAND:
            errs.append(_err("TEXT_RULE", f"{at}.lexeme", f"over {MAX_OPERAND} characters"))
    pointer = value.get("pointer")
    if "pointer" in value:
        setting = isinstance(pointer, dict) and "setting" in pointer
        _closed(pointer, {"setting": "s"} if setting else {"inputFile": "s", "record": "i", "column": "s"}, f"{at}.pointer", errs)


def _shape_block(data: dict, errs: list[Error]) -> None:
    at = "economicExposure"
    if at not in data:
        errs.append(_err("EXPOSURE_MISSING", at, "required in contract 3.0"))
        return
    block = data[at]
    status = block.get("status") if isinstance(block, dict) else None
    if not isinstance(status, str) or status not in BLOCK_KEYS:
        errs.append(_err("EXPOSURE_SHAPE", at, "not an object with a known status"))
        return
    _closed(block, BLOCK_KEYS[status], at, errs)
    for key, value in (("method", "evi-exposure/1"), ("measure", "CAPITAL_EXPOSURE"), ("additive", False)):
        if key in block and (type(block[key]) is not type(value) or block[key] != value):
            errs.append(_err("EXPOSURE_SHAPE", f"{at}.{key}", "wrong constant"))
    if status == "WITHHELD" and "codes" in block:
        if not isinstance(block["codes"], list) or not all(isinstance(c, str) for c in block["codes"]):
            errs.append(_err("EXPOSURE_SHAPE", f"{at}.codes", "expected an array of texts"))
    if status != "CALCULATED":
        return
    if "portfolioTotal" in block:
        _shape_figure(block["portfolioTotal"], f"{at}.portfolioTotal", errs, total=True)
    if "concentrationPct" in block:
        _shape_operand(block["concentrationPct"], f"{at}.concentrationPct", errs)
    if "assets" not in block:
        return
    if not isinstance(block["assets"], list):
        errs.append(_err("EXPOSURE_SHAPE", f"{at}.assets", "expected an array"))
        return
    for i, row in enumerate(block["assets"]):
        here = f"{at}.assets[{i}]"
        _closed(row, ASSET_KEYS, here, errs)
        if not isinstance(row, dict):
            continue
        _label(row.get("asset"), f"{here}.asset", errs)
        for key in ("marketValue", "minimumPct", "maximumPct"):
            if key in row:
                _shape_operand(row[key], f"{here}.{key}", errs, limit=key != "marketValue")
        for key in ("upper", "lower", "concentration"):
            if key in row:
                _shape_figure(row[key], f"{here}.{key}", errs)
        if row.get("overlap") is not None and not isinstance(row["overlap"], bool):
            errs.append(_err("EXPOSURE_SHAPE", f"{here}.overlap", "expected true, false or null"))


def _config_pointer(data: dict) -> bool:
    """True when an operand of the block points to a configuration file (sections 2.7 and 6.2)."""
    block = data.get("economicExposure")
    if not isinstance(block, dict):
        return False
    operands = [block.get("concentrationPct")]
    for _, row in _rows(block, "assets"):
        operands += [row.get(k) for k in ("marketValue", "minimumPct", "maximumPct")]
    pointers = [o.get("pointer") for o in operands if isinstance(o, dict)]
    return any(isinstance(p, dict) and isinstance(p.get("setting"), str) and p["setting"].startswith("config:") for p in pointers)


def _stage_structure(d: dict) -> list[Error]:
    errs: list[Error] = []
    _walk(SHAPE, d, "", errs)
    for i, exception in _rows(d, "exceptions"):
        _facts(exception, f"exceptions[{i}]", errs)
    for key in ("runs", "policy", "liquidity"):           # an empty inputs[] is INPUT_SET
        if d.get(key) == []:
            errs.append(_err("STRUCTURE", key, "at least one entry is required"))
    reporting, manifest = d.get("reporting"), d.get("manifest")
    if isinstance(reporting, dict):
        if isinstance(reporting.get("currencyBasis"), str) and reporting["currencyBasis"] not in CURRENCY_BASES:
            errs.append(_err("STRUCTURE", "reporting.currencyBasis", "unknown value"))
        listed = reporting.get("currencyList")
        if isinstance(listed, dict) and isinstance(listed.get("published"), str) and not DAY.fullmatch(listed["published"]):
            errs.append(_err("TEXT_RULE", "reporting.currencyList.published", "expected YYYY-MM-DD"))
    if isinstance(manifest, dict) and ("configSha256" in manifest) != _config_pointer(d):
        present = "configSha256" in manifest
        errs.append(_err("UNKNOWN_KEY" if present else "STRUCTURE", "manifest.configSha256",
                         "present if and only if a pointer uses config:"))
    for i, e in _rows(d, "exceptions"):
        for key, allowed in (("category", CATEGORIES), ("materiality", MATERIALITIES)):
            if isinstance(e.get(key), str) and e[key] not in allowed:
                errs.append(_err("STRUCTURE", f"exceptions[{i}].{key}", "unknown value"))
        if isinstance(e.get("detected"), str) and not TIMESTAMP.fullmatch(e["detected"]):
            errs.append(_err("STRUCTURE", f"exceptions[{i}].detected", "not a UTC timestamp of the schema's form"))
    for i, r in _rows(d, "reviewQueue"):
        if isinstance(r.get("state"), str) and r["state"] not in REVIEW_STATES:
            errs.append(_err("STRUCTURE", f"reviewQueue[{i}].state", "a review item is only PROPOSED in a run file"))
    artifacts = d.get("artifacts")
    if isinstance(artifacts, dict) and isinstance(artifacts.get("briefingSha256"), str) \
            and not HEX64.fullmatch(artifacts["briefingSha256"]):
        errs.append(_err("STRUCTURE", "artifacts.briefingSha256", "not a lower-case SHA-256"))
    for i, row in _rows(d, "policy"):
        _label(row.get("asset"), f"policy[{i}].asset", errs)
    for i, row in _rows(d, "concentration"):
        _label(row.get("holder"), f"concentration[{i}].holder", errs)
    for i, row in _rows(d, "inputs"):
        if isinstance(row.get("asOfBasis"), str) and row["asOfBasis"] not in BASES:
            errs.append(_err("STRUCTURE", f"inputs[{i}].asOfBasis", "unknown value"))
        if isinstance(row.get("schema"), str) and row["schema"] not in INPUT_SCHEMAS:
            errs.append(_err("STRUCTURE", f"inputs[{i}].schema", "unknown value"))
        if isinstance(row.get("completeness"), str) and not COMPLETENESS.fullmatch(row["completeness"]):
            errs.append(_err("TEXT_RULE", f"inputs[{i}].completeness", "expected a percentage from 0 to 100"))
    _shape_block(d, errs)
    return errs


# ---------- stage 4: inputs ----------
def timestamp(text: Any) -> int | None:
    """Seconds since 1970-01-01 UTC of 'YYYY-MM-DD HH:MM[:SS] UTC' (or T, Z), else None."""
    m = TIMESTAMP.fullmatch(text) if isinstance(text, str) else None
    if m is None:
        return None
    year, month, day, hour, minute, second = (int(g or 0) for g in m.groups())
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    if year < 1 or not 1 <= month <= 12 or hour > 23 or minute > 59 or second > 59:
        return None
    lengths = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    if not 1 <= day <= lengths[month - 1]:
        return None
    before = year - 1
    days = before * 365 + before // 4 - before // 100 + before // 400 + sum(lengths[:month - 1]) + day - 1
    return (days - 719162) * 86400 + hour * 3600 + minute * 60 + second


def check_inputs(d: dict) -> list[dict[str, Any]]:
    """Each input's date, clearance codes and status, recomputed (section 3.4)."""
    limit, cutoff, out = d["validationPolicy"]["freshnessMaxH"], timestamp(d["reporting"]["cutoff"]), []
    for row in d["inputs"]:
        at, age, codes = timestamp(row["asOf"]), None, []
        if row["asOf"] is None:
            fresh = "UNKNOWN"
            codes.append("INPUT_DATE_UNKNOWN")
        elif row["asOfBasis"] == "GENERATED":
            fresh = "EXEMPT"
        elif at > cutoff:
            fresh = "FAIL"
            codes.append("INPUT_DATE_AFTER_CUTOFF")
        else:
            age = (cutoff - at) / 3600
            fresh = "PASS" if age <= limit else "FAIL"
            if fresh == "FAIL":
                codes.append("INPUT_STALE")
        if row["schema"] != "VALID":
            codes.append("INPUT_SCHEMA_INVALID")
        if row["sha256Verified"] is not True:
            codes.append("INPUT_HASH_MISMATCH")
        measured = row.get("completeness")
        partial = measured is not None and not measured.startswith("100")
        if partial:
            codes.append("INPUT_PARTIAL")
        if fresh == "UNKNOWN":
            computed = "UNDATED"
        elif row["schema"] != "VALID" or row["sha256Verified"] is not True or "INPUT_DATE_AFTER_CUTOFF" in codes:
            computed = "INVALID"
        elif fresh == "FAIL":
            computed = "STALE"
        elif partial:
            computed = "PARTIAL"
        else:
            computed = "VERIFIED" if row["status"] == "VERIFIED" else "VALID"
        declared = HOURS.fullmatch(row["freshness"]) if row["freshness"] is not None else None
        hours = float(declared.group(1)) * (24 if declared.group(2) == "d" else 1) if declared else None
        out.append({"file": row["file"], "as_of_basis": row["asOfBasis"], "freshness_status": fresh, "age_h": age,
                    "declared_h": hours, "computed_status": computed, "declared_status": row["status"],
                    "completeness": measured if measured is not None else "NOT_MEASURED", "codes": sorted(codes)})
    return out


def _stage_inputs(d: dict) -> list[Error]:
    errs, inputs, generated = [], d["inputs"], d["manifest"]["generated"]
    if sorted((r["file"], r["kind"]) for r in inputs) != sorted(INPUT_KINDS.items()):
        errs.append(_err("INPUT_SET", "inputs", "exactly one entry for each of the six files, with its kind"))
    for i, row in enumerate(inputs):
        at, basis, dated = f"inputs[{i}]", row["asOfBasis"], row["asOf"] is not None
        if (basis == "FILE" and row["file"] != "portfolio.csv") or (
                basis == "GENERATED" and (row["file"], row["kind"]) != ("meta.json", "meta")):
            errs.append(_err("BASIS_NOT_ALLOWED", f"{at}.asOfBasis", f"{basis} is not allowed on this file"))
        if dated == (basis == "NOT_DECLARED"):
            errs.append(_err("BASIS_NOT_ALLOWED", f"{at}.asOf", "null if and only if NOT_DECLARED"))
        if (row["freshness"] is None) != (basis in ("NOT_DECLARED", "GENERATED")):
            errs.append(_err("BASIS_NOT_ALLOWED", f"{at}.freshness", "null if and only if NOT_DECLARED or GENERATED"))
        if basis == "GENERATED" and dated and row["asOf"] != generated:
            errs.append(_err("BASIS_NOT_ALLOWED", f"{at}.asOf", "GENERATED carries manifest.generated"))
        if dated and timestamp(row["asOf"]) is None:
            errs.append(_err("C08", f"{at}.asOf", "not a readable UTC timestamp"))
    for at, value in [("reporting.cutoff", d["reporting"]["cutoff"]), ("manifest.generated", generated),
                      *((f"runs[{i}].started", r["started"]) for i, r in enumerate(d["runs"]))]:
        if timestamp(value) is None:
            errs.append(_err("C08", at, "not a readable UTC timestamp"))
    if errs:
        return errs
    codes = clearance(check_inputs(d))
    if d["inputsClearanceCodes"] != codes:
        errs.append(_err("CLEARANCE_MISMATCH", "inputsClearanceCodes", f"recomputed: {codes}"))
    if d["inputsCleared"] != (not codes):
        errs.append(_err("CLEARANCE_MISMATCH", "inputsCleared", f"recomputed: {not codes}"))
    return errs


def clearance(checks: list[dict[str, Any]]) -> list[str]:
    return sorted({code for c in checks for code in c["codes"]})


# ---------- stage 5: the 2.2 rules, C01 to C15 except C08 ----------
def _dupes(values: list[str]) -> list[str]:
    seen: set[str] = set()
    return sorted({v for v in values if v in seen or seen.add(v)})


def _sum(values: list[float]) -> float:
    """Left to right in doubles, as the browser does (Python's sum() compensates since 3.12)."""
    total = 0.0
    for v in values:
        total += v
    return total


def total_of(d: dict) -> Dec:
    total: Dec = (0, 0)
    for p in d["policy"]:
        total = _add(total, _x(p["marketValue"]))
    return total


MARGIN: Dec = (1, -9)   # the engine's comparison margin, 1e-9 percentage point (section 2.8, O-4)


def _above(p: dict, total: Dec, threshold: Dec) -> int:
    """The sign of (exact weight of the class - threshold), exactly: 100 x value against threshold x total (O-4)."""
    return _cmp(_mul((100, 0), _x(p["marketValue"])), _mul(threshold, total))


def _band(p: dict, buffer: float, total: Dec) -> str:
    """The allocation status on the exact weight (section 2.8, O-4): the limits and the buffer are the decimals of their
    shortest texts, the margin is 1e-9 point exactly; thresholds, buffer and margin are those of 2.2."""
    lo, hi, buf = _x(p["min"]), _x(p["max"]), _x(buffer)
    if _above(p, total, _sub(lo, MARGIN)) < 0 or _above(p, total, _add(hi, MARGIN)) > 0:
        return "BREACH"
    if _above(p, total, _add(_add(lo, buf), MARGIN)) <= 0 or _above(p, total, _sub(_sub(hi, buf), MARGIN)) >= 0:
        return "WATCH"
    return "OK"


def _liquidity(d: dict, err) -> None:
    rows, floor = d["liquidity"], d["validationPolicy"]["liquidityFloor"]
    periods = [r["period"] for r in rows]
    if periods != sorted(periods):
        err("C07", "liquidity", "periods are not in ascending order")
    cash = _x(d["liquidityOpening"]["cash"])
    for i, r in enumerate(rows):
        at = f"liquidity[{i}]"
        if r["floor"] != floor or not r["floor"] > 0:
            err("C07", f"{at}.floor", "must be the policy floor, above 0")
        net = _sub(_x(r["inflows"]), _x(r["outflows"]))
        cash = _add(cash, net)
        if _double(net) != r["netFlow"]:
            err("C07", f"{at}.netFlow", "not inflows minus outflows")
        if _double(cash) != r["projectedCash"]:
            err("C07", f"{at}.projectedCash", "not the cumulative cash")
        if r["status"] not in LIQ_STATUS or (r["status"] == "CONSTRAINT") != (_cmp(cash, _x(r["floor"])) < 0):
            err("C07", f"{at}.status", "contradicts the cash and the floor")


def _stress(d: dict, err) -> None:
    base, opening, scenarios = d["liquidity"], d["liquidityOpening"], d.get("liquidityStress", [])
    floor = _x(d["validationPolicy"]["liquidityFloor"])
    for name in _dupes([s["name"] for s in scenarios]):
        err("C14", "liquidityStress", f"duplicate scenario {name}")
    for i, s in enumerate(scenarios):
        at = f"liquidityStress[{i}]"
        if not (0 <= s["outflowMultiplier"] <= 10 and 0 <= s["inflowHaircutPct"] <= 100):
            err("C14", at, "factors out of range")
        if s["startingCash"] != opening["cash"]:
            err("C14", f"{at}.startingCash", "not the opening cash")
        if [p["period"] for p in s["path"]] != [b["period"] for b in base]:
            err("C14", f"{at}.path", "periods differ from the base forecast")
            continue
        cut = _x(s["inflowHaircutPct"])
        keep, times, cash = _sub(ONE, (cut[0], cut[1] - 2)), _x(s["outflowMultiplier"]), _x(opening["cash"])
        low, low_period = cash, opening["asOf"]
        breach = opening["asOf"] if _cmp(cash, floor) < 0 else None
        for j, (p, b) in enumerate(zip(s["path"], base)):
            inflows, outflows = _mul(_x(b["inflows"]), keep), _mul(_x(b["outflows"]), times)
            net = _sub(inflows, outflows)
            cash = _add(cash, net)
            below = _cmp(cash, floor) < 0
            if (_double(inflows), _double(outflows), _double(net), _double(cash)) != (
                    p["inflows"], p["outflows"], p["netFlow"], p["projectedCash"]):
                err("C14", f"{at}.path[{j}]", "not the base flows scaled by the scenario and carried forward")
            if p["status"] != ("CONSTRAINT" if below else "OK"):
                err("C14", f"{at}.path[{j}].status", "contradicts the cash and the floor")
            if below and breach is None:
                breach = p["period"]
            order = _cmp(cash, low)
            if order < 0 or (order == 0 and p["period"] < low_period):
                low, low_period = cash, p["period"]
        if s["lowestCash"] != _double(low) or s["lowestPeriod"] != low_period:
            err("C14", f"{at}.lowestCash", "not the lowest point of the path")
        if s["firstBreach"] != breach:
            err("C14", f"{at}.firstBreach", "not the first period below the floor")
        if s["fundingGap"] != _double(_over(floor, low)):
            err("C14", f"{at}.fundingGap", "not the floor minus the lowest cash")


def _opening(d: dict, err) -> None:
    o, base, floor = d["liquidityOpening"], d["liquidity"], d["validationPolicy"]["liquidityFloor"]
    at, local = "liquidityOpening", d["reporting"].get("cutoffLocal")
    if not DAY.fullmatch(o["asOf"]) or (local is not None and o["asOf"] != local[:10]):
        err("C15", f"{at}.asOf", "not the date of the data cutoff")
    if o["floor"] != floor:
        err("C15", f"{at}.floor", "not the policy floor")
    sleeve = next((p for p in d["policy"] if p["asset"] == o["assetClass"]), None)
    if sleeve is None or sleeve["marketValue"] != o["cash"]:
        err("C15", f"{at}.cash", "not the market value of the cash sleeve")
    first = _add(_x(o["cash"]), _sub(_x(base[0]["inflows"]), _x(base[0]["outflows"])))
    if _double(first) != base[0]["projectedCash"]:
        err("C15", f"{at}.cash", "not the start of the liquidity forecast")
    if o["status"] not in LIQ_STATUS or (o["status"] == "CONSTRAINT") != (o["cash"] < o["floor"]):
        err("C15", f"{at}.status", "contradicts the cash and the floor")
    gap = _double(_sub(_x(o["floor"]), _x(o["cash"]))) if o["status"] == "CONSTRAINT" else 0.0
    if o["shortfall"] != gap or o["shortfall"] < 0:
        err("C15", f"{at}.shortfall", "not the floor minus the cash when below it, else 0")


def _stage_rules(d: dict) -> list[Error]:
    errs: list[Error] = []

    def err(code: str, path: str, message: str) -> None:
        errs.append(_err(code, path, message))

    policy, run_id = d["policy"], d["reporting"]["runId"]
    for block, field in (("exceptions", "id"), ("reviewQueue", "id"), ("runs", "id"), ("inputs", "file"), ("policy", "asset")):
        for value in _dupes([r[field] for r in d[block]]):
            err("C01", block, f"duplicate {value}")
    known = {e["id"] for e in d["exceptions"]}
    for i, r in enumerate(d["reviewQueue"]):
        if r["linked"] not in known:
            err("C02", f"reviewQueue[{i}].linked", "links to an unknown exception")
    for i, e in enumerate(d["exceptions"]):
        if e["facts"]["run"] != run_id:
            err("C03", f"exceptions[{i}].facts.run", "not the reported run")
        if e["severity"] is not None and e["severity"] not in SEVERITIES:
            err("C09", f"exceptions[{i}].severity", "unknown value")
        if e["status"] not in EXC_STATUS:
            err("C09", f"exceptions[{i}].status", "unknown value")
    run = next((r for r in d["runs"] if r["id"] == run_id), None)
    if run is None or run["status"] != "DRAFT_CREATED" or run["approval"] != "DRAFT_UNAPPROVED":
        err("C04", "runs", "the reported run is missing, not a created draft, or approved")
    for i, r in enumerate(d["runs"]):
        if r["status"] not in RUN_STATUS:
            err("C09", f"runs[{i}].status", "unknown value")
    tolerance = 0.05 * len(policy) + 1e-9
    if abs(_sum([p["current"] for p in policy]) - 100) > tolerance:
        err("C06", "policy", "current weights do not sum to 100%")
    if abs(_sum([p["target"] for p in policy]) - 100) > tolerance:
        err("C11", "policy", "targets do not sum to 100%")
    # A weight is undefined for a book of zero, a duplicate class or a holder that is not a class (section 2.8, R3-1):
    # C01, EXPOSURE_TOTAL or WEIGHT_MISMATCH reports that fault, and the comparison is not made here.
    names = [p["asset"] for p in policy]
    twice = set(_dupes(names))
    # Under O-4 the weight is exact: a duplicate class enters the total twice, and a total of zero or beyond a double is no
    # usable total (EXPOSURE_TOTAL), so in each case every weight is undefined.
    usable = total_of(d)[0] != 0 and not math.isinf(_double(total_of(d)))
    weighed = set(names) if usable and not twice else set()
    buffer, total = d["validationPolicy"]["allocationWatchBufferPp"], total_of(d)
    by_class = {p["asset"]: p for p in policy}
    for i, p in enumerate(policy):
        if not (0 <= p["min"] <= p["target"] <= p["max"] <= 100 and 0 <= p["current"] <= 100):
            err("C05", f"policy[{i}]", "limits not in order, or a weight outside 0 to 100")
        if p["status"] not in ALLOC_STATUS:
            err("C09", f"policy[{i}].status", "unknown value")
        if p["status"] not in ALLOC_STATUS or (p["asset"] in weighed and p["status"] != _band(p, buffer, total)):
            err("C12", f"policy[{i}].status", "contradicts the band and the watch buffer")
        if abs(p["current"] - p["target"] - p["drift"]) > 1e-6:
            err("C12", f"policy[{i}].drift", "not current minus target")
    for i, c in enumerate(d["concentration"]):
        if c["status"] not in ("within", "breach") or (
                c["holder"] in weighed and
                (_above(by_class[c["holder"]], total, _add(_x(c["limitPct"]), MARGIN)) > 0) != (c["status"] == "breach")):
            err("C10", f"concentration[{i}].status", "contradicts the weight and the cap")
    m = d["manifest"]
    hashes = [("manifest.fullHash", m["fullHash"])] + [(f"inputs[{i}].sha256", r["sha256"]) for i, r in enumerate(d["inputs"])]
    if "configSha256" in m:
        hashes.append(("manifest.configSha256", m["configSha256"]))
    for at, value in hashes:
        if not HEX64.fullmatch(value):
            err("C13", at, "not a SHA-256")
    if m["inputsHashed"] != len(d["inputs"]) or m["verified"] > m["inputsHashed"]:
        err("C13", "manifest", "counts disagree with the inputs")
    _liquidity(d, err)
    _stress(d, err)
    _opening(d, err)
    return errs


# ---------- stages 6 and 7: total and money ----------
def _stage_total(d: dict) -> list[Error]:
    total = total_of(d)
    nearest = _double(total)
    if total[0] == 0 or math.isinf(nearest) or d["reporting"]["totalMarketValue"] != nearest:
        return [_err("EXPOSURE_TOTAL", "reporting.totalMarketValue", "not the nearest double of the exact sum, or no usable total")]
    return []


def exposure_state(d: dict, codes: list[str]) -> dict[str, Any]:
    """The state the block must have, by precedence (section 4.1)."""
    if codes:
        return {"status": "WITHHELD", "codes": codes}
    if any(len(p["asset"]) > MAX_LABEL for p in d["policy"]):
        return {"status": "NOT_CALCULATED", "code": "LABEL_TOO_LONG"}
    if len(d["policy"]) > MAX_CLASSES:
        return {"status": "NOT_CALCULATED", "code": "TOO_MANY_CLASSES"}
    if any(len(_canonical(_x(p["marketValue"]))) > MAX_OPERAND for p in d["policy"]):
        return {"status": "NOT_CALCULATED", "code": "VALUE_TOO_LONG"}
    return {"status": "CALCULATED"}


def _stage_money(d: dict) -> list[Error]:
    errs, total, cap = [], total_of(d), d["validationPolicy"]["concentrationCapPct"]
    allowed = _mul((501, -9), total)                      # 5e-7 + 1e-9 percentage point, times the total
    rows = {c["holder"]: c for c in d["concentration"]}
    if sorted(c["holder"] for c in d["concentration"]) != sorted(p["asset"] for p in d["policy"]):
        errs.append(_err("WEIGHT_MISMATCH", "concentration", "not exactly one row per asset class"))
    for i, c in enumerate(d["concentration"]):
        if c["limitPct"] != cap:
            errs.append(_err("WEIGHT_MISMATCH", f"concentration[{i}].limitPct", "not the concentration cap"))
    for i, p in enumerate(d["policy"]):
        value = _x(p["marketValue"])
        gap = _sub(_mul(_x(p["current"]), total), (value[0], value[1] + 2))
        if _cmp((abs(gap[0]), gap[1]), allowed) > 0:
            errs.append(_err("WEIGHT_MISMATCH", f"policy[{i}].current", "not the weight given by the market values"))
        row = rows.get(p["asset"])
        if row is not None and row["observed"] != p["current"]:
            errs.append(_err("WEIGHT_MISMATCH", f"policy[{i}].asset", "concentration[].observed differs from current"))
        if p["concentrationStatus"] not in ("OK", "BREACH") or (
                row is not None and (p["concentrationStatus"] == "BREACH") != (row["status"] == "breach")):
            errs.append(_err("CONCENTRATION_STATUS", f"policy[{i}].concentrationStatus", "contradicts the concentration row"))
    block, currency = d["economicExposure"], d["reporting"]["currency"]
    if currency not in CURRENCIES or block["currency"] != currency:
        errs.append(_err("CURRENCY", "reporting.currency", "outside the pinned ISO 4217 list, or not the block's currency"))
    expected = exposure_state(d, clearance(check_inputs(d)))
    if {k: block[k] for k in ("status", "code", "codes") if k in block} != expected:
        errs.append(_err("EXPOSURE_STATUS", "economicExposure.status", f"recomputed: {expected}"))
    return errs


# ---------- stage 8: the block ----------
def _stage_classes(d: dict) -> list[Error]:
    if [a["asset"] for a in d["economicExposure"]["assets"]] != [p["asset"] for p in d["policy"]]:
        return [_err("EXPOSURE_CLASSES", "economicExposure.assets", "not the classes of policy[], in the same order")]
    return []


def reading_error(text: str) -> str | None:
    """Why a written limit cannot be used (section 4.2), or None. ``text`` has the written form and at most 256 characters."""
    sign, digits, _, exponent = WRITTEN.fullmatch(text).groups()
    nonzero = digits.strip("0.") != ""
    if sign == "-" and nonzero:
        return "NEGATIVE"
    if exponent and (len(exponent.lstrip("0")) > 4 or int(exponent) > MAX_OPERAND):
        return "TOO_LONG"
    value = _dec(text)
    if len(_canonical(value)) > MAX_OPERAND:
        return "TOO_LONG"
    return "PERCENT_RANGE" if _cmp(value, (100, 0)) > 0 else None


def _limits(d: dict) -> list[tuple[str, dict, float, str]]:
    """Every limit operand: its path, the operand, the number of the file, and its name in a warning."""
    block = d["economicExposure"]
    out = [("economicExposure.concentrationPct", block["concentrationPct"], d["validationPolicy"]["concentrationCapPct"],
            "concentrationPct")]
    for i, (a, p) in enumerate(zip(block["assets"], d["policy"])):
        out.append((f"economicExposure.assets[{i}].minimumPct", a["minimumPct"], p["min"], f"{a['asset']}: minimumPct"))
        out.append((f"economicExposure.assets[{i}].maximumPct", a["maximumPct"], p["max"], f"{a['asset']}: maximumPct"))
    return out


def _stage_operands(d: dict) -> list[Error]:
    errs, block, n = [], d["economicExposure"], len(d["policy"])
    settings = ({"setting": "settings:max_asset_class_concentration_pct"},
                {"setting": "config:monitoring.max_asset_class_concentration_pct"})
    if block["concentrationPct"]["pointer"] not in settings:
        errs.append(_err("POINTER", "economicExposure.concentrationPct.pointer", "not one of the two settings"))
    basis = {r["file"]: r["asOfBasis"] for r in d["inputs"]}
    weakest = "DECLARED" if "DECLARED" in (basis["portfolio.csv"], basis["policy.csv"]) else "FILE"
    used: dict[str, list[Any]] = {"portfolio.csv": [], "policy.csv": []}
    for i, (a, p) in enumerate(zip(block["assets"], d["policy"])):
        at, records = f"economicExposure.assets[{i}]", []
        for key, name, column in (("marketValue", "portfolio.csv", "market_value"), ("minimumPct", "policy.csv", "min_pct"),
                                  ("maximumPct", "policy.csv", "max_pct")):
            pointer = a[key]["pointer"]
            if (pointer.get("inputFile"), pointer.get("column")) != (name, column):
                errs.append(_err("POINTER", f"{at}.{key}.pointer", f"not {name}, {column}"))
            records.append(pointer.get("record"))
        used["portfolio.csv"].append(records[0])
        used["policy.csv"].append(records[1])
        if records[1] != records[2]:
            errs.append(_err("POINTER", at, "the two limits are not on the same record"))
        if a["dateBasis"] != weakest:
            errs.append(_err("DATE_BASIS", f"{at}.dateBasis", f"recomputed: {weakest}"))
        # Directive F, point 3: the exact canonical writing of the number, not merely a text with the same double; a
        # hidden decimal (30000000.000000001 for 30000000) would otherwise pass while every amount uses 30,000,000.
        if a["marketValue"]["text"] != _canonical(_x(p["marketValue"])):
            errs.append(_err("CROSS_CHECK", f"{at}.marketValue", "the text is not the canonical writing of the number of the file"))
        low, high = a["minimumPct"], a["maximumPct"]
        if "text" in low and "text" in high and _cmp(_dec(low["text"]), _dec(high["text"])) > 0:
            errs.append(_err("LIMIT_ORDER", at, "the exact minimum is above the exact maximum"))
        if "LIMIT_ORDER" in (low.get("error"), high.get("error")):
            lexemes = [o.get("lexeme") if o.get("error") == "LIMIT_ORDER" else None for o in (low, high)]
            justified = all(t is not None and WRITTEN.fullmatch(t) and reading_error(t) is None for t in lexemes) \
                and _cmp(_dec(lexemes[0]), _dec(lexemes[1])) > 0
            if not justified:
                errs.append(_err("REFUSAL_UNJUSTIFIED", at, "LIMIT_ORDER needs both lexemes, the minimum above the maximum"))
    for name, records in used.items():
        if sorted((r for r in records if r is not None)) != list(range(2, n + 2)):
            errs.append(_err("POINTER", "economicExposure.assets", f"records of {name} are not exactly 2 to {n + 1}"))
    for at, operand, number, _ in _limits(d):
        if "text" in operand:
            # A text above 100 whose double is 100 must be INVALID (PERCENT_RANGE); given as text it is refused here.
            if float(operand["text"]) != number or reading_error(operand["text"]) is not None:
                errs.append(_err("CROSS_CHECK", at, "the text is not a usable writing of the number of the file"))
        elif operand["reason"] == "INVALID":
            lexeme, error = operand.get("lexeme"), operand["error"]
            if lexeme is None:
                if error != "TOO_LONG":
                    errs.append(_err("REFUSAL_UNJUSTIFIED", at, "an omitted lexeme can only be TOO_LONG"))
                continue
            if not WRITTEN.fullmatch(lexeme):
                errs.append(_err("CROSS_CHECK", at, "the lexeme is not a written number"))
                continue
            if float(lexeme) != number:
                errs.append(_err("CROSS_CHECK", at, "the lexeme is not the number of the file"))
            if error != "LIMIT_ORDER" and reading_error(lexeme) != error:
                errs.append(_err("REFUSAL_UNJUSTIFIED", at, "the lexeme does not give the stated error"))
            if error == "LIMIT_ORDER" and at.endswith("concentrationPct"):
                errs.append(_err("REFUSAL_UNJUSTIFIED", at, "the cap has no order"))
    return errs


def _stage_replay(d: dict) -> list[Error]:
    errs, block, total = [], d["economicExposure"], total_of(d)
    if block["portfolioTotal"]["amount"] != _canonical(total):
        errs.append(_err("EXPOSURE_TOTAL", "economicExposure.portfolioTotal", f"recomputed: {_canonical(total)}"))
    for i, (a, p) in enumerate(zip(block["assets"], d["policy"])):
        held, amounts = _x(p["marketValue"]), {}
        for key, operand, above in (("upper", a["maximumPct"], True), ("lower", a["minimumPct"], False),
                                    ("concentration", block["concentrationPct"], True)):
            at, figure = f"economicExposure.assets[{i}].{key}", a[key]
            if "text" not in operand:
                if figure["state"] != "UNAVAILABLE" or figure["reason"] != operand["reason"]:
                    errs.append(_err("EXPOSURE_ABSENT", at, "must be UNAVAILABLE with the reason of its limit"))
                continue
            limit = _percent_of(total, _dec(operand["text"]))
            amounts[key] = _over(held, limit) if above else _over(limit, held)
            if figure["state"] != "AVAILABLE":
                errs.append(_err("EXPOSURE_ABSENT", at, "UNAVAILABLE although its limit is known"))
            elif (figure["amount"], figure["limitAmount"]) != (_canonical(amounts[key]), _canonical(limit)):
                errs.append(_err("EXPOSURE_AMOUNT", at, f"recomputed: {_canonical(amounts[key])}, limit {_canonical(limit)}"))
        both = "upper" in amounts and "concentration" in amounts
        if a["overlap"] is not (bool(amounts["upper"][0] and amounts["concentration"][0]) if both else None):
            errs.append(_err("EXPOSURE_OVERLAP", f"economicExposure.assets[{i}].overlap", "differs from the replay"))
    return errs


# ---------- warnings ----------
def _warnings(d: dict, checks: list[dict[str, Any]]) -> list[Error]:
    out: list[Error] = []

    def found(category: str, text: str) -> bool:
        return any(e["category"] == category and text in e["title"] for e in d["exceptions"])

    out += [_err("W01", f"policy[{i}]", f"{p['asset']} breaches its band with no exception")
            for i, p in enumerate(d["policy"]) if p["status"] == "BREACH" and not found("Allocation", p["asset"])]
    out += [_err("W02", f"liquidity[{i}]", f"{r['period']} constraint with no exception")
            for i, r in enumerate(d["liquidity"]) if r["status"] == "CONSTRAINT" and not found("Liquidity", r["period"])]
    o = d["liquidityOpening"]
    if o["status"] == "CONSTRAINT" and not found("Liquidity", o["asOf"]):
        out.append(_err("W02", "liquidityOpening", f"opening {o['asOf']} constraint with no exception"))
    for i, c in enumerate(checks):
        if c["age_h"] is not None and (c["declared_h"] is None or abs(c["declared_h"] - c["age_h"]) > 1):
            out.append(_err("W03", f"inputs[{i}].freshness", f"{c['file']}: declared age differs from the computed age"))
        if c["computed_status"] != c["declared_status"]:
            out.append(_err("W04", f"inputs[{i}].status", f"{c['file']}: declared {c['declared_status']}, computed {c['computed_status']}"))
    out += [_err("W05", f"concentration[{i}]", f"{c['holder']} above cap with no exception")
            for i, c in enumerate(d["concentration"]) if c["status"] == "breach" and not found("Concentration", c["holder"])]
    run = next(r for r in d["runs"] if r["id"] == d["reporting"]["runId"])
    if run["findings"] != len(d["exceptions"]):
        out.append(_err("W06", "runs", "the findings count differs from the exceptions"))
    if d["economicExposure"]["status"] == "CALCULATED":
        out += [_err("W10", at, f"{name}: the reason for the missing limit cannot be checked from the file")
                for at, operand, _, name in _limits(d) if "text" not in operand and "lexeme" not in operand]
    return out


# ---------- verdict ----------
STAGES = (("3", _stage_structure), ("4", _stage_inputs), ("5", _stage_rules), ("6", _stage_total), ("7", _stage_money))
BLOCK_STAGES = (("8a", _stage_classes), ("8b", _stage_operands), ("8c", _stage_replay))


def _report(state: str, file_version: Any, **more: Any) -> dict[str, Any]:
    return {"contract_version": VERSION, "file_version": file_version, "state": state, "contract_accepted": state in (BLOCKED, CLEARED),
            "data_quality_cleared": state == CLEARED, "stage": None, "codes": [], "errors": [], "warning_codes": [],
            "warnings": [], "failing_inputs": [], "inputs": [], "sourceCheck": "NOT_RUN", **more}


def _refused(state: str, stage: str, errs: list[Error], file_version: Any = None) -> dict[str, Any]:
    return _report(state, file_version, stage=stage, errors=errs, codes=sorted({e["code"] for e in errs}))


# ---------- stage 9: the source files, re-read (section 6.5; Python only, when a data folder is given) ----------
PLAIN = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def _records(raw: bytes) -> tuple[list[str], list[list[str]]] | None:
    """Header and data records as the engine's loader counts them: header = record 1; empty and white-space-only lines
    are not counted; every cell trimmed; one leading byte order mark is read as absent, a second one is kept (section
    17.2), so the header no longer names the column. None when the bytes are not UTF-8 CSV."""
    import csv
    import io
    try:
        text = raw.decode("utf-8")
        text = text[1:] if text.startswith("\ufeff") else text   # one leading mark, as the loader reads it (A2, 17.2)
        rows = [r for r in csv.reader(io.StringIO(text, newline=""))
                if r and not (len(r) == 1 and not r[0].strip())]
    except (UnicodeDecodeError, csv.Error):
        return None
    return (rows[0], [[c.strip() for c in r] for r in rows[1:]]) if rows else None


def _cell(table: tuple[list[str], list[list[str]]], record: int, column: str) -> str | None:
    header, rows = table
    if column not in header or not 2 <= record <= len(rows) + 1:
        return None
    row = rows[record - 2]
    at = header.index(column)
    return row[at] if at < len(row) else None


def _same_operand(cell: str | None, operand: dict, amount: bool) -> bool:
    """The cell, read with the loader's rule for its kind (an amount in plain decimals, a limit as written), agrees with
    the operand. A NOT_EXACT limit has no text to compare; its record and asset name are still checked."""
    if cell is None:
        return False
    if "text" in operand:
        form = PLAIN if amount else WRITTEN
        return bool(form.fullmatch(cell)) and _canonical(_dec(cell)) == operand["text"]
    if operand.get("reason") == "INVALID":
        return cell == operand["lexeme"] if "lexeme" in operand else len(cell) > MAX_OPERAND
    return True


def source_check(d: dict, folder: Path) -> str:
    """MATCH, or MISMATCH, or NOT_RUN for a block without operands whose files are present with their hashes (6.5)."""
    try:
        present = {r["file"]: (folder / r["file"]).read_bytes() for r in d["inputs"]}
    except OSError:
        return "MISMATCH"
    if len(present) != len(INPUT_KINDS) or any(hashlib.sha256(present[r["file"]]).hexdigest() != r["sha256"] for r in d["inputs"]):
        return "MISMATCH"
    block = d["economicExposure"]
    if block["status"] != "CALCULATED":
        return "NOT_RUN"
    tables = {name: _records(present[name]) for name in ("portfolio.csv", "policy.csv")}
    if None in tables.values() or any(len(t[1]) != len(block["assets"]) for t in tables.values()):
        return "MISMATCH"          # a data record left without a pointer, or a file that cannot be read
    for a in block["assets"]:
        for key, amount in (("marketValue", True), ("minimumPct", False), ("maximumPct", False)):
            pointer = a[key]["pointer"]
            table = tables[pointer["inputFile"]]
            if _cell(table, pointer["record"], "asset_class") != a["asset"]:
                return "MISMATCH"
            if not _same_operand(_cell(table, pointer["record"], pointer["column"]), a[key], amount):
                return "MISMATCH"
    return "MATCH"


def _validate_3(d: dict, folder: Path | None = None) -> dict[str, Any]:
    report = _validate_3_file(d)
    if folder is None or report["state"] not in (BLOCKED, CLEARED):
        return report
    checked = source_check(d, folder)
    if checked == "MISMATCH":
        return {**_refused(REJECTED, "9", [_err("SOURCE_MISMATCH", "inputs", "the data folder does not hold the files, hashes "
                                                 "and cells this file points to")], VERSION), "sourceCheck": "MISMATCH"}
    return {**report, "sourceCheck": checked}


def _validate_3_file(d: dict) -> dict[str, Any]:
    for stage, check in STAGES:
        errs = check(d)
        if errs:
            return _refused(REJECTED, stage, errs, VERSION)
    if d["economicExposure"]["status"] == "CALCULATED":
        for stage, check in BLOCK_STAGES:
            errs = check(d)
            if errs:
                return _refused(REJECTED, stage, errs, VERSION)
    checks = check_inputs(d)
    failing = [c["file"] for c in checks if c["codes"]]
    warnings = _warnings(d, checks)
    notes = ["Structural and consistency validation only: who wrote the file, and the source files themselves, are not checked."]
    if any(c["freshness_status"] == "EXEMPT" for c in checks):
        notes.append("meta.json is marked GENERATED by the file; this check cannot prove who wrote it.")
    return _report(BLOCKED if failing else CLEARED, VERSION, warnings=warnings, warning_codes=sorted({w["code"] for w in warnings}),
                   failing_inputs=failing, inputs=checks, freshness_max_h=d["validationPolicy"]["freshnessMaxH"], notes=notes)


@lru_cache(maxsize=1)
def rules_2x():
    """The 2.2 validator, unchanged: contract/validate_contract.py, also shipped in the installed package."""
    spec = importlib.util.spec_from_file_location("cio_agent_contract_2x", asset_path("contract/validate_contract.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _required_listed(d: dict) -> int:
    """How many of the six required files the input list names, as the browser counts them (requiredListed). The 2.2
    helper hashes each file name and stops on an object or a list there (directive F, point 1); this one compares."""
    inputs = d.get("inputs")
    rows = inputs if isinstance(inputs, list) else []
    return sum(1 for f in INPUT_KINDS if any(isinstance(i, dict) and i.get("file") == f for i in rows))


def _validate_2(d: dict, version: str) -> dict[str, Any]:
    if "economicExposure" in d:
        return _refused(REJECTED, "3", [_err("EXPOSURE_SHAPE", "economicExposure", "no 2.x engine writes this block")], version)
    old = rules_2x()
    try:
        report = old.validate(d)
    except Exception as exc:  # the 2.2 rules assume more structure than they check; here a file never crashes the reader
        return _refused(REJECTED, "3", [_err("STRUCTURE", "$", f"the 2.x checks could not run: {type(exc).__name__}")], version)
    errors = [_err(e.get("code", "STRUCTURE"), e["path"], e["message"]) for e in report["structure_errors"]]
    errors += [_err(c["id"], "", v) for c in report["invariants"] if c["level"] == "error" for v in c["violations"]]
    warnings = [_err(c["id"], "", v) for c in report["invariants"] if c["level"] == "warning" for v in c["violations"]]
    warnings += [_err("W08", key, "unknown block: not covered by the verdict") for key in d if key not in KEYS_2X]
    state, failing, inputs = report["state"], list(report.get("failing_inputs", [])), report["inputs"]
    undated = [] if state == REJECTED else [i["file"] for i in d["inputs"] if i["file"] in INPUT_KINDS and i["status"] == "VALID"]
    if undated:                                            # O-2: VALID means that no date was ever established
        state = BLOCKED
        inputs = [{**c, "computed_status": "UNDATED"} if c["file"] in undated else c for c in inputs]
        failing = [i["file"] for i in d["inputs"] if i["file"] in failing or i["file"] in undated]
    listed = _required_listed(d)
    notes = ["date basis not recorded"] + ([f"incomplete input list: {listed} of 6 required files listed"] if listed < 6 else [])
    policy = d.get("validationPolicy")
    return {**report, **_report(state, version, stage="3" if report["structure_errors"] else "5" if state == REJECTED else None,
                                errors=errors, codes=sorted({e["code"] for e in errors}), warnings=warnings,
                                warning_codes=sorted({w["code"] for w in warnings}), failing_inputs=failing, inputs=inputs,
                                freshness_max_h=policy.get("freshnessMaxH") if isinstance(policy, dict) else None,
                                notes=notes, undated_inputs=undated, required_files_listed=listed)}


def validate_bytes(raw: bytes, data: Path | None = None) -> dict[str, Any]:
    """The verdict on the bytes of a saved run file. Never raises on a file, whatever it holds. ``data``: the review's
    data folder, to re-read its source files (3.0.0 only; section 6.5)."""
    try:
        doc = read(raw)
    except Unreadable as exc:
        return _refused(UNREADABLE, "1", [_err("UNREADABLE", "$", str(exc))])
    version = doc.get("contractVersion") if isinstance(doc, dict) else None
    if version == VERSION:
        return _validate_3(doc, data)
    if isinstance(version, str) and version in VERSIONS_2X:
        return _validate_2(doc, version)
    return _refused(REJECTED, "2", [_err("UNSUPPORTED_VERSION", "contractVersion", "supported: 2.0.0, 2.1.0, 2.2.0, 3.0.0")])


def validate(data: Any) -> dict[str, Any]:
    """The same verdict on a document already in memory, read back from its JSON text."""
    return validate_bytes(json.dumps(data).encode("utf-8"))


def _show(text: str, **where: Any) -> None:
    print(text.encode("utf-8", "backslashreplace").decode("utf-8"), **where)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m cio_agent.contract_v3", description=__doc__.splitlines()[0])
    ap.add_argument("run_output", type=Path)
    ap.add_argument("--report", type=Path, help="write the validation report as JSON")
    ap.add_argument("--inspect", action="store_true", help="exit 0 for BLOCKED_DATA_QUALITY (loadable for inspection only)")
    ap.add_argument("--data", type=Path, help="the review's data folder: re-read its six files (sourceCheck, 3.0.0 only)")
    args = ap.parse_args(argv)
    try:
        raw = args.run_output.read_bytes()
    except OSError as exc:
        print(f"UNREADABLE             {args.run_output}: {exc}", file=sys.stderr)
        return 2
    report = {**validate_bytes(raw, args.data), "file": str(args.run_output), "file_sha256": hashlib.sha256(raw).hexdigest()}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    _show(f"{report['state']:<22} {args.run_output}")
    if report["file_version"] is not None:
        _show(f"  contract   {report['file_version']}, age limit {report.get('freshness_max_h', 'not read')} h, sourceCheck {report['sourceCheck']}")
    for note in report.get("notes", []):
        _show(f"  note       {note}")
    for name in report.get("undated_inputs", []):
        _show(f"  input      {name}: date not declared")
    for level, rows in (("error", report["errors"]), ("warning", report["warnings"])):
        for e in rows:
            _show(f"  {e['code']} {level:<7} {e['path'] + ': ' if e['path'] else ''}{e['message']}")
    if report["state"] == UNREADABLE:
        return 2
    if report["state"] == REJECTED:
        return 1
    if report["state"] == BLOCKED:
        _show("  -> accepted for INSPECTION ONLY: inputs are not cleared")
        return 0 if args.inspect else 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
