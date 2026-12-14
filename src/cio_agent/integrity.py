"""Verification of every hash-chained journal of a workspace, for `cio-control verify` and at `serve` start-up.

Per saved review (workspace/reviews/<run id>/): the decision register (decisions.jsonl) and the Control journal
(controls.jsonl). Per workspace: the Analyst call journal (analyst_calls.jsonl) and the consent register
(analyst_consent.jsonl). A journal that fails is named with its review; the other reviews stay readable. Nothing is
written or repaired here.

With receipts (``expect``: review id -> fingerprint, cio_agent.receipt), the decision register of each named review is
also compared with its receipt: this is what reveals a changed last line or removed final lines.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .analyst import verify_calls
from .consent import verify_register
from .control import verify_journal
from .decisions import verify_chain
from .receipt import match

RUN_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")
JOURNALS = ("decisions", "controls", "analyst_calls", "analyst_consent")
FILES = {"decisions": "decisions.jsonl", "controls": "controls.jsonl", "analyst_calls": "analyst_calls.jsonl",
         "analyst_consent": "analyst_consent.jsonl", "review": "run_output.json"}


def _problem(journal: str, state: dict, review: dict | None) -> dict:
    return {"journal": journal, "file": FILES[journal], "line": state.get("line"), "error": state.get("error"), "review": review}


def check_workspace(workspace: Path, expect: dict[str, str] | None = None) -> dict:
    """{ok, reviews, journals, problems, receipts}. Each problem names its journal, its file, the line and the review
    (or None for a journal of the whole workspace). ``receipts``: one entry per receipt in ``expect``. Reading only."""
    workspace = Path(workspace)
    expect = dict(expect or {})
    problems: list[dict] = []
    receipts: list[dict] = []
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
            if folder.name in expect:
                receipts.append({"review": review, "fingerprint": expect.pop(folder.name), "ok": False, "code": "UNREADABLE", "entry": None,
                                 "since": None, "error": "The saved review cannot be read"})
            continue
        chain = verify_chain(folder, items)
        for name, state in (("decisions", chain), ("controls", verify_journal(folder))):
            journals += (folder / FILES[name]).exists()
            if not state["ok"]:
                problems.append(_problem(name, state, review))
        if folder.name in expect:
            receipts.append(_receipt(expect.pop(folder.name), chain, review, problems))
    for run_id, fingerprint in expect.items():      # a receipt for a review that is not in this workspace
        review = {"id": run_id, "institution": None, "period": None}
        state = {"ok": False, "error": "This review is not in the workspace: its receipt cannot be checked", "line": None}
        receipts.append({"review": review, "fingerprint": fingerprint, "ok": False, "code": "NOT_FOUND", "entry": None, "since": None,
                         "error": state["error"]})
        problems.append(_problem("decisions", state, review))
    for name, verify in (("analyst_calls", verify_calls), ("analyst_consent", verify_register)):
        journals += (workspace / FILES[name]).exists()
        state = verify(workspace)
        if not state["ok"]:
            problems.append(_problem(name, state, None))
    return {"ok": not problems, "reviews": reviews, "journals": journals, "problems": problems, "receipts": receipts}


def _receipt(fingerprint: str, chain: dict, review: dict, problems: list[dict]) -> dict:
    result = {"review": review, "fingerprint": fingerprint, **match(chain, fingerprint)}
    if chain["ok"] and not result["ok"]:            # a failing chain is already reported once
        problems.append(_problem("decisions", {"error": result["error"], "line": None}, review))
    return result
