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


def approve_and_defer(folder: Path) -> tuple[int, dict, int]:
    """APPROVE then DEFER on a saved review, through the local application's HTTP route (lot 2's gate)."""
    import http.client
    import threading

    from cio_agent.server import make_server
    srv = make_server(0, folder.parents[1])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        item = json.loads((folder / "run_output.json").read_text(encoding="utf-8"))["reviewQueue"][0]["id"]
        out = []
        for decision in ("APPROVE", "DEFER"):
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=30)
            body = {"item": item, "decision": decision, "author": "Synthetic Evaluator", "comment": "Evidence pending"}
            conn.request("POST", f"/api/reviews/{folder.name}/decisions", json.dumps(body),
                         {"Content-Type": "application/json", "Host": f"127.0.0.1:{srv.server_address[1]}"})
            r = conn.getresponse()
            out.append((r.status, json.loads(r.read())))
        return out[0][0], out[0][1], out[1][0]
    finally:
        srv.shutdown()
        srv.server_close()


def withheld_and_named(body: dict, undated: list[str]) -> None:
    """Contract 3.0 (section 3.4, M3): an undated input no longer stops the run; the review is written, marked, its
    exposure withheld, and the undated files named."""
    from cio_agent import contract_v3
    run = body["run"]
    got = inputs_of(body)
    for name in undated:
        assert (got[name]["asOf"], got[name]["asOfBasis"], got[name]["freshness"], got[name]["status"]) == \
            (None, "NOT_DECLARED", None, "UNDATED")
    assert (run["inputsCleared"], run["inputsClearanceCodes"]) == (False, ["INPUT_DATE_UNKNOWN"])
    assert run["economicExposure"]["status"] == "WITHHELD" and set(run["economicExposure"]) == {
        "status", "method", "measure", "additive", "currency", "codes"}          # no operand, no amount
    report = contract_v3.validate(run)
    assert (report["state"], report["codes"], report["failing_inputs"]) == ("BLOCKED_DATA_QUALITY", [], undated)


def test_undeclared_files_are_not_presented_as_recent():
    # Contract 3.0 (section 3.4, M3) replaces C-1: the undated files are exported UNDATED, with no date, and the review
    # is marked BLOCKED_DATA_QUALITY; they are never exported as received at the cutoff.
    status, body = run({"source_dates": {}})
    assert status == 200
    withheld_and_named(body, ["policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"])
    status, body = run()
    assert status == 200
    got, policy = inputs_of(body), body["run"]["validationPolicy"]
    for name in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"):
        assert got[name]["status"] == "VERIFIED" and "date declared by the user" in got[name]["source"]
    assert got["portfolio.csv"]["status"] == "VERIFIED" and "valuation_asof" in got["portfolio.csv"]["source"]
    assert "freshnessAppliesTo" not in policy       # contract 3.0 has no such field (section 3.3)


@pytest.mark.parametrize("missing", UNDATED_FILES)
def test_each_undated_file_is_named_and_its_review_marked(missing, tmp_path):
    """One undated required input is enough: the review is saved, marked and its exposure withheld; it cannot be
    approved, and a DEFER can still be recorded."""
    dates = {k: v for k, v in declared("2026-11-13").items() if k != missing}
    status, body = run_engine({**SETTINGS, "source_dates": dates}, files(), tmp_path / "ws")
    assert status == 200 and body["savedTo"]
    withheld_and_named(body, [missing])
    approve, answer, defer = approve_and_defer(Path(body["savedTo"]))
    assert (approve, answer["code"], defer) == (409, "REVIEW_NOT_CLEARED", 201)


def test_a_blank_declared_date_leaves_the_file_undated(tmp_path):
    status, body = run_engine({**SETTINGS, "source_dates": {**declared("2026-11-13"), "managers.csv": ""}}, files(),
                              tmp_path / "ws")
    assert status == 200
    withheld_and_named(body, ["managers.csv"])
    approve, answer, defer = approve_and_defer(Path(body["savedTo"]))
    assert (approve, answer["code"], defer) == (409, "REVIEW_NOT_CLEARED", 201)


def test_an_undated_manifest_entry_gives_a_marked_review_on_the_command_line(tmp_path, capsys):
    """Outside the local application too: a manifest entry NOT_DECLARED, without as_of, is exported undated and the
    3.0 validator gives BLOCKED_DATA_QUALITY (exit 3). The same entry still holding an as_of is refused by the loader."""
    from cio_agent import contract_v3
    from cio_agent.cli import main as engine
    data = copy_sample(tmp_path)
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["liquidity.csv"]["as_of_basis"] = "NOT_DECLARED"
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp_path / "out"
    args = ["--config", str(CONFIG), "--data-dir", str(data), "--output", str(out / "briefing.md"),
            "--run-output", str(out / "run_output.json")]
    assert engine(args) != 0 and not (out / "run_output.json").exists()      # as_of kept: an invented date, refused
    assert "as_of is absent if and only if as_of_basis is NOT_DECLARED" in capsys.readouterr().err
    del manifest["files"]["liquidity.csv"]["as_of"]
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert engine(args) == 0
    run_file = json.loads((out / "run_output.json").read_text(encoding="utf-8"))
    entry = next(i for i in run_file["inputs"] if i["file"] == "liquidity.csv")
    assert (entry["asOf"], entry["status"]) == (None, "UNDATED")
    assert contract_v3.main([str(out / "run_output.json")]) == 3


def test_the_exporter_writes_an_undated_record_without_a_date(tmp_path, monkeypatch):
    """Should an undated record reach the exporter, it is written UNDATED with no date, and no other field of that input
    carries a date made up for it (never the cutoff, never the time of receipt)."""
    import re

    from cio_agent import export
    from cio_agent.cli import main as engine
    real = export.validate_manifest

    def undated(data_dir, settings, **kw):
        manifest = real(data_dir, settings, **kw)
        manifest.files["policy.csv"] = manifest.files["policy.csv"].model_copy(update={"as_of_basis": "NOT_DECLARED",
                                                                                       "as_of": None})
        return manifest
    monkeypatch.setattr(export, "validate_manifest", undated)
    out = tmp_path / "out"
    assert engine(["--config", str(CONFIG), "--data-dir", str(copy_sample(tmp_path)), "--output", str(out / "briefing.md"),
                   "--run-output", str(out / "run_output.json")]) == 0
    run_file = json.loads((out / "run_output.json").read_text(encoding="utf-8"))
    entry = next(i for i in run_file["inputs"] if i["file"] == "policy.csv")
    assert (entry["asOf"], entry["asOfBasis"], entry["freshness"], entry["status"]) == (None, "NOT_DECLARED", None, "UNDATED")
    date = re.compile(r"\d{4}-\d{2}-\d{2}")
    assert not [k for k, v in entry.items() if isinstance(v, str) and date.search(v)]
    assert run_file["inputsClearanceCodes"] == ["INPUT_DATE_UNKNOWN"]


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


def test_the_contract_validators_clear_the_dated_files():
    from cio_agent import contract_v3
    result = contract_v3.validate(run()[1]["run"])          # lot 3: the engine writes 3.0.0
    checks = {c["file"]: c for c in result["inputs"]}
    assert (result["state"], result["codes"], result["warning_codes"]) == ("DATA_QUALITY_CLEARED", [], [])
    assert checks["policy.csv"]["computed_status"] == "VERIFIED" and checks["portfolio.csv"]["computed_status"] == "VERIFIED"
    assert all(c["freshness_status"] in ("PASS", "EXEMPT") for c in checks.values())
    assert checks["meta.json"]["freshness_status"] == "EXEMPT"      # written by the local application (GENERATED)


def test_the_2_2_validators_clear_the_dated_2_2_0_files():   # undated files no longer reach them (C-1)
    """As before lot 3, on the 2.2.0 output of the engine at f7b9615 for the same files (frozen, not a release)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("validate_contract", ROOT / "contract" / "validate_contract.py")
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    frozen = json.loads((ROOT / "contract" / "cases" / "history" / "evi001d-dated-2.2.0.json").read_text(encoding="utf-8"))
    result = contract.validate(frozen)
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
