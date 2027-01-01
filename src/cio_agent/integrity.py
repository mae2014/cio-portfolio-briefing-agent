"""Verification of every hash-chained journal of a workspace, for `cio-control verify` and at `serve` start-up.

Per saved review (workspace/reviews/<run id>/): the decision register (decisions.jsonl) and the Control journal
(controls.jsonl). Per workspace: the Analyst call journal (analyst_calls.jsonl) and the consent register
(analyst_consent.jsonl). A journal that fails is named with its review; the other reviews stay readable. Nothing is
written or repaired here.

With receipts (``expect``: review id -> fingerprint, cio_agent.receipt), the decision register of each named review is
also compared with its receipt: this is what reveals a changed last line or removed final lines.

Each decision recorded since 1.0.0rc3 carries the heads ("anchors") of the review's Control journal and of the
Analyst call journal at that moment. Every anchor must still be a head that journal passed through: otherwise lines
of that journal were removed or rewritten after the decision. A receipt of the register thereby covers both journals
up to the decision it was taken after.

Contract 3.0, lot 2 (spec section 3.4): integrity, eligibility and effect are three results. ``ok`` and ``problems`` are
integrity only. ``ineligible`` names every line that reads as an APPROVE and that the approval gate (cio_agent.approval)
would refuse today, with its review, line, item and code, whatever the integrity result and even when the saved review
cannot be read; ``registers`` gives the three results per review. ``verify_ok`` is False on an
integrity failure and on any ``APPROVED_NOT_CLEARED`` line; an ``APPROVED_UNDER_2X`` line alone does not fail it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .analyst import verify_calls
from .approval import register_state
from .consent import verify_register
from .control import verify_journal
from .decisions import verify_chain
from .ledger import GENESIS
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
    ineligible: list[dict] = []
    registers: list[dict] = []
    reviews = journals = 0
    calls = verify_calls(workspace)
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
            three = register_state(folder, verify_chain(folder, None))      # its approvals are still named (section 3.4)
            registers.append({"review": review, **{k: three[k] for k in ("integrity", "verdict", "version", "ineligible", "in_force", "approved")}})
            ineligible += [{"review": review, **i} for i in three["ineligible"]]
            if folder.name in expect:
                receipts.append({"review": review, "fingerprint": expect.pop(folder.name), "ok": False, "code": "UNREADABLE", "entry": None,
                                 "since": None, "error": "The saved review cannot be read"})
            continue
        chain, controls = verify_chain(folder, items), verify_journal(folder)
        three = register_state(folder, chain)
        registers.append({"review": review, **{k: three[k] for k in ("integrity", "verdict", "version", "ineligible", "in_force", "approved")}})
        ineligible += [{"review": review, **i} for i in three["ineligible"]]
        for name, state in (("decisions", chain), ("controls", controls)):
            journals += (folder / FILES[name]).exists()
            if not state["ok"]:
                problems.append(_problem(name, state, review))
        if chain["ok"]:
            for name, anchor, state in (("controls", "controls", controls), ("analyst_calls", "analystCalls", calls)):
                broken = _unanchored(chain["records"], anchor, state)
                if broken is not None:
                    problems.append(_problem(name, {"error": f"Lines removed or rewritten after decision entry {broken} of this "
                                                             "review: the state it recorded is no longer in this journal", "line": None}, review))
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
        state = calls if name == "analyst_calls" else verify(workspace)
        if not state["ok"]:
            problems.append(_problem(name, state, None))
    not_cleared = [i for i in ineligible if i["code"] == "APPROVED_NOT_CLEARED"]
    return {"ok": not problems, "reviews": reviews, "journals": journals, "problems": problems, "receipts": receipts,
            "ineligible": ineligible, "registers": registers, "verify_ok": not problems and not not_cleared}


def _receipt(fingerprint: str, chain: dict, review: dict, problems: list[dict]) -> dict:
    result = {"review": review, "fingerprint": fingerprint, **match(chain, fingerprint)}
    if chain["ok"] and not result["ok"]:            # a failing chain is already reported once
        problems.append(_problem("decisions", {"error": result["error"], "line": None}, review))
    return result


def _unanchored(records: list[dict], anchor: str, journal: dict) -> int | None:
    """Sequence number of the first decision whose anchor of ``journal`` is not a head that journal passed through,
    or None. A journal that already fails verification is reported on its own and not compared."""
    if not journal["ok"]:
        return None
    seen = {GENESIS, *journal["heads"]}
    return next((r["seq"] for r in records if "anchors" in r and r["anchors"][anchor] not in seen), None)
