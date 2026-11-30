"""Strictly validate the inputs before any monitoring rules run."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from pydantic import ValidationError

from .formats import LANGUAGES
from .schemas import ROW_SCHEMAS, DatasetMetadata


class InputError(ValueError):
    """Invalid or insufficient inputs. Do not produce a reassuring briefing."""


@dataclass(frozen=True)
class Settings:
    institution: str
    reporting_period_start: date
    reporting_period_end: date
    data_cutoff: datetime
    committee_date: date
    currency: str
    allocation_watch_buffer_pp: float
    liquidity_floor: float
    max_valuation_age_days: int
    cash_asset_class: str
    max_asset_class_concentration_pct: float
    allocation_decision_owner: str
    stress_scenarios: tuple["StressScenario", ...] = ()
    language: str = "en"
    place: str | None = None


@dataclass(frozen=True)
class StressScenario:
    """A deterministic scaling of the supplied liquidity forecast (see ``stress.py``)."""

    name: str
    outflow_multiplier: float
    inflow_haircut_pct: float
    description: str = ""


MAX_STRESS_SCENARIOS = 10


def _stress_scenarios(raw: Any) -> tuple[StressScenario, ...]:
    """Parse the optional ``stress.scenarios`` config list. Absent block means no stress section."""
    if raw is None:
        return ()
    if not isinstance(raw, dict) or not isinstance(raw.get("scenarios"), list):
        raise InputError("Config 'stress' must be a mapping with a 'scenarios' list")
    items = raw["scenarios"]
    if not 1 <= len(items) <= MAX_STRESS_SCENARIOS:
        raise InputError(f"stress.scenarios must hold 1 to {MAX_STRESS_SCENARIOS} scenarios")
    scenarios = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise InputError(f"stress.scenarios[{i}] must be a mapping")
        name = str(_required(item, "name", f"stress.scenarios[{i}]")).strip()
        multiplier = _number(_required(item, "outflow_multiplier", f"stress.scenarios[{i}]"), "outflow_multiplier")
        haircut = _number(_required(item, "inflow_haircut_pct", f"stress.scenarios[{i}]"), "inflow_haircut_pct")
        if not name:
            raise InputError(f"stress.scenarios[{i}].name must not be empty")
        if not 0 <= multiplier <= 10:
            raise InputError(f"stress.scenarios[{i}].outflow_multiplier must be between 0 and 10")
        if not 0 <= haircut <= 100:
            raise InputError(f"stress.scenarios[{i}].inflow_haircut_pct must be between 0 and 100")
        scenarios.append(StressScenario(name, multiplier, haircut, str(item.get("description") or "")))
    if len({s.name for s in scenarios}) != len(scenarios):
        raise InputError("stress scenario names must be unique")
    return tuple(scenarios)


@dataclass(frozen=True)
class Inputs:
    settings: Settings
    portfolio: pd.DataFrame
    policy: pd.DataFrame
    liquidity: pd.DataFrame
    managers: pd.DataFrame
    compliance: pd.DataFrame
    meta: dict[str, Any]


def _required(mapping: dict[str, Any], key: str, parent: str) -> Any:
    if key not in mapping or mapping[key] is None:
        raise InputError(f"Missing required config field: {parent}.{key}")
    return mapping[key]


def _block(config: dict[str, Any], name: str) -> dict[str, Any]:
    value = _required(config, name, "config")
    if not isinstance(value, dict):
        raise InputError(f"Config '{name}' must be a mapping")
    return value


def _date(value: Any, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise InputError(f"{field} must be an ISO date YYYY-MM-DD") from exc


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise InputError(f"{field} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise InputError(f"{field} must be a finite number") from exc
    if not pd.notna(number) or not (-float("inf") < number < float("inf")):
        raise InputError(f"{field} must be a finite number")
    return number


def load_settings(config_path: Path) -> Settings:
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise InputError(f"Cannot read configuration: {exc}") from exc
    if not isinstance(raw, dict):
        raise InputError("Config must be a YAML mapping")
    report, monitoring, governance = (_block(raw, x) for x in ("report", "monitoring", "governance"))
    cutoff_raw = str(_required(report, "data_cutoff", "report"))
    try:
        cutoff = datetime.fromisoformat(cutoff_raw)
    except ValueError as exc:
        raise InputError("report.data_cutoff must be ISO 8601 with a timezone") from exc
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise InputError("report.data_cutoff requires an explicit timezone")
    if governance.get("trading_enabled") is not False:
        raise InputError("governance.trading_enabled must be explicitly false; this tool never trades")
    floor = _number(_required(monitoring, "liquidity_floor", "monitoring"), "liquidity_floor")
    buffer = _number(_required(monitoring, "allocation_watch_buffer_pp", "monitoring"), "allocation_watch_buffer_pp")
    age = _number(_required(monitoring, "max_valuation_age_days", "monitoring"), "max_valuation_age_days")
    concentration = _number(_required(monitoring, "max_asset_class_concentration_pct", "monitoring"), "max_asset_class_concentration_pct")
    if floor < 0 or buffer < 0 or buffer > 50 or age < 0 or not age.is_integer() or not 0 < concentration <= 100:
        raise InputError("Invalid monitoring thresholds")
    language = str(report.get("language") or "en")
    if language not in LANGUAGES:
        raise InputError("report.language must be en or fr")
    settings = Settings(
        institution=str(_required(report, "institution", "report")),
        reporting_period_start=_date(_required(report, "reporting_period_start", "report"), "period_start"),
        reporting_period_end=_date(_required(report, "reporting_period_end", "report"), "period_end"),
        data_cutoff=cutoff,
        committee_date=_date(_required(report, "committee_date", "report"), "committee_date"),
        currency=str(_required(report, "currency", "report")),
        allocation_watch_buffer_pp=buffer,
        liquidity_floor=floor,
        max_valuation_age_days=int(age),
        cash_asset_class=str(_required(monitoring, "cash_asset_class", "monitoring")),
        max_asset_class_concentration_pct=concentration,
        allocation_decision_owner=str(_required(governance, "allocation_decision_owner", "governance")),
        stress_scenarios=_stress_scenarios(raw.get("stress")),
        language=language,
        place=str(report["place"]).strip()[:60] or None if report.get("place") else None,
    )
    if settings.reporting_period_start > settings.reporting_period_end:
        raise InputError("Reporting period start is after end")
    if settings.reporting_period_end > settings.data_cutoff.date():
        raise InputError("Reporting period ends after data cutoff")
    if settings.committee_date < settings.data_cutoff.date():
        raise InputError("Committee date precedes data cutoff")
    return settings


SCHEMAS = {
    "portfolio": {"asset_class", "market_value", "period_return_pct", "benchmark_return_pct", "valuation_asof"},
    "policy": {"asset_class", "target_pct", "min_pct", "max_pct"},
    "liquidity": {"period", "expected_inflows", "expected_outflows", "notes"},
    "managers": {"manager", "asset_class", "status", "watchlist", "update", "action", "owner", "due_date"},
    "compliance": {"exception_id", "category", "description", "policy_limit", "observed_value", "materiality", "status", "owner", "due_date", "source_ref"},
}


def _read_csv(root: Path, name: str) -> pd.DataFrame:
    path = root / f"{name}.csv"
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise InputError(f"Cannot read {path}: {exc}") from exc
    missing = SCHEMAS[name] - set(frame.columns)
    if missing:
        raise InputError(f"{name}.csv missing columns: {', '.join(sorted(missing))}")
    if frame.empty:
        raise InputError(f"{name}.csv is empty")
    for column in SCHEMAS[name]:
        frame[column] = frame[column].str.strip()
    return frame


def _numeric(frame: pd.DataFrame, name: str, columns: list[str], minimum: float | None = None) -> None:
    for column in columns:
        try:
            parsed = pd.to_numeric(frame[column], errors="raise")
        except (ValueError, TypeError) as exc:
            raise InputError(f"{name}.{column}: invalid number") from exc
        if parsed.isna().any() or not parsed.map(lambda n: -float("inf") < n < float("inf")).all():
            raise InputError(f"{name}.{column}: missing or infinite number")
        if minimum is not None and (parsed < minimum).any():
            raise InputError(f"{name}.{column}: values must be >= {minimum}")
        frame[column] = parsed.astype(float)


def _check_dates(frame: pd.DataFrame, name: str, column: str) -> None:
    for value in frame[column]:
        _date(value, f"{name}.{column}")


def load_inputs(config_path: Path, data_dir: Path, *, allow_client_data: bool = False) -> Inputs:
    """Load and validate inputs. Client (non-synthetic) data is refused unless the caller opts in explicitly;
    the local server does so for files the user supplies on their own machine."""
    settings = load_settings(config_path)
    from .validation import validate_manifest  # avoids an import cycle in input-error reporting

    manifest = validate_manifest(data_dir, settings)
    if manifest.classification != "SYNTHETIC" and not allow_client_data:
        raise InputError("This reference CLI accepts only SYNTHETIC data; do not process confidential portfolios")
    expected_type = "synthetic_demo" if manifest.classification == "SYNTHETIC" else "client_unverified"
    frames = {name: _read_csv(data_dir, name) for name in SCHEMAS}
    p, policy, liquidity, managers, compliance = (frames[n] for n in SCHEMAS)
    _numeric(p, "portfolio", ["market_value"], minimum=0)
    _numeric(p, "portfolio", ["period_return_pct", "benchmark_return_pct"])
    _numeric(policy, "policy", ["target_pct", "min_pct", "max_pct"], minimum=0)
    _numeric(liquidity, "liquidity", ["expected_inflows", "expected_outflows"], minimum=0)
    if p.asset_class.duplicated().any() or policy.asset_class.duplicated().any():
        raise InputError("Asset-class names must be unique in portfolio and policy")
    if not set(p.asset_class) == set(policy.asset_class):
        raise InputError("Portfolio and policy asset classes must match exactly")
    if not set(managers.asset_class).issubset(set(p.asset_class)):
        raise InputError("Manager asset classes must exist in portfolio/policy")
    if settings.cash_asset_class not in set(p.asset_class):
        raise InputError("Configured cash asset class is missing")
    if p.market_value.sum() <= 0:
        raise InputError("Total portfolio market value must be positive")
    if ((policy.min_pct > policy.target_pct) | (policy.target_pct > policy.max_pct) | (policy.max_pct > 100)).any():
        raise InputError("Policy must satisfy 0 <= min <= target <= max <= 100")
    if abs(policy.target_pct.sum() - 100) > 0.000001:
        raise InputError("Policy target weights must add up to exactly 100%")
    _check_dates(p, "portfolio", "valuation_asof")
    for as_of in p.valuation_asof:
        diff = (settings.data_cutoff.date() - _date(as_of, "valuation_asof")).days
        if diff < 0 or diff > settings.max_valuation_age_days:
            raise InputError(f"Valuation {as_of} is future-dated or stale (> {settings.max_valuation_age_days} days)")
    _check_dates(liquidity, "liquidity", "period")
    if (liquidity.period < settings.data_cutoff.date().isoformat()).any():
        raise InputError("Liquidity periods cannot precede data cutoff")
    if liquidity.period.duplicated().any():
        raise InputError("Liquidity periods must be unique")
    for name, frame, column in [("managers", managers, "due_date"), ("compliance", compliance, "due_date")]:
        _check_dates(frame, name, column)
    if managers.manager.duplicated().any() or compliance.exception_id.duplicated().any():
        raise InputError("Manager names and compliance exception IDs must be unique")
    if not managers.watchlist.str.lower().isin(["yes", "no"]).all():
        raise InputError("managers.watchlist must be yes/no")
    if not compliance.materiality.isin(["High", "Medium", "Low"]).all():
        raise InputError("compliance.materiality must be High/Medium/Low")
    if not compliance.status.isin(["Open", "Closed"]).all():
        raise InputError("compliance.status must be Open/Closed")
    for name, frame in frames.items():
        schema = ROW_SCHEMAS[name]
        for index, row in enumerate(frame.to_dict("records"), start=2):
            try:
                schema.model_validate(row)
            except ValidationError as exc:
                raise InputError(f"{name}.csv row {index} failed schema: {exc}") from exc
    try:
        meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError(f"Cannot read meta.json: {exc}") from exc
    try:
        DatasetMetadata.model_validate(meta)
    except ValidationError as exc:
        raise InputError(f"meta.json failed schema: {exc}") from exc
    if meta["dataset_type"] != expected_type:
        raise InputError(f"meta.json dataset_type must be {expected_type} for {manifest.classification} data")
    if expected_type == "client_unverified" and meta["verified"] is not False:
        raise InputError("Client data must be declared unverified (meta.json verified: false)")
    return Inputs(settings, p, policy, liquidity, managers, compliance, meta)
