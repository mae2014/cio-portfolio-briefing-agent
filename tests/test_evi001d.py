"""EVI-001D: true source dates (F1), currency integrity (F7) and exact percentages read from the user's files."""

import json
import shutil
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest
from declared_dates import UNDATED_FILES, declared

from cio_agent import exposure, exposure_inputs
from cio_agent.exposure import AVAILABLE, INVALID, NOT_EXACT, UNAVAILABLE, ExposureError
from cio_agent.loader import InputError, load_inputs
from cio_agent.server import RequestError, json_settings, run_engine, source_dates

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
CONFIG = ROOT / "config" / "example.yaml"
CUTOFF = "2026-11-13T18:00:00+00:00"
SETTINGS = {"institution": "Test Fund", "reporting_period_start": "2026-11-09", "reporting_period_end": "2026-11-13",
            "data_cutoff": CUTOFF, "committee_date": "2026-11-17", "currency": "USD", "liquidity_floor": "5000000",
            "max_valuation_age_days": 7, "source_dates": declared("2026-11-13")}


def files(**changed):
    names = ("portfolio.csv", "policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")
    out = {n: (SAMPLE / n).read_text(encoding="utf-8") for n in names}
    return out | {f"{k}.csv": v for k, v in changed.items()}


def run(settings=None, **changed):
    return run_engine({**SETTINGS, **(settings or {})}, files(**changed))


def copy_sample(tmp_path, **changed):
    """The bundled synthetic dataset with some files replaced; the manifest's fingerprints follow."""
    from cio_agent.validation import sha256_file
    data = tmp_path / "data"
    shutil.copytree(SAMPLE, data)
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    for name, text in changed.items():
        (data / f"{name}.csv").write_text(text, encoding="utf-8")
        manifest["files"][f"{name}.csv"]["sha256"] = sha256_file(data / f"{name}.csv")
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return data


def config(tmp_path, cap_line):
    text = CONFIG.read_text(encoding="utf-8")
    old = next(line for line in text.splitlines() if "max_asset_class_concentration_pct" in line)
    path = tmp_path / "config.yaml"
    path.write_text(text.replace(old, cap_line), encoding="utf-8")
    return path


# --- F1: the date of each file ---------------------------------------------------------------------------------------

def inputs_of(body):
    return {i["file"]: i for i in body["run"]["inputs"]}


def test_undeclared_files_are_not_presented_as_recent():
    # C-1 (owner decision, 22 Dec 2026): under contract 2.2 an undated file stops the run; it is never exported as
    # received at the cutoff (it was exported VALID with "date not declared" before this decision).
    status, body = run({"source_dates": {}})
    assert status == 422 and body["state"] == "BLOCKED_DATA_QUALITY" and "run" not in body
    assert "policy.csv: date not declared: this review cannot be cleared" in body["error"]
    status, body = run()
    assert status == 200
    got, policy = inputs_of(body), body["run"]["validationPolicy"]
    for name in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"):
        assert got[name]["status"] == "VERIFIED" and "date declared by the user" in got[name]["source"]
    assert got["portfolio.csv"]["status"] == "VERIFIED" and "valuation_asof" in got["portfolio.csv"]["source"]
    assert policy["freshnessAppliesTo"] == "all"   # contract 2.2 reads nothing else (see the specification, section 11)


@pytest.mark.parametrize("missing", UNDATED_FILES)
def test_each_undated_file_stops_the_run_by_name(missing, tmp_path):
    """C-1: one undated required input is enough; nothing is saved."""
    dates = {k: v for k, v in declared("2026-11-13").items() if k != missing}
    status, body = run_engine({**SETTINGS, "source_dates": dates}, files(), tmp_path / "ws")
    assert status == 422 and body["state"] == "BLOCKED_DATA_QUALITY"
    assert f"{missing}: date not declared: this review cannot be cleared" in body["error"]
    assert not list((tmp_path / "ws").rglob("run_output.json"))


def test_a_blank_declared_date_stops_the_run():
    status, body = run({"source_dates": {**declared("2026-11-13"), "managers.csv": ""}})
    assert status == 422 and "managers.csv: date not declared" in body["error"]


def test_an_undated_manifest_stops_the_command_line_run(tmp_path, capsys):
    """C-1 also holds outside the local application: a manifest entry marked NOT_DECLARED is refused by the engine."""
    from cio_agent.cli import main as engine
    data = copy_sample(tmp_path)
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["liquidity.csv"]["as_of_basis"] = "NOT_DECLARED"
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp_path / "out"
    code = engine(["--config", str(CONFIG), "--data-dir", str(data), "--output", str(out / "briefing.md"),
                   "--run-output", str(out / "run_output.json")])
    assert code != 0 and not (out / "run_output.json").exists()
    assert "liquidity.csv: date not declared: this review cannot be cleared" in capsys.readouterr().err


def test_the_exporter_refuses_an_undated_record(tmp_path, monkeypatch):
    """Defence in depth: should an undated record ever reach the exporter, it raises instead of dating it at receipt."""
    from cio_agent import export
    from cio_agent.cli import main as engine
    real = export.validate_manifest

    def undated(data_dir, settings):
        manifest = real(data_dir, settings)
        manifest.files["policy.csv"] = manifest.files["policy.csv"].model_copy(update={"as_of_basis": "NOT_DECLARED"})
        return manifest
    monkeypatch.setattr(export, "validate_manifest", undated)
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="policy.csv: date not declared: this review cannot be cleared"):
        engine(["--config", str(CONFIG), "--data-dir", str(copy_sample(tmp_path)), "--output", str(out / "briefing.md"),
                "--run-output", str(out / "run_output.json")])
    assert not (out / "run_output.json").exists()


def test_portfolio_is_dated_by_its_oldest_valuation():
    old = (SAMPLE / "portfolio.csv").read_text(encoding="utf-8").replace("Cash,6000000,0.00,0.00,2026-11-13", "Cash,6000000,0.00,0.00,2026-11-08")
    status, body = run(portfolio=old)
    assert status == 200
    assert inputs_of(body)["portfolio.csv"]["asOf"].startswith("2026-11-08 23:59")
    assert inputs_of(body)["portfolio.csv"]["freshness"] == "114h"


def test_a_declared_date_is_checked_against_the_age_limit():
    fresh = {"source_dates": {"policy.csv": "2026-11-10", "liquidity.csv": "2026-11-13", "managers.csv": "2026-11-12",
                              "compliance.csv": "2026-11-11"}}
    status, body = run(fresh)
    assert status == 200
    assert all(i["status"] == "VERIFIED" for i in body["run"]["inputs"])
    assert "declared by the user" in inputs_of(body)["policy.csv"]["source"]
    status, body = run({"source_dates": {"policy.csv": "2024-11-13"}})
    assert status == 422 and "policy.csv is stale" in body["error"]


@pytest.mark.parametrize("dates,message", [
    ({"policy.csv": "2026-11-14"}, "after the data cutoff"), ({"policy.csv": "13/11/2026"}, "must be a date"),
    ({"portfolio.csv": "2026-11-13"}, "unexpected file"), ({"other.csv": "2026-11-13"}, "unexpected file"),
    (["policy.csv"], "mapping")])
def test_declared_dates_are_validated(dates, message):
    with pytest.raises(RequestError, match=message):
        source_dates({"source_dates": dates}, datetime.fromisoformat(CUTOFF))


def test_a_blank_date_stays_undeclared():
    assert source_dates({"source_dates": {"policy.csv": ""}}, datetime.fromisoformat(CUTOFF)) == {}


def test_the_contract_validators_clear_the_dated_files():   # undated files no longer reach them (C-1)
    import importlib.util
    spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    result = contract.validate(run()[1]["run"])
    checks = {c["file"]: c for c in result["inputs"]}
    assert result["state"] == "DATA_QUALITY_CLEARED" and not any(c["status_mismatch"] for c in checks.values())
    assert checks["policy.csv"]["computed_status"] == "VERIFIED" and checks["portfolio.csv"]["computed_status"] == "VERIFIED"
    assert all(c["freshness"] == "PASS" for c in checks.values())


# --- F7: one currency, never converted ------------------------------------------------------------------------------

def with_column(name, header, value):
    lines = (SAMPLE / f"{name}.csv").read_text(encoding="utf-8").splitlines()
    return "\n".join([lines[0] + f",{header}", *(line + f",{value}" for line in lines[1:])]) + "\n"


@pytest.mark.parametrize("name", ["portfolio", "policy", "liquidity", "managers", "compliance"])
@pytest.mark.parametrize("header", ["currency", "Currency", "CCY", "base_currency", "devise", "reportingCurrency"])
def test_another_currency_is_refused(name, header):
    status, body = run(**{name: with_column(name, header, "EUR")})
    assert status == 422
    assert f"{name}.csv row 2" in body["error"] and "EUR" in body["error"] and "never converted" in body["error"]


@pytest.mark.parametrize("value", ["USD", "usd", " USD "])
def test_the_review_currency_is_accepted(value):
    assert run(portfolio=with_column("portfolio", "currency", value))[0] == 200


def test_a_blank_currency_is_refused():
    status, body = run(portfolio=with_column("portfolio", "currency", ""))
    assert status == 422 and "blank" in body["error"]


@pytest.mark.parametrize("header", ["recurrent_flag", "accuracy", "succinct", "eccy_note"])
def test_other_columns_are_not_read_as_currencies(header):
    assert run(portfolio=with_column("portfolio", header, "EUR"))[0] == 200


def test_the_metadata_currency_is_checked(tmp_path):
    data = copy_sample(tmp_path)
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8")) | {"currency": "EUR"}
    (data / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    from cio_agent.validation import sha256_file
    manifest["files"]["meta.json"]["sha256"] = sha256_file(data / "meta.json")
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(InputError, match="meta.json currency 'EUR'"):
        load_inputs(CONFIG, data)


# --- exact percentages ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("raw,canonical", [
    ("1e1", "10"), ("1E+01", "10"), ("2.2e1", "22"), ("125e-1", "12.5"), ("0.5e2", "50"), ("1e2", "100"), ("0e0", "0"),
    ("12.345678", "12.345678"), ("+05", "5"), ("21.9999999999999999", "21.9999999999999999"), ("1e-250", "0." + "0" * 249 + "1")])
def test_percent_is_parsed_exactly(raw, canonical):
    assert exposure.percent(raw) == canonical


@pytest.mark.parametrize("raw,code", [
    ("1e3", "PERCENT_RANGE"), ("100.00000000000000001", "PERCENT_RANGE"), ("1.000000000000000001e2", "PERCENT_RANGE"),
    ("1e-300", "TOO_LONG"), ("1e99999", "NOT_DECIMAL"), ("1e-5000", "TOO_LONG"), ("inf", "NOT_DECIMAL"), ("nan", "NOT_DECIMAL"),
    ("1e", "NOT_DECIMAL"), ("e1", "NOT_DECIMAL"), ("1e1.5", "NOT_DECIMAL"), ("-1e1", "NEGATIVE"), ("0x10", "NOT_DECIMAL"),
    ("1_0", "NOT_DECIMAL"), ("10%", "NOT_DECIMAL"), ("\u0661\u0660", "NOT_DECIMAL")])
def test_percent_refusals(raw, code):
    with pytest.raises(ExposureError, match=f"^{code}"):
        exposure.percent(raw)


def by_asset(report):
    return {a.asset.asset: a for a in report.assets}


def test_the_sample_from_its_files(tmp_path):
    report = exposure_inputs.report(load_inputs(CONFIG, SAMPLE))
    pe = by_asset(report)["Private Equity"]
    assert (report.total.amount, pe.upper.amount, pe.upper.limit) == ("120000000", "3600000", "26400000")
    assert pe.upper.state == AVAILABLE and report.concentration_pct.text == "45"
    assert pe.asset.maximum_pct.source == "policy.csv:4:max_pct" and pe.asset.market_value.source == "portfolio.csv:4:market_value"


def test_a_limit_beyond_double_precision_is_exact(tmp_path):
    policy = (SAMPLE / "policy.csv").read_text(encoding="utf-8").replace("Private Equity,20,10,22", "Private Equity,20,10,21.9999999999999999")
    inputs = load_inputs(CONFIG, copy_sample(tmp_path, policy=policy))
    assert float(inputs.policy.max_pct[2]) == 22.0   # what the rules see, unchanged
    pe = by_asset(exposure_inputs.report(inputs))["Private Equity"]
    total = Fraction(120000000)
    assert Fraction(pe.upper.amount) == 30000000 - total * Fraction("21.9999999999999999") / 100


def test_exponent_notation_in_the_policy_is_read_exactly(tmp_path):
    policy = (SAMPLE / "policy.csv").read_text(encoding="utf-8").replace("Private Equity,20,10,22", "Private Equity,2e1,1e1,2.2e1")
    pe = by_asset(exposure_inputs.report(load_inputs(CONFIG, copy_sample(tmp_path, policy=policy))))["Private Equity"]
    assert (pe.upper.amount, pe.lower.limit) == ("3600000", "12000000")


def test_a_limit_the_engine_accepts_but_exact_reading_refuses_is_unavailable_not_refused(tmp_path):
    policy = (SAMPLE / "policy.csv").read_text(encoding="utf-8").replace("Public Equity,40,35,45", "Public Equity,40,35,100.00000000000000001")
    inputs = load_inputs(CONFIG, copy_sample(tmp_path, policy=policy))   # accepted as before
    pub = by_asset(exposure_inputs.report(inputs))["Public Equity"]
    assert pub.upper.state == UNAVAILABLE and pub.upper.absent[0].reason == INVALID and pub.upper.absent[0].source == "policy.csv:2:max_pct"
    assert pub.lower.state == AVAILABLE


def test_limits_inverted_beyond_double_precision(tmp_path):
    policy = (SAMPLE / "policy.csv").read_text(encoding="utf-8").replace("Private Equity,20,10,22", "Private Equity,20,20.00000000000000001,20")
    inputs = load_inputs(CONFIG, copy_sample(tmp_path, policy=policy))
    pe = by_asset(exposure_inputs.report(inputs))["Private Equity"]
    assert pe.upper.state == pe.lower.state == UNAVAILABLE and pe.upper.absent[0].reason == INVALID


def test_a_number_changed_after_reading_has_no_text(tmp_path):
    inputs = load_inputs(CONFIG, SAMPLE)
    inputs.policy.loc[2, "max_pct"] = 23.0
    pe = by_asset(exposure_inputs.report(inputs))["Private Equity"]
    assert pe.upper.absent[0].reason == NOT_EXACT


@pytest.mark.parametrize("line,text", [
    ("  max_asset_class_concentration_pct: 45.0", "45"), ("  max_asset_class_concentration_pct: 4.5e1", "45"),
    ("  max_asset_class_concentration_pct: 33.33333333333333333", "33.33333333333333333"),
    ("  max_asset_class_concentration_pct: '45'", "45")])
def test_the_concentration_limit_as_written(tmp_path, line, text):
    report = exposure_inputs.report(load_inputs(config(tmp_path, line), SAMPLE))
    assert report.concentration_pct.text == text


def test_a_yaml_spelling_that_is_not_decimal_is_not_exact(tmp_path):
    report = exposure_inputs.report(load_inputs(config(tmp_path, "  max_asset_class_concentration_pct: 0x2d"), SAMPLE))
    assert report.concentration_pct.reason == NOT_EXACT and by_asset(report)["Cash"].concentration.state == UNAVAILABLE


def test_the_server_keeps_the_concentration_limit_as_typed():
    settings = json_settings({**SETTINGS, "max_asset_class_concentration_pct": Decimal("33.33333333333333333")})
    assert settings["max_asset_class_concentration_pct"] == 33.333333333333336
    assert settings["max_asset_class_concentration_pct_written"] == "33.33333333333333333"
    status, body = run_engine(settings, files())
    assert status == 200


def test_a_written_text_that_does_not_match_its_number_is_refused(tmp_path):
    path = config(tmp_path, "  max_asset_class_concentration_pct: 45.0\n  max_asset_class_concentration_written: '50'")
    with pytest.raises(InputError, match="does not match"):
        load_inputs(path, SAMPLE)


def test_classification_is_unchanged_by_the_exact_reading(tmp_path):
    """The run output of the sample is identical whatever the percentages' spelling: the rules use the same floats."""
    from cio_agent.rules import allocations
    plain = load_inputs(CONFIG, SAMPLE)
    policy = (SAMPLE / "policy.csv").read_text(encoding="utf-8").replace("Private Equity,20,10,22", "Private Equity,2e1,1e1,2.2e1")
    spelled = load_inputs(CONFIG, copy_sample(tmp_path, policy=policy))
    assert allocations(plain) == allocations(spelled)


def test_the_bridge_is_the_only_reader_of_written_texts():
    for name in ("rules.py", "stress.py", "export.py", "briefing.py"):
        text = (ROOT / "src" / "cio_agent" / name).read_text(encoding="utf-8")
        assert ".written" not in text and "concentration_text" not in text, name
