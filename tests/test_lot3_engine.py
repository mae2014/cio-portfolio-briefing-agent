"""Contract 3.0, lot 3 exit tests on the engine (docs/CONTRACT-3.0-SPEC.md, section 11): groups 1, 6, 7, 12 and 13.

The engine writes 3.0.0; every output here is read back by both product validators (Python, and the browser module
under Node). Expected values are written by hand from the specification. Synthetic data only; temporary folders only.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
from lot3_books import SETTINGS, book

from cio_agent import contract_v3
from cio_agent.cli import main as engine
from cio_agent.loader import InputError, load_inputs
from cio_agent.server import CSV_FILES, run_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contract" / "tests"))
from v3_support import NODE, javascript_views, view  # noqa: E402

SAMPLE = ROOT / "data" / "sample"
CONFIG = ROOT / "config" / "example.yaml"
SMALL = [("Equity", "60", "60", "50", "70"), ("Cash", "40", "40", "30", "50")]


def views(docs: list[dict], tmp_path: Path) -> list[dict]:
    texts = [json.dumps(d).encode("utf-8") for d in docs]
    py = [view(contract_v3.validate_bytes(t)) for t in texts]
    if NODE:
        assert javascript_views(texts, tmp_path) == py
    return py


def engine_run(classes=SMALL, **kw) -> dict:
    settings, files = book(classes, **kw)
    status, body = run_engine(settings, files)
    assert status == 200, body
    return body["run"]


# ---------- group 1: undated inputs, input set, basis ----------
def test_g1_the_sample_without_declared_dates_names_its_four_undated_files(tmp_path):
    files = {n: (SAMPLE / n).read_text(encoding="utf-8") for n in CSV_FILES}
    status, body = run_engine({**SETTINGS, "liquidity_floor": "5000000", "source_dates": {}}, files)
    assert status == 200
    run = body["run"]
    undated = ["policy.csv", "liquidity.csv", "managers.csv", "compliance.csv"]
    rows = {i["file"]: i for i in run["inputs"]}
    for name in undated:
        assert (rows[name]["asOf"], rows[name]["asOfBasis"], rows[name]["freshness"], rows[name]["status"]) == \
            (None, "NOT_DECLARED", None, "UNDATED")
    assert (run["inputsCleared"], run["inputsClearanceCodes"]) == (False, ["INPUT_DATE_UNKNOWN"])
    assert run["economicExposure"] == {"status": "WITHHELD", "method": "evi-exposure/1", "measure": "CAPITAL_EXPOSURE",
                                       "additive": False, "currency": "USD", "codes": ["INPUT_DATE_UNKNOWN"]}
    [v] = views([run], tmp_path)
    assert (v["state"], v["codes"], v["failing"]) == ("BLOCKED_DATA_QUALITY", [], undated)
    computed = dict(zip([i["file"] for i in run["inputs"]], v["computed"]))
    assert all(computed[n] == "UNDATED" for n in undated) and computed["meta.json"] == "VERIFIED"
    assert "configSha256" not in run["manifest"]          # no pointer in a WITHHELD block
    # exit code 3 from the command line, and no exposure amount anywhere in the block
    out = tmp_path / "run.json"
    out.write_text(json.dumps(run), encoding="utf-8")
    assert contract_v3.main([str(out)]) == 3


def test_g1_the_briefing_of_a_withheld_review_carries_the_mark_and_no_exposure(tmp_path):
    files = {n: (SAMPLE / n).read_text(encoding="utf-8") for n in CSV_FILES}
    for lang, words in (("en", "exposure withheld: inputs not cleared"), ("fr", "exposition non affichée : données non validées")):
        status, body = run_engine({**SETTINGS, "liquidity_floor": "5000000", "language": lang,
                                   "source_dates": {"policy.csv": "2026-11-13"}}, files)
        assert status == 200
        assert f"> **BLOCKED_DATA_QUALITY** · INPUT_DATE_UNKNOWN · {words}" in body["briefing"]
        assert body["run"]["economicExposure"]["status"] == "WITHHELD"
        # the 2.2 facts the specification keeps are still there (section 4.2, O-3): weights and limits
        assert "Public Equity" in body["briefing"] and "35" in body["briefing"]
    dated = run_engine({**SETTINGS, "liquidity_floor": "5000000",
                        "source_dates": {n: "2026-11-13" for n in ("policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")}},
                       files)[1]
    assert "BLOCKED_DATA_QUALITY" not in dated["briefing"] and "INPUT_DATE_UNKNOWN" not in dated["briefing"]


def test_g1_a_manifest_naming_generated_is_refused_at_load(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(SAMPLE, data)
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    for name in manifest["files"]:
        m = json.loads(json.dumps(manifest))
        m["files"][name]["as_of_basis"] = "GENERATED"
        (data / "data_manifest.json").write_text(json.dumps(m), encoding="utf-8")
        with pytest.raises(InputError, match="as_of_basis of GENERATED: no manifest may"):
            load_inputs(CONFIG, data)


@pytest.mark.parametrize("name", ["policy.csv", "liquidity.csv", "managers.csv", "compliance.csv", "meta.json"])
def test_g1_file_basis_is_refused_outside_the_portfolio(tmp_path, name):
    data = tmp_path / "data"
    shutil.copytree(SAMPLE, data)
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    manifest["files"][name]["as_of_basis"] = "FILE"
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(InputError, match="FILE is allowed on portfolio.csv only"):
        load_inputs(CONFIG, data)


def test_g1_an_undated_entry_with_a_date_is_refused(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(SAMPLE, data)
    manifest = json.loads((data / "data_manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["liquidity.csv"]["as_of_basis"] = "NOT_DECLARED"       # as_of kept: an invented date
    (data / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(InputError, match="as_of is absent if and only if"):
        load_inputs(CONFIG, data)


def test_g1_the_server_never_writes_generated_and_its_meta_is_exempt_two_hours_after_the_cutoff(tmp_path, monkeypatch):
    import cio_agent.cli as cli
    seen = {}
    real = cli.load_inputs

    def spy(config, data_dir, **kw):
        seen["manifest"] = json.loads((Path(data_dir) / "data_manifest.json").read_text(encoding="utf-8"))
        seen["kw"] = kw
        return real(config, data_dir, **kw)

    monkeypatch.setattr(cli, "load_inputs", spy)
    settings, files = book(SMALL)
    # the cutoff two hours before the run's own time: the run is made now, long after 2026-11-13
    status, body = run_engine(settings, files)
    assert status == 200
    assert "GENERATED" not in json.dumps(seen["manifest"]) and seen["kw"]["generated_meta"] is True
    meta = next(i for i in body["run"]["inputs"] if i["file"] == "meta.json")
    assert (meta["asOfBasis"], meta["asOf"], meta["freshness"]) == ("GENERATED", body["run"]["manifest"]["generated"], None)
    report = contract_v3.validate(body["run"])
    assert report["state"] == "DATA_QUALITY_CLEARED"
    assert next(c for c in report["inputs"] if c["file"] == "meta.json")["freshness_status"] == "EXEMPT"


def test_g1_a_stale_or_future_dated_upload_is_refused_and_nothing_is_saved(tmp_path):
    from cio_agent.server import RequestError
    settings, files = book(SMALL)
    settings["source_dates"] = {**settings["source_dates"], "liquidity.csv": "2026-10-01"}
    status, body = run_engine(settings, files, tmp_path / "ws")
    assert status == 422 and "stale" in body["error"]
    settings["source_dates"]["liquidity.csv"] = "2026-11-14"     # refused by the form, before the engine
    with pytest.raises(RequestError, match="after the data cutoff"):
        run_engine(settings, files, tmp_path / "ws")
    assert not list((tmp_path / "ws").rglob("run_output.json"))


# ---------- group 6: NOT_CALCULATED at each bound ----------
def classes(n: int) -> list:
    """n classes, Cash first, all of value 1, targets summing to 100 exactly."""
    base = [("Cash", "1", "0", "0", "100")] + [(f"C{i:05d}", "1", "0", "0", "100") for i in range(1, n)]
    base[-1] = (base[-1][0], "1", "100", "0", "100")
    return base


@pytest.mark.parametrize("n, state", [(10_000, "CALCULATED"), (10_001, "NOT_CALCULATED")])
def test_g6_class_count_bound(tmp_path, n, state):
    run = engine_run(classes(n), cap="100")
    block = run["economicExposure"]
    assert block["status"] == state
    if state == "NOT_CALCULATED":
        assert set(block) == {"status", "method", "measure", "additive", "currency", "code"} and block["code"] == "TOO_MANY_CLASSES"
    assert contract_v3.validate(run)["state"] == "DATA_QUALITY_CLEARED"


@pytest.mark.parametrize("digits, state", [(255, "CALCULATED"), (256, "NOT_CALCULATED")])
def test_g6_market_value_text_bound(tmp_path, digits, state):
    """1 followed by 255 zeros is 256 code points; 1 followed by 256 zeros is 257 (section 4.1, VALUE_TOO_LONG)."""
    big = "1" + "0" * digits
    run = engine_run([("Equity", big, "60", "0", "100"), ("Cash", "40", "40", "0", "100")], cap="100")
    block = run["economicExposure"]
    assert block["status"] == state and (state == "CALCULATED" or block["code"] == "VALUE_TOO_LONG")
    assert views([run], tmp_path)[0]["state"] == "DATA_QUALITY_CLEARED"


@pytest.mark.parametrize("length, refused", [(200, False), (201, True)])
def test_g6_label_bound_is_refused_at_load_by_file_and_row(length, refused):
    name = "é" * length                                  # code points, not bytes
    settings, files = book([(name, "60", "60", "0", "100"), ("Cash", "40", "40", "0", "100")], cap="100")
    status, body = run_engine(settings, files)
    if refused:
        assert status == 422 and "portfolio.csv row 2" in body["error"] and "200" in body["error"]
    else:
        assert status == 200 and body["run"]["economicExposure"]["status"] == "CALCULATED"


@pytest.mark.parametrize("label", ["Equity\u200b", "Equity\ufeff", "Equ\u0007ity"])
def test_g6_a_label_with_a_control_or_format_character_is_refused(label):
    settings, files = book([(label, "60", "60", "0", "100"), ("Cash", "40", "40", "0", "100")], cap="100")
    status, body = run_engine(settings, files)
    assert status == 422 and "portfolio.csv row 2" in body["error"]


def test_g6_undated_and_too_many_classes_is_withheld_by_precedence(tmp_path):
    run = engine_run(classes(10_001), cap="100", undated=("managers.csv",))
    assert run["economicExposure"]["status"] == "WITHHELD"
    assert contract_v3.validate(run)["state"] == "BLOCKED_DATA_QUALITY"


def test_g6_a_currency_outside_the_list_refuses_the_run():
    for currency in ("XXX", "XTS", "ABC"):
        settings, files = book(SMALL)
        status, body = run_engine({**settings, "currency": currency}, files)
        assert status == 422 and "ISO 4217" in body["error"]
    settings, files = book(SMALL)
    assert run_engine({**settings, "currency": "XAF"}, files)[0] == 200       # a real code stays allowed


# ---------- group 7: the sample and every reference vector ----------
def test_g7_the_bundled_sample_replays_with_zero_difference(tmp_path):
    out = tmp_path / "out"
    assert engine(["--config", str(CONFIG), "--data-dir", str(SAMPLE), "--output", str(out / "briefing.md"),
                   "--run-output", str(out / "run_output.json")]) == 0
    run = json.loads((out / "run_output.json").read_text(encoding="utf-8"))
    assert run["contractVersion"] == "3.0.0" and run["economicExposure"]["status"] == "CALCULATED"
    [v] = views([run], tmp_path)
    assert (v["state"], v["codes"], v["warnings"]) == ("DATA_QUALITY_CLEARED", [], [])
    # the configuration file sets the cap here: its pointer and the file's SHA-256 (section 6.2)
    assert run["economicExposure"]["concentrationPct"]["pointer"] == {"setting": "config:monitoring.max_asset_class_concentration_pct"}
    assert run["manifest"]["configSha256"] == hashlib.sha256(CONFIG.read_bytes()).hexdigest()


VECTORS = json.loads((ROOT / "tests" / "reference" / "reference_vectors.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("vector", VECTORS, ids=[v["id"] for v in VECTORS])
def test_g7_every_reference_vector_replays_with_zero_difference(tmp_path, vector):
    """Each vector (total, value, minimum, maximum, cap -> upper, lower, concentration) as a book: the class, Cash at 1
    and one other class completing the total."""
    from decimal import Decimal
    total, held, low, high, cap = vector["inputs"]
    rest = Decimal(total) - Decimal(held) - 1
    run = engine_run([("X", held, low, low, high), ("Cash", "1", "0", "0", "100"),
                      ("Other", format(rest, "f"), format(100 - Decimal(low), "f"), "0", "100")], cap=cap)
    a = next(a for a in run["economicExposure"]["assets"] if a["asset"] == "X")
    assert [a["upper"]["amount"], a["lower"]["amount"], a["concentration"]["amount"]] == vector["expected"]
    assert run["economicExposure"]["portfolioTotal"]["amount"] == format(Decimal(total).normalize(), "f")
    [v] = views([run], tmp_path)
    assert (v["state"], v["codes"]) == ("DATA_QUALITY_CLEARED", [])


# ---------- group 12: text and number ----------
def test_g12_a_cap_whose_text_is_not_its_number_is_not_exact(tmp_path):
    """Run W: the form says 45.0, the configuration holds 45.0000000005. Not a refusal: NOT_EXACT, W10."""
    out, data = tmp_path / "out", tmp_path / "data"
    shutil.copytree(SAMPLE, data)
    config = tmp_path / "config.yaml"
    text = CONFIG.read_text(encoding="utf-8")
    import re
    text = re.sub(r"max_asset_class_concentration_pct:.*", "max_asset_class_concentration_pct: 45.0000000005\n"
                  "  max_asset_class_concentration_written: '45.0'", text)
    config.write_text(text, encoding="utf-8")
    assert engine(["--config", str(config), "--data-dir", str(data), "--output", str(out / "b.md"),
                   "--run-output", str(out / "r.json")]) == 0
    run = json.loads((out / "r.json").read_text(encoding="utf-8"))
    assert run["economicExposure"]["concentrationPct"] == {"reason": "NOT_EXACT",
                                                           "pointer": {"setting": "settings:max_asset_class_concentration_pct"}}
    assert all(a["concentration"] == {"state": "UNAVAILABLE", "reason": "NOT_EXACT"} for a in run["economicExposure"]["assets"])
    [v] = views([run], tmp_path)
    assert v["state"] == "DATA_QUALITY_CLEARED" and v["warnings"] == ["W10"]


def test_g12_a_csv_limit_beyond_fifteen_digits_is_read_exactly(tmp_path):
    """N-m2: 66.6666666666666667 is exported as float(text), not pandas' parse, and keeps its text."""
    run = engine_run([("Equity", "60", "60", "50", "66.6666666666666667"), ("Cash", "40", "40", "30", "50")], cap="100")
    p = next(p for p in run["policy"] if p["asset"] == "Equity")
    assert p["max"] == float("66.6666666666666667")
    a = next(a for a in run["economicExposure"]["assets"] if a["asset"] == "Equity")
    assert a["maximumPct"]["text"] == "66.6666666666666667"
    assert views([run], tmp_path)[0]["state"] == "DATA_QUALITY_CLEARED"


@pytest.mark.parametrize("low, high, reason, error", [
    ("1e-300", "100", "INVALID", "TOO_LONG"),
    ("50", "100.00000000000000001", "INVALID", "PERCENT_RANGE"),
    ("-1e-400", "100", "INVALID", "NEGATIVE"),
])
def test_g12_a_written_limit_that_cannot_be_used_is_refused_with_its_lexeme(tmp_path, low, high, reason, error):
    run = engine_run([("Equity", "60", "60", low, high), ("Cash", "40", "40", "0", "100")], cap="100")
    a = next(a for a in run["economicExposure"]["assets"] if a["asset"] == "Equity")
    operand = a["minimumPct"] if error in ("TOO_LONG", "NEGATIVE") else a["maximumPct"]
    assert (operand["reason"], operand["error"], operand["lexeme"]) == (reason, error, low if operand is a["minimumPct"] else high)
    assert views([run], tmp_path)[0]["state"] == "DATA_QUALITY_CLEARED"


def test_g12_limits_in_order_as_doubles_but_not_as_written_are_both_limit_order(tmp_path):
    run = engine_run([("Equity", "60", "30", "30.0000000000000001", "30.00000000000000005"), ("Cash", "40", "70", "0", "100")],
                     cap="100")
    a = next(a for a in run["economicExposure"]["assets"] if a["asset"] == "Equity")
    assert a["minimumPct"]["error"] == a["maximumPct"]["error"] == "LIMIT_ORDER"
    assert a["upper"] == {"state": "UNAVAILABLE", "reason": "INVALID"} and a["overlap"] is None
    assert views([run], tmp_path)[0]["state"] == "DATA_QUALITY_CLEARED"


# ---------- group 13: provenance and the source re-read ----------
def saved(tmp_path, classes=SMALL, policy_lines=None):
    settings, files = book(classes, policy_lines=policy_lines)
    status, body = run_engine(settings, files, tmp_path / "ws")
    assert status == 200, body
    folder = Path(body["savedTo"])
    return body["run"], folder, (folder / "run_output.json").read_bytes()


def test_g13_pointers_name_the_form_and_the_inputs(tmp_path):
    run, _, _ = saved(tmp_path)
    block = run["economicExposure"]
    assert block["concentrationPct"]["pointer"] == {"setting": "settings:max_asset_class_concentration_pct"}
    assert "configSha256" not in run["manifest"]
    files = {i["file"] for i in run["inputs"]}
    for a in block["assets"]:
        for key in ("marketValue", "minimumPct", "maximumPct"):
            assert a[key]["pointer"]["inputFile"] in files


def test_g13_a_blank_and_a_white_space_line_are_not_counted(tmp_path):
    lines = ["", "Equity,60,50,70", "   ", "Cash,40,30,50"]
    run, folder, raw = saved(tmp_path, policy_lines=lines)
    records = {a["asset"]: a["minimumPct"]["pointer"]["record"] for a in run["economicExposure"]["assets"]}
    assert records == {"Equity": 2, "Cash": 3}
    assert contract_v3.validate_bytes(raw, folder / "inputs")["sourceCheck"] == "MATCH"


def test_g13_the_saved_bytes_re_read_match_and_every_alteration_is_a_mismatch(tmp_path):
    run, folder, raw = saved(tmp_path)
    inputs = folder / "inputs"
    assert sorted(p.name for p in inputs.iterdir()) == sorted([*CSV_FILES, "meta.json", "data_manifest.json"])
    assert contract_v3.validate_bytes(raw)["sourceCheck"] == "NOT_RUN"
    good = contract_v3.validate_bytes(raw, inputs)
    assert (good["state"], good["sourceCheck"]) == ("DATA_QUALITY_CLEARED", "MATCH")

    def mismatch(change) -> None:
        copy = tmp_path / "copy"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(inputs, copy)
        doc = json.loads(raw)
        change(copy, doc)
        r = contract_v3.validate_bytes(json.dumps(doc).encode("utf-8"), copy)
        assert (r["state"], r["codes"], r["sourceCheck"], r["stage"]) == ("REJECTED", ["SOURCE_MISMATCH"], "MISMATCH", "9")

    def cell(copy, doc):            # one cell changed and its hash updated in the run file: the cell still differs
        p = copy / "portfolio.csv"
        p.write_bytes(p.read_bytes().replace(b"Equity,60,", b"Equity,61,"))
        next(i for i in doc["inputs"] if i["file"] == "portfolio.csv")["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    mismatch(cell)
    mismatch(lambda copy, doc: (copy / "policy.csv").write_bytes((copy / "policy.csv").read_bytes() + b"\n#"))
    mismatch(lambda copy, doc: (copy / "managers.csv").unlink())
    mismatch(lambda copy, doc: [p.unlink() for p in copy.iterdir()])

    def other_record(copy, doc):     # a pointer to the other record of the right column
        a = doc["economicExposure"]["assets"]
        a[0]["marketValue"]["pointer"]["record"], a[1]["marketValue"]["pointer"]["record"] = \
            a[1]["marketValue"]["pointer"]["record"], a[0]["marketValue"]["pointer"]["record"]
    mismatch(other_record)

    def omitted(copy, doc):          # a data record that no pointer names
        p = copy / "portfolio.csv"
        p.write_bytes(p.read_bytes() + b"Spare,0,0,0,2026-11-13\n")
        next(i for i in doc["inputs"] if i["file"] == "portfolio.csv")["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    mismatch(omitted)


def test_g13_a_withheld_review_never_matches(tmp_path):
    settings, files = book(SMALL, undated=("compliance.csv",))
    status, body = run_engine(settings, files, tmp_path / "ws")
    folder = Path(body["savedTo"])
    r = contract_v3.validate_bytes((folder / "run_output.json").read_bytes(), folder / "inputs")
    assert (r["state"], r["sourceCheck"]) == ("BLOCKED_DATA_QUALITY", "NOT_RUN")


def test_g13_line_endings_survive_the_save(tmp_path):
    """Windows round trip (R-M6): files with CRLF line endings are saved as the very bytes the engine hashed."""
    settings, files = book(SMALL)
    files = {k: v.replace("\n", "\r\n") for k, v in files.items()}
    status, body = run_engine(settings, files, tmp_path / "ws")
    assert status == 200
    folder = Path(body["savedTo"])
    assert (folder / "inputs" / "policy.csv").read_bytes() == files["policy.csv"].encode("utf-8")
    assert contract_v3.validate_bytes((folder / "run_output.json").read_bytes(), folder / "inputs")["sourceCheck"] == "MATCH"


@pytest.mark.parametrize("edit, path", [
    (lambda b: b["concentrationPct"].update(pointer={"inputFile": "policy.csv", "record": 2, "column": "max_pct"}),
     "economicExposure.concentrationPct.pointer"),
    (lambda b: b["assets"][0]["maximumPct"].update(pointer={"inputFile": "portfolio.csv", "record": 2, "column": "max_pct"}),
     None),
    (lambda b: b["assets"][1]["marketValue"]["pointer"].update(record=b["assets"][0]["marketValue"]["pointer"]["record"]),
     "economicExposure.assets"),
])
def test_g13_a_pointer_out_of_place_is_rejected(tmp_path, edit, path):
    run = engine_run()
    edit(run["economicExposure"])
    [v] = views([run], tmp_path)
    assert (v["state"], v["codes"]) == ("REJECTED", ["POINTER"])
    assert path is None or path in v["paths"]


def test_known_limit_an_unsigned_register_is_not_bound_to_the_run_file(tmp_path):
    """Recorded limit, not a rule (the binding, CONTENT, belongs to the signed register, lot 6). After an APPROVE, the
    saved run file replaced by another cleared 3.0.0 file with the same items: nothing is reported. Replaced by a 2.2
    file: the approval reads APPROVED_UNDER_2X and verify still passes. If this test fails, the limit is gone: update
    the records (PROJECT_CONTEXT, lot 3 evidence) rather than the test."""
    import time

    from cio_agent import decisions, integrity
    from cio_agent.server import review_items
    ws = tmp_path / "ws"
    a = Path(run_engine(*book(SMALL), ws)[1]["savedTo"])
    time.sleep(1.1)                                       # run ids are to the second
    b = Path(run_engine(*book([("Equity", "61", "60", "50", "70"), ("Cash", "39", "40", "30", "50")]), ws)[1]["savedTo"])
    folder, items = review_items(ws, a.name)
    assert set(review_items(ws, b.name)[1]) == set(items)
    decisions.append_decision(folder, {"item": sorted(items)[0], "decision": "APPROVE", "author": "Synthetic Evaluator",
                                       "comment": ""}, set(items))
    shutil.copy(b / "run_output.json", a / "run_output.json")
    r = integrity.check_workspace(ws)
    assert (r["ok"], r["verify_ok"], r["ineligible"]) == (True, True, [])
    shutil.copy(ROOT / "frontend" / "frozen" / "run_output-2.2.0.json", a / "run_output.json")
    r = integrity.check_workspace(ws)
    assert (r["ok"], r["verify_ok"], [i["code"] for i in r["ineligible"]]) == (True, True, ["APPROVED_UNDER_2X"])
