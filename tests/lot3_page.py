"""Lot 3, option A: what every page test that used to display a fresh engine run asserts now (coordinating session's
condition F). The engine writes 3.0.0, which this page checks and never displays until lot 4, so each such test asserts:
the lot 1 sentence is shown; the run is saved, listed, and its bytes on disk are those the server gives back; the run
(DB), source, decisions and Analyst state of whatever was open are unchanged; no page error (each test's own check)."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "frontend" / "frozen" / "run_output-2.2.0.json"
OLD = "20261229T100822Z-caf9866cd593"          # the frozen 2.2.0 run's id
SENTENCE = "3.0.0: DATA_QUALITY_CLEARED. Checked by the 3.0 rules; this version does not display 3.0 reviews yet."
IDS = "() => [...new Set([...document.querySelectorAll('[data-open-review]')].map(b => b.dataset.openReview))]"
FAILED = ("Checks failed", "Compare the file with its template.", "Contrôles échoués", "Comparez le fichier avec son modèle.")


def held(p) -> dict:
    """The run, source, decisions and Analyst state the page holds, whatever is open (nothing, in an empty workspace)."""
    return p.evaluate("""async () => {
        const id = (typeof DB === 'object' && DB && DB.reporting) ? DB.reporting.runId : null;
        const dec = id ? await fetch('/api/reviews/' + id + '/decisions').then(r => r.ok ? r.text() : String(r.status)) : null;
        return {db: JSON.stringify(typeof DB === 'object' ? DB : null), source: JSON.stringify(typeof SOURCE === 'undefined' ? null : SOURCE),
                analyst: JSON.stringify(typeof AN === 'undefined' ? null : AN), decisions: dec};
    }""")


def run_not_shown(p, ws: Path, listed: list[str], before: dict, state: str = "DATA_QUALITY_CLEARED") -> str:
    """After a click on "Start review" whose run is 3.0.0: returns the new run id once every condition holds."""
    p.wait_for_selector(".su-notshown", timeout=30000)
    block = p.inner_text(".su-notshown")
    assert SENTENCE.replace("DATA_QUALITY_CLEARED", state) in block, block
    assert not any(w in p.inner_text("#main") for w in FAILED)
    assert p.evaluate("MODE") == "setup"
    now = p.evaluate(IDS)
    assert len(now) == len(listed) + 1 and set(listed) < set(now)
    new_id = (set(now) - set(listed)).pop()
    raw = (ws / "reviews" / new_id / "run_output.json").read_bytes()
    served = p.evaluate(f"fetch('/api/reviews/{new_id}').then(r => r.json()).then(j => JSON.stringify(j.run))")
    assert json.loads(raw) == json.loads(served) and json.loads(raw)["contractVersion"] == "3.0.0"
    assert held(p) == before
    return new_id


def save_frozen(ws: Path, institution: str = "Test Foundation") -> None:
    """Save the frozen 2.2.0 review in a workspace, its exact bytes and the sample's files (its hashes match them)."""
    folder = ws / "reviews" / OLD
    (folder / "inputs").mkdir(parents=True)
    (folder / "run_output.json").write_bytes(FROZEN.read_bytes())
    (folder / "briefing.md").write_text("Frozen 2.2.0 review (synthetic).\n", encoding="utf-8")
    (folder / "settings.json").write_text(json.dumps({"institution": institution}), encoding="utf-8")
    for name in ("portfolio.csv", "policy.csv", "liquidity.csv", "managers.csv", "compliance.csv", "meta.json",
                 "data_manifest.json"):
        (folder / "inputs" / name).write_bytes((ROOT / "data" / "sample" / name).read_bytes())


def open_from_list(p, run_id: str = OLD) -> None:
    p.click(f"[data-open-review='{run_id}']")
    p.wait_for_function(f"() => MODE === 'app' && DB.reporting.runId === '{run_id}'")
    p.wait_for_selector("#prep", timeout=20000)
