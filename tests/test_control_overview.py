"""Proof on an existing text: the Overview headline, as sourced text, passes the Control and equals what is displayed."""

from __future__ import annotations

import copy
import json
import os
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from cio_agent.control import control_text
from cio_agent.overview_summary import overview_headline
from cio_agent.sourced import SourceError, _fixed2, _whole

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "frontend" / "index.html"
OFFLINE = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"


def load(name):
    return json.loads((ROOT / "contract" / "examples" / name).read_text(encoding="utf-8"))


def variant(change):
    run = copy.deepcopy(load("valid_with_findings.json"))
    change(run)
    return run


def only_liquidity(d):
    for p in d["policy"]:
        p["status"] = "OK"


def many(d):
    for p in d["policy"][:2]:
        p["status"] = "BREACH"
    d["policy"][3]["concentrationStatus"] = "BREACH"
    d["exceptions"] += [{**e, "id": "CMP-OTHER"} for e in d["exceptions"] if e["materiality"] == "HIGH"]


def lower_case_concentration(d):
    only_liquidity(d)
    d["policy"][0].update(concentrationStatus="BREACH", asset="credit fund 2 (A & B's)")


def only_compliance(d):
    only_liquidity(d)
    for item in d["liquidity"]:
        item["status"] = "OK"


CASES = {
    "sample": variant(lambda d: None), "no findings": load("zero_exceptions.json"), "only liquidity": variant(only_liquidity),
    "several of each": variant(many), "lower-case name first": variant(lower_case_concentration), "only compliance": variant(only_compliance),
}


def accepted_headline(run, tmp_path):
    folder = tmp_path / run["reporting"]["runId"]
    folder.mkdir()
    (folder / "run_output.json").write_text(json.dumps(run), encoding="utf-8")
    result = control_text(overview_headline(run), folder, "overview-headline")
    assert result.accepted, result.violations
    return result.text


def test_sample_headline_text(tmp_path):
    assert accepted_headline(CASES["sample"], tmp_path) == (
        "Requires Investment Committee review\nPrivate Equity outside its permitted range; projected cash below the 5.00M floor "
        "from 17 Nov; 1 high-materiality compliance item.")


@pytest.mark.parametrize("name", [n for n in CASES])
def test_source_text_contains_no_figure_outside_references(name):
    assert not re.search(r"\d", re.sub(r"\{\{[^{}]*\}\}", "", overview_headline(CASES[name])))


@pytest.fixture(scope="module")
def page():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            exe = os.environ.get("CIO_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox", OFFLINE]) if exe else p.chromium.launch(args=[OFFLINE])
        except Exception as exc:
            pytest.skip(f"No Chromium available: {exc}")
        pg = b.new_page()
        pg.goto(f"{PAGE.as_uri()}?sample&notour")
        pg.wait_for_selector("section.summary .s")
        yield pg
        b.close()


@pytest.mark.parametrize("name", [n for n in CASES])
def test_headline_equals_the_displayed_text_character_for_character(page, tmp_path, name):
    shown = page.evaluate("""run => { DB = run; render(); const s = document.querySelector('section.summary');
        return s.querySelector('.k').textContent + '\\n' + s.querySelector('.s').textContent; }""", CASES[name])
    assert accepted_headline(CASES[name], tmp_path) == shown


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_number_formats_agree_with_the_interface():
    """Every value that is not refused is written exactly as JavaScript writes it."""
    rnd = random.Random(8)
    values = [0.0, -0.0, 0.005, -0.005, 0.125, 0.375, -0.125, 2.675, 1.005, 0.5, 1.5, 2.5, -0.4, -0.5, -1.5, 999.995, 1234567.5, -1234566.5, 5e6]
    values += [rnd.uniform(-1e3, 1e3) for _ in range(1500)] + [rnd.uniform(-1e11, 1e11) for _ in range(1500)]
    values += [rnd.randrange(-10**6, 10**6) / 8 for _ in range(1500)] + [rnd.randrange(-10**9, 10**9) / 2 for _ in range(500)]
    script = "const v=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(v.map(x=>[x.toFixed(2),Math.round(x).toLocaleString('en-US')])))"
    out = json.loads(subprocess.run(["node", "-e", script], input=json.dumps(values), capture_output=True, text=True, check=True).stdout)
    written = 0
    for value, expected in zip(values, out):
        for function, js in zip((_fixed2, _whole), expected):
            try:
                assert function(value) == js, value
                written += 1
            except SourceError as exc:
                assert exc.code == "AMBIGUOUS_ROUNDING"
    assert written > len(values)
