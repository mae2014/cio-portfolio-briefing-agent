"""Lot 3 corrective commit (owner's answer of 31 December 2026, « Oui, corrige-le »): three inputs on which the engine
of f7ec3b5 wrote a file its own validator refuses, or failed with a trace, found by the coordinating session's
counter-review (evidence/lot-3/counter-review/).

1. A liquidity floor of 0: C07 asks for a floor above 0. Refused before anything is written, by the loader (command
   line and server) and by the setup page, with existing messages.
2. One byte order mark at the head of portfolio.csv or policy.csv: the loader reads it as absent (pandas), the source
   re-read did not, so the same file was cleared without the data folder and rejected with it. One mark is now read as
   absent on both sides (A2, section 17.2); two are refused by the loader, as before.
3. A total or a cash path beyond the largest double: refused by the loader, with no trace and no file.

Every test goes to the written file and its re-reading by the 3.0 validator, with and without the data folder, or to
the refusal with no file. Each of them fails on f7ec3b5 (evidence/lot-3/corrective/before.txt). Everything is
synthetic.
"""

from __future__ import annotations

import contextlib
import io
import json
import threading
from pathlib import Path

import pytest
from lot3_books import book
from test_evi001d import copy_sample
from test_plain_ui import browser  # noqa: F401  (fixture)

from cio_agent import contract_v3 as v3
from cio_agent.cli import main as engine
from cio_agent.server import CSV_FILES, run_engine

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "example.yaml"
BOM = "\ufeff"
BIG = "1" + "0" * 308                      # 1e308 written in full: one is accepted, two make an infinite total
NEAR = "1" + "0" * 307


def two(cash: str = "40", equity: str = "60") -> list[tuple[str, str, str, str, str]]:
    return [("Equity", equity, "60", "0", "100"), ("Cash", cash, "40", "0", "100")]


def liquidity(*flows: tuple[str, str]) -> str:
    from datetime import date, timedelta
    return "period,expected_inflows,expected_outflows,notes\n" + "".join(
        f"{date(2026, 11, 20) + timedelta(days=i)},{inflow},{outflow},none\n" for i, (inflow, outflow) in enumerate(flows))


def saved(workspace: Path) -> list[Path]:
    return sorted(workspace.rglob("run_output.json")) if workspace.exists() else []


def served_and_reread(settings: dict, files: dict, workspace: Path) -> dict:
    """The run the server saves, re-read by the 3.0 validator without and with its saved inputs: the same verdict."""
    status, body = run_engine(settings, files, workspace)
    assert status == 200, body
    folder = Path(body["savedTo"])
    raw = (folder / "run_output.json").read_bytes()
    alone, with_data = v3.validate_bytes(raw), v3.validate_bytes(raw, folder / "inputs")
    assert alone["state"] in ("DATA_QUALITY_CLEARED", "BLOCKED_DATA_QUALITY"), alone
    assert (with_data["state"], with_data["codes"]) == (alone["state"], alone["codes"]), (alone, with_data)
    assert with_data["sourceCheck"] in ("MATCH", "NOT_RUN")
    return with_data


def refused_by_the_server(settings: dict, files: dict, workspace: Path, message: str) -> None:
    status, body = run_engine(settings, files, workspace)
    assert (status, body.get("ok")) == (422, False), body
    assert message in body["error"] and "Traceback" not in json.dumps(body)
    assert saved(workspace) == []


def command_line(tmp_path: Path, data: Path, config: Path = CONFIG) -> tuple[int, str, Path]:
    out, err = tmp_path / "out", io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        code = engine(["--config", str(config), "--data-dir", str(data), "--output", str(out / "briefing.md"),
                       "--run-output", str(out / "run_output.json")])
    return code, err.getvalue(), out / "run_output.json"


def cli_refused(tmp_path: Path, data: Path, message: str, config: Path = CONFIG) -> None:
    code, err, run = command_line(tmp_path, data, config)
    assert code == 2 and f"ERROR: {message}" in err and "Traceback" not in err, err
    assert not run.exists()


def cli_reread(tmp_path: Path, data: Path) -> dict:
    code, err, run = command_line(tmp_path, data)
    assert code == 0, err
    raw = run.read_bytes()
    alone, with_data = v3.validate_bytes(raw), v3.validate_bytes(raw, data)
    assert alone["state"] == "DATA_QUALITY_CLEARED", alone
    assert (with_data["state"], with_data["codes"], with_data["sourceCheck"]) == (alone["state"], alone["codes"], "MATCH")
    return with_data


def floor_config(tmp_path: Path, written: str) -> Path:
    text = CONFIG.read_text(encoding="utf-8")
    old = next(line for line in text.splitlines() if "liquidity_floor:" in line)
    path = tmp_path / "config.yaml"
    path.write_text(text.replace(old, f"  liquidity_floor: {written}"), encoding="utf-8")
    return path


# ---------- 1. a liquidity floor of 0 ----------

ZEROS = ["0", "0.0", "-0", "00", "0.000", "-0.00"]


@pytest.mark.parametrize("floor", ZEROS)
def test_a_floor_of_zero_is_refused_by_the_server_and_nothing_is_saved(tmp_path, floor):
    settings, files = book(two(), floor=floor)
    refused_by_the_server(settings, files, tmp_path / "ws", "Invalid monitoring thresholds")


@pytest.mark.parametrize("floor", ["0", "0.0", "-0", "0.000"])
def test_a_floor_of_zero_is_refused_by_the_command_line_and_no_file_is_written(tmp_path, floor):
    cli_refused(tmp_path, copy_sample(tmp_path), "Invalid monitoring thresholds", floor_config(tmp_path, floor))


@pytest.mark.parametrize("floor", ["0.5", "0.01", "0.000000001", "1", "1" + "0" * 15, BIG])
def test_a_floor_above_zero_is_written_and_cleared_with_and_without_the_data(tmp_path, floor):
    served_and_reread(*book(two(), floor=floor), tmp_path / "ws")


def test_a_negative_or_absent_floor_keeps_its_refusal(tmp_path):
    from cio_agent.server import RequestError
    settings, files = book(two(), floor="-1")
    with pytest.raises(RequestError, match="Setting out of range: liquidity_floor"):
        run_engine(settings, files, tmp_path / "ws")
    data = copy_sample(tmp_path)
    cli_refused(tmp_path, data, "Invalid monitoring thresholds", floor_config(tmp_path, "-1"))
    text = "\n".join(line for line in CONFIG.read_text(encoding="utf-8").splitlines() if "liquidity_floor:" not in line)
    (tmp_path / "none.yaml").write_text(text + "\n", encoding="utf-8")
    cli_refused(tmp_path, data, "Missing required config field: monitoring.liquidity_floor", tmp_path / "none.yaml")
    assert saved(tmp_path / "ws") == []


def test_the_setup_page_does_not_offer_a_floor_of_zero(browser, tmp_path):  # noqa: F811
    """At f7ec3b5 a floor of 0 was "odd" (below 0.1 % of the portfolio): its confirmation box let the run start. It is
    now not a floor: no confirmation, the run button stays off, and the existing note asks for the cash floor."""
    from analyst_helpers import FakeProvider

    from cio_agent.server import make_server
    server = make_server(0, tmp_path / "ws", provider=FakeProvider())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
    try:
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/?notour")
        page.wait_for_selector(".su")
        _, files = book(two())
        page.evaluate("fs => setupAddFiles(Object.entries(fs).map(([n, t]) => new File([t], n)))", files)
        page.fill("[name=institution]", "Lot 3 Test Office (synthetic)")
        for typed, unit in (("0", "1"), ("0.000", "1"), ("0", "1000000")):
            page.select_option("[name=floor_unit]", unit)
            page.fill("[name=liquidity_floor]", typed)
            assert page.locator("[name=floor_ok]").count() == 0, typed
            assert page.is_disabled("#su-run"), typed
            assert "Add the institution and the cash floor." in page.inner_text(".su-run"), typed
            assert page.evaluate("floorOdd()") is False
        page.select_option("[name=floor_unit]", "1")
        page.fill("[name=liquidity_floor]", "0.05")              # above 0, below 0.1 % of 100: odd, confirmed, then runs
        assert page.locator("[name=floor_ok]").count() == 1 and page.is_disabled("#su-run")
        page.check("[name=floor_ok]")
        assert page.is_enabled("#su-run")
        assert saved(tmp_path / "ws") == []
    finally:
        page.context.close()
        server.shutdown()


# ---------- 2. one byte order mark ----------

@pytest.mark.parametrize("name", CSV_FILES)
def test_one_leading_mark_gives_the_same_verdict_with_and_without_the_data(tmp_path, name):
    text = (ROOT / "data" / "sample" / name).read_text(encoding="utf-8")
    data = copy_sample(tmp_path, **{name[:-4]: BOM + text})
    assert (data / name).read_bytes()[:4] == b"\xef\xbb\xbf" + text.encode()[:1]
    cli_reread(tmp_path, data)


@pytest.mark.parametrize("name", CSV_FILES)
def test_two_leading_marks_are_refused_and_no_file_is_written(tmp_path, name):
    text = (ROOT / "data" / "sample" / name).read_text(encoding="utf-8")
    first = text.split(",")[0]
    cli_refused(tmp_path, copy_sample(tmp_path, **{name[:-4]: BOM * 2 + text}), f"{name} missing columns: {first}")


@pytest.mark.parametrize("name", ["portfolio.csv", "policy.csv"])
def test_one_leading_mark_through_the_server_is_saved_as_sent_and_matches(tmp_path, name):
    settings, files = book(two())
    files = {**files, name: BOM + files[name]}
    report = served_and_reread(settings, files, tmp_path / "ws")
    assert report["sourceCheck"] == "MATCH"
    folder = saved(tmp_path / "ws")[0].parent
    assert (folder / "inputs" / name).read_bytes().startswith(b"\xef\xbb\xbfasset_class,")


def test_the_source_reading_drops_one_mark_and_keeps_a_second():
    assert v3._records(b"\xef\xbb\xbfasset_class,x\nCash,1\n") == (["asset_class", "x"], [["Cash", "1"]])
    assert v3._records(b"\xef\xbb\xbf\xef\xbb\xbfasset_class,x\nCash,1\n")[0] == ["\ufeffasset_class", "x"]
    assert v3._records(b"asset_class,x\nCash,1\n") == (["asset_class", "x"], [["Cash", "1"]])


# ---------- 3. beyond the largest double ----------

BEYOND = {
    "two market values of 1e308": (two(cash=BIG, equity=BIG), None, "portfolio.market_value"),
    "three market values of 1e308": ([("Equity", BIG, "30", "0", "100"), ("Bonds", BIG, "30", "0", "100"),
                                      ("Cash", BIG, "40", "0", "100")], None, "portfolio.market_value"),
    "two inflows of 1e308": (two(), liquidity((BIG, "0"), (BIG, "0")), "liquidity.expected_inflows"),
    "eighteen inflows of 1e307": (two(), liquidity(*[(NEAR, "0")] * 18), "liquidity.expected_inflows"),
    "two outflows of 1e308": (two(), liquidity(("0", BIG), ("0", BIG)), "liquidity.expected_outflows"),
    "a cash of 1e308 and an inflow of 1e308": (two(cash=BIG), liquidity((BIG, "0")), "liquidity.expected_inflows"),
}


@pytest.mark.parametrize("case", BEYOND, ids=list(BEYOND))
def test_a_sum_beyond_the_largest_double_is_refused_with_no_trace_and_no_file(tmp_path, case):
    classes, flows, column = BEYOND[case]
    settings, files = book(classes, cap="100")
    if flows:
        files["liquidity.csv"] = flows
    refused_by_the_server(settings, files, tmp_path / "ws", f"{column}: missing or infinite number")


def test_a_funding_gap_beyond_the_largest_double_is_refused(tmp_path):
    """A floor of 1e308 and an outflow of 1e308 from a cash of 40: the gap is 2e308 less 40."""
    settings, files = book(two(), floor=BIG)
    files["liquidity.csv"] = liquidity(("0", BIG))
    refused_by_the_server({**settings, "standard_stress": False}, files, tmp_path / "ws",
                          "liquidity.expected_outflows: missing or infinite number")


def test_a_sum_beyond_the_largest_double_is_refused_by_the_command_line(tmp_path):
    lines = (ROOT / "data" / "sample" / "portfolio.csv").read_text(encoding="utf-8").splitlines()
    rows = [line.split(",") for line in lines[1:3]]
    for row in rows:
        row[1] = BIG
    data = copy_sample(tmp_path, portfolio="\n".join([lines[0], *(",".join(r) for r in rows), *lines[3:]]) + "\n")
    cli_refused(tmp_path, data, "portfolio.market_value: missing or infinite number")


NEIGHBOURS = {
    "one market value of 1e308": (two(equity=BIG), None),
    "1e308 and 1e307": (two(cash=NEAR, equity=BIG), None),
    "an inflow then an outflow of 1e308": (two(), liquidity((BIG, "0"), ("0", BIG))),
    "one outflow of 1e308, stressed x1.5": (two(), liquidity(("0", BIG))),
    "seventeen inflows of 1e307": (two(), liquidity(*[(NEAR, "0")] * 17)),
    "a cash of 0": (two(cash="0", equity="100"), None),
    "limits at 0 and 100": ([("Equity", "100", "100", "100", "100"), ("Cash", "0", "0", "0", "0")], None),
    "amounts of 1e-9": (two(cash="0.000000001", equity="0.000000001"), None),
}


@pytest.mark.parametrize("case", NEIGHBOURS, ids=list(NEIGHBOURS))
def test_the_neighbouring_extremes_are_written_and_cleared_with_and_without_the_data(tmp_path, case):
    classes, flows = NEIGHBOURS[case]
    settings, files = book(classes, cap="100")
    if flows:
        files["liquidity.csv"] = flows
    served_and_reread(settings, files, tmp_path / "ws")


# ---------- tests and documentation commit (owner, 1 January 2027, « Oui, reprends »): the stress paths ----------
# Found by the counter-review of the corrective commit. An amount that stays in range on the base path but leaves it
# under the standard stress (outflows x1.5). With check_double_range reduced to the base path (`paths[:1]`) the two
# refusal tests fail (evidence/lot-4/commit-A/mutation-stress.txt); without stress the same books are written and
# cleared, with and without the data folder.

STRESSED = {
    "one outflow of 1.5e308": liquidity(("0", "15" + "0" * 307)),
    "two outflows of 6e307": liquidity(("0", "6" + "0" * 307), ("0", "6" + "0" * 307)),
}


@pytest.mark.parametrize("case", STRESSED, ids=list(STRESSED))
def test_an_outflow_that_leaves_the_range_only_under_stress_is_refused(tmp_path, case):
    settings, files = book(two(), cap="100")
    files["liquidity.csv"] = STRESSED[case]
    refused_by_the_server({**settings, "standard_stress": True}, files, tmp_path / "ws",
                          "liquidity.expected_outflows: missing or infinite number")


@pytest.mark.parametrize("case", STRESSED, ids=list(STRESSED))
def test_the_same_outflow_without_stress_is_written_and_cleared(tmp_path, case):
    settings, files = book(two(), cap="100")
    files["liquidity.csv"] = STRESSED[case]
    served_and_reread({**settings, "standard_stress": False}, files, tmp_path / "ws")
