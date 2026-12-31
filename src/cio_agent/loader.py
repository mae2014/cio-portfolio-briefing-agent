"""Strictly validate the inputs before any monitoring rules run."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Context, Decimal, Inexact, InvalidOperation, Overflow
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
    # The concentration limit as written in the configuration, for exact exposure (EVI-001D); None when the text is
    # not a decimal. The rules keep using the float above.
    concentration_text: str | None = None
    # True when the local server set the limit from its form (max_asset_class_concentration_written): its pointer is then
    # "settings:", otherwise "config:" (contract 3.0, section 6.2).
    concentration_from_form: bool = False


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
    # Percentages as written, before any float (EVI-001D): "policy.csv:<row>:<column>" -> cell text. Read by
    # exposure_inputs only; the rules keep using the floats of the frames.
    written: dict[str, str] = field(default_factory=dict)
    # Contract 3.0, section 5: at least one input column states the currency (SOURCE_COLUMN), else DECLARED.
    currency_stated: bool = False
    # Contract 3.0, section 3.2: the local server wrote meta.json itself, said in process (never a file, a variable or an
    # option); its entry is exported GENERATED.
    generated_meta: bool = False
    # Contract 3.0, section 3.4: the input files nobody dated (NOT_DECLARED), the file the workspace wrote excepted. Any
    # one of them leaves the inputs not cleared, the review marked and its exposure withheld.
    undated: tuple[str, ...] = ()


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


YAML_NUMBER_TAGS = ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float")


def _yaml_scalar(text: str, path: tuple[str, ...]) -> Any:
    """The scalar node at ``path`` of the composed document (the last of duplicated keys, like safe_load), or None."""
    node: Any = yaml.compose(text, Loader=yaml.SafeLoader)
    for key in path:
        if not isinstance(node, yaml.MappingNode):
            return None
        matches = [v for k, v in node.value if isinstance(k, yaml.ScalarNode) and k.value == key]
        node = matches[-1] if matches else None
    return node if isinstance(node, yaml.ScalarNode) else None


def _yaml_written(text: str, path: tuple[str, ...], value: float) -> str | None:
    """A number of the configuration as written, when it is plain or exponent decimal notation denoting ``value``."""
    node = _yaml_scalar(text, path)
    if node is None:
        return None
    written = node.value.strip().replace("_", "") if node.tag in YAML_NUMBER_TAGS else node.value.strip()
    if not WRITTEN_NUMBER.fullmatch(written) or abs(float(written) - value) > 1e-9:
        return None
    return written


def _yaml_money(text: str, path: tuple[str, ...], value: Any, field: str) -> float:
    """An amount of the configuration as written in the file (LIQ-002).

    YAML turns `10000000.005` into the nearest float before any check can see it. The scalar's text is read again from
    the parsed document, for this one key only: the other settings keep YAML's usual meaning. The amount is accepted
    only when the float carries the written value exactly; otherwise the file is refused, never rounded.
    """
    if isinstance(value, bool):
        raise InputError(f"{field} must be a finite number")
    node: Any = yaml.compose(text, Loader=yaml.SafeLoader)
    for key in path:
        if not isinstance(node, yaml.MappingNode):
            raise InputError(f"{field} must be a finite number")
        matches = [v for k, v in node.value if isinstance(k, yaml.ScalarNode) and k.value == key]
        node = matches[-1] if matches else None  # like safe_load: the last of duplicated keys wins
    if not isinstance(node, yaml.ScalarNode):
        raise InputError(f"{field} must be a finite number")
    written = node.value.strip()
    if node.tag in YAML_NUMBER_TAGS:
        # YAML's own number spellings (1_000_000, 1.0e+7) are kept when they denote a decimal exactly.
        try:
            written = format(Decimal(written.replace("_", "")), "f")
        except ArithmeticError as exc:
            raise InputError(f"{field}: invalid number {node.value!r}; use plain decimal notation") from exc
    return exact_money(written, field, minimum=None)


def load_settings(config_path: Path) -> Settings:
    try:
        text = config_path.read_text(encoding="utf-8")
        raw = yaml.safe_load(text)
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
    floor = _yaml_money(text, ("monitoring", "liquidity_floor"), _required(monitoring, "liquidity_floor", "monitoring"),
                        "monitoring.liquidity_floor")
    buffer = _number(_required(monitoring, "allocation_watch_buffer_pp", "monitoring"), "allocation_watch_buffer_pp")
    age = _number(_required(monitoring, "max_valuation_age_days", "monitoring"), "max_valuation_age_days")
    concentration = _number(_required(monitoring, "max_asset_class_concentration_pct", "monitoring"), "max_asset_class_concentration_pct")
    if floor <= 0 or buffer < 0 or buffer > 50 or age < 0 or not age.is_integer() or not 0 < concentration <= 100:
        raise InputError("Invalid monitoring thresholds")
    written_cap = monitoring.get("max_asset_class_concentration_written")
    if written_cap is not None:
        # set by the local server from the request as typed, since its YAML float may have lost digits
        if not isinstance(written_cap, str) or not WRITTEN_NUMBER.fullmatch(written_cap.strip()) or \
                abs(float(written_cap) - concentration) > 1e-9:
            raise InputError("monitoring.max_asset_class_concentration_written does not match the concentration limit")
        concentration_text = written_cap.strip()
    else:
        concentration_text = _yaml_written(text, ("monitoring", "max_asset_class_concentration_pct"), concentration)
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
        concentration_text=concentration_text,
        concentration_from_form=written_cap is not None,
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



MONETARY_COLUMNS = {
    ("portfolio", "market_value"),
    ("liquidity", "expected_inflows"),
    ("liquidity", "expected_outflows"),
}

# A number as a person may write it in a file: plain decimal or exponent notation, at most 256 characters. Read as text
# for exact exposure only; what the engine accepts does not change.
WRITTEN_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?")

PLAIN_DECIMAL = re.compile(
    r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
)


def exact_money(
    raw: str,
    field: str,
    minimum: float | None = 0,
) -> float:
    """Preserve the written decimal or explicitly refuse it."""
    if not isinstance(raw, str):
        raise InputError(f"{field}: invalid number")

    raw = raw.strip()
    shown = raw if len(raw) <= 120 else raw[:120] + "..."

    if raw.lower() in {
        "", "nan", "inf", "+inf", "-inf",
        "infinity", "+infinity", "-infinity",
    }:
        raise InputError(
            f"{field}: missing or infinite number"
        )

    if not PLAIN_DECIMAL.fullmatch(raw):
        raise InputError(
            f"{field}: invalid number {shown!r}; "
            "use plain decimal notation"
        )

    original = Decimal(raw)
    converted = float(raw)

    if not math.isfinite(converted):
        raise InputError(
            f"{field}: missing or infinite number"
        )

    if minimum is not None and original < Decimal(str(minimum)):
        raise InputError(
            f"{field}: values must be >= {minimum}; "
            f"received {shown}"
        )

    if Decimal(repr(converted)) != original:
        raise InputError(
            f"{field}: {shown} cannot be represented "
            "without changing its decimal value"
        )

    return converted


def _numeric(frame: pd.DataFrame, name: str, columns: list[str], minimum: float | None = None) -> None:
    for column in columns:
        if (name, column) in MONETARY_COLUMNS:
            parsed = [
                exact_money(
                    raw,
                    f"{name}.{column}, row {row}",
                    minimum,
                )
                for row, raw in enumerate(frame[column], start=2)
            ]
            frame[column] = pd.Series(
                parsed, index=frame.index, dtype=float
            )
            continue
        try:
            parsed = pd.to_numeric(frame[column], errors="raise")
        except (ValueError, TypeError) as exc:
            raise InputError(f"{name}.{column}: invalid number") from exc
        if parsed.isna().any() or not parsed.map(lambda n: -float("inf") < n < float("inf")).all():
            raise InputError(f"{name}.{column}: missing or infinite number")
        if minimum is not None and (parsed < minimum).any():
            raise InputError(f"{name}.{column}: values must be >= {minimum}")
        frame[column] = parsed.astype(float)



DOUBLE_RANGE = Context(prec=2000, traps=[Inexact, InvalidOperation, Overflow])   # rules.EXACT, without the import cycle


def _written(amount: float) -> Decimal:
    return Decimal(repr(float(amount)))                       # rules.exact: the decimal the amount was written as


def check_double_range(settings: Settings, portfolio: pd.DataFrame, liquidity: pd.DataFrame) -> None:
    """Refuse, before anything is written, a book whose total or whose cash path leaves the range of a double.

    Each amount is finite, but the run file also holds their sum and the projected cash of the base path and of every
    stress scenario, all doubles: two market values of 1e308 make an infinite total, which no JSON can hold and which
    the briefing cannot write (lot 3 corrective commit, owner's answer of 31 December 2026). The sums are taken exactly,
    as ``rules`` and ``stress`` take them, and refused when the double nearest to them is infinite. The message is the
    loader's existing one for an infinite number, naming the column whose amounts make the sum."""
    def refuse(value: Decimal, column: str) -> None:
        if not math.isfinite(float(value)):
            raise InputError(f"{column}: missing or infinite number")

    total = Decimal(0)
    for value in portfolio.market_value:
        total = DOUBLE_RANGE.add(total, _written(value))
    refuse(total, "portfolio.market_value")
    cash_row = portfolio.loc[portfolio.asset_class == settings.cash_asset_class]
    opening, floor = _written(cash_row.iloc[0].market_value), _written(settings.liquidity_floor)
    flows = [(_written(r.expected_inflows), _written(r.expected_outflows))
             for r in liquidity.sort_values("period").itertuples(index=False)]
    paths = [(Decimal(1), Decimal(0))] + [(_written(s.outflow_multiplier), _written(s.inflow_haircut_pct))
                                          for s in settings.stress_scenarios]
    for multiplier, haircut in paths:
        keep = DOUBLE_RANGE.subtract(Decimal(1), DOUBLE_RANGE.divide(haircut, Decimal(100)))
        cash = low = opening
        for inflow, outflow in flows:
            inflow, outflow = DOUBLE_RANGE.multiply(inflow, keep), DOUBLE_RANGE.multiply(outflow, multiplier)
            net = DOUBLE_RANGE.subtract(inflow, outflow)
            cash = DOUBLE_RANGE.add(cash, net)
            refuse(inflow, "liquidity.expected_inflows")
            refuse(outflow, "liquidity.expected_outflows")
            for value in (net, cash):
                refuse(value, "liquidity.expected_inflows" if value > 0 else "liquidity.expected_outflows")
            low = min(low, cash)
        if low < floor:
            refuse(DOUBLE_RANGE.subtract(floor, low), "liquidity.expected_outflows")   # the funding gap

CURRENCY_NAME = re.compile(r"(currenc|devise|(^|[^a-z])ccy([^a-z]|$))")


def check_currency(frame: pd.DataFrame, name: str, currency: str) -> None:
    """EVI-000 F7. A column that names a currency must hold the review's currency on every row.

    Amounts are never converted: a file in another currency, or with a blank currency, is refused by name. Columns are
    matched by name (currency, Currency, ccy, devise, base_currency...), so a currency column cannot go unread."""
    review = currency.strip().upper()
    for column in frame.columns:
        if not CURRENCY_NAME.search(str(column).strip().lower()):
            continue
        for row, value in enumerate(frame[column], start=2):
            given = str(value).strip()
            if not given:
                raise InputError(f"{name}.csv row {row}: the currency is blank in column '{column}'; "
                                 f"state {review} or remove the column")
            if given.upper() != review:
                raise InputError(f"{name}.csv row {row}: currency {given[:12]!r} in column '{column}' differs from the "
                                 f"review currency {review}; amounts are never converted")


MAX_LABEL = 200   # code points of an asset-class name (contract 3.0, section 2.2)


def _label_fault(text: str) -> bool:
    from .contract_v3 import LABEL_FAULT  # the validators' table, plus this Python's own Cc and Cf: refuse either
    return bool(LABEL_FAULT.search(text)) or any(unicodedata.category(ch) in ("Cc", "Cf") for ch in text)


def check_labels(frame: pd.DataFrame, name: str) -> None:
    """Contract 3.0, section 2.2 (N-m3): an asset-class name has 1 to 200 code points, no control or format character
    (newline, tab, U+FEFF...) and no white space at either end. Refused by file and row, before any rule."""
    for row, value in enumerate(frame["asset_class"], start=2):
        if not value or _label_fault(value):
            raise InputError(f"{name}.csv row {row}: the asset class name is empty or holds a control or format character")
        if len(value) > MAX_LABEL:
            raise InputError(f"{name}.csv row {row}: the asset class name is longer than {MAX_LABEL} characters")


def check_review_currency(currency: str) -> None:
    """Contract 3.0, section 5: the review currency belongs to the pinned ISO 4217 list (contract/iso4217.json)."""
    from .contract_v3 import CURRENCIES
    code = currency.strip().upper()
    if code not in CURRENCIES:
        raise InputError(f"report.currency {currency.strip()[:12]!r} is not in the ISO 4217 list held with this tool "
                         "(XXX and XTS excluded)")


def _check_dates(frame: pd.DataFrame, name: str, column: str) -> None:
    for value in frame[column]:
        _date(value, f"{name}.{column}")


def load_inputs(config_path: Path, data_dir: Path, *, allow_client_data: bool = False, generated_meta: bool = False) -> Inputs:
    """Load and validate inputs. Client (non-synthetic) data is refused unless the caller opts in explicitly;
    the local server does so for files the user supplies on their own machine."""
    settings = load_settings(config_path)
    from .validation import validate_manifest  # avoids an import cycle in input-error reporting

    manifest = validate_manifest(data_dir, settings, generated_meta=generated_meta)
    if manifest.classification != "SYNTHETIC" and not allow_client_data:
        raise InputError("This reference CLI accepts only SYNTHETIC data; do not process confidential portfolios")
    expected_type = "synthetic_demo" if manifest.classification == "SYNTHETIC" else "client_unverified"
    frames = {name: _read_csv(data_dir, name) for name in SCHEMAS}
    p, policy, liquidity, managers, compliance = (frames[n] for n in SCHEMAS)
    check_review_currency(settings.currency)
    for name in ("portfolio", "policy"):
        check_labels(frames[name], name)
    for name, frame in frames.items():
        check_currency(frame, name, settings.currency)
    written = {f"policy.csv:{row}:{column}": text for column in ("min_pct", "max_pct")
               for row, text in enumerate(policy[column], start=2)}
    _numeric(p, "portfolio", ["market_value"], minimum=0)
    _numeric(p, "portfolio", ["period_return_pct", "benchmark_return_pct"])
    _numeric(policy, "policy", ["target_pct", "min_pct", "max_pct"], minimum=0)
    for column in ("min_pct", "max_pct"):
        # Contract 3.0, section 6.3 (N-m2): pandas decides what is accepted, as before, but the number kept is the
        # correctly rounded parse of the written text, so 66.6666666666666667 is float("66.6666666666666667").
        policy[column] = pd.Series([float(written[f"policy.csv:{row}:{column}"])
                                    for row in range(2, len(policy) + 2)], index=policy.index, dtype=float)
    _numeric(liquidity, "liquidity", ["expected_inflows", "expected_outflows"], minimum=0)
    if p.asset_class.duplicated().any() or policy.asset_class.duplicated().any():
        raise InputError("Asset-class names must be unique in portfolio and policy")
    if not set(p.asset_class) == set(policy.asset_class):
        raise InputError("Portfolio and policy asset classes must match exactly")
    if not set(managers.asset_class).issubset(set(p.asset_class)):
        raise InputError("Manager asset classes must exist in portfolio/policy")
    if settings.cash_asset_class not in set(p.asset_class):
        raise InputError("Configured cash asset class is missing")
    check_double_range(settings, p, liquidity)          # before any float sum: an infinite total is refused, not warned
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
    if "currency" in meta and str(meta["currency"]).strip().upper() != settings.currency.strip().upper():
        raise InputError(f"meta.json currency {str(meta['currency'])[:12]!r} differs from the review currency "
                         f"{settings.currency}; amounts are never converted")
    stated = any(CURRENCY_NAME.search(str(column).strip().lower()) for frame in frames.values() for column in frame.columns)
    undated = tuple(name for name, record in manifest.files.items() if record.as_of_basis == "NOT_DECLARED"
                    and not (generated_meta and name == "meta.json"))
    return Inputs(settings, p, policy, liquidity, managers, compliance, meta, written, stated, generated_meta, undated)
