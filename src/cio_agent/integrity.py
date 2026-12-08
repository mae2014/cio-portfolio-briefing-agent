"""Verification of every hash-chained journal of a workspace, for `cio-control verify` and at `serve` start-up.

Per saved review (workspace/reviews/<run id>/): the decision register (decisions.jsonl) and the Control journal
(controls.jsonl). Per workspace: the Analyst call journal (analyst_calls.jsonl) and the consent register
(analyst_consent.jsonl). A journal that fails is named with its review; the other reviews stay readable. Nothing is
written or repaired here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .analyst import verify_calls
from .consent import verify_register
from .control import verify_journal
from .decisions import verify_chain

RUN_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")
JOURNALS = ("decisions", "controls", "analyst_calls", "analyst_consent")
FILES = {"decisions": "decisions.jsonl", "controls": "controls.jsonl", "analyst_calls": "analyst_calls.jsonl",
         "analyst_consent": "analyst_consent.jsonl", "review": "run_output.json"}


def _problem(journal: str, state: dict, review: dict | None) -> dict:
    return {"journal": journal, "file": FILES[journal], "line": state.get("line"), "error": state.get("error"), "review": review}


def check_workspace(workspace: Path) -> dict:
    """{ok, reviews, journals, problems}. Each problem names its journal, its file, the line and the review (or None
    for a journal of the whole workspace). Reading only."""
    workspace = Path(workspace)
    problems: list[dict] = []
    reviews = journals = 0
    root = workspace / "reviews"
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        if not folder.is_dir() or not RUN_ID.match(folder.name):
            continue
        reviews += 1
        review = {"id": folder.name, "institution": None, "period": None}
        try:
            run = json.loads((folder / "run_output.json").read_text(encoding="utf-8"))
            review.update(institution=run["reporting"].get("institution"), period=run["reporting"].get("period"))
            items = {item["id"] for item in run["reviewQueue"]}
        except (OSError, ValueError, KeyError, TypeError):
            problems.append(_problem("review", {"error": "The saved review cannot be read", "line": None}, review))
            continue
        for name, state in (("decisions", verify_chain(folder, items)), ("controls", verify_journal(folder))):
            journals += (folder / FILES[name]).exists()
            if not state["ok"]:
                problems.append(_problem(name, state, review))
    for name, verify in (("analyst_calls", verify_calls), ("analyst_consent", verify_register)):
        journals += (workspace / FILES[name]).exists()
        state = verify(workspace)
        if not state["ok"]:
            problems.append(_problem(name, state, None))
    return {"ok": not problems, "reviews": reviews, "journals": journals, "problems": problems}
