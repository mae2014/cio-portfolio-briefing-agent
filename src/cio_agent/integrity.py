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
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import safeio
from .analyst import verify_calls
from .consent import verify_register
from .control import verify_journal
from .decisions import verify_chain
from .ledger import GENESIS
from .receipt import match

RUN_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")
JOURNALS = ("decisions", "controls", "analyst_calls", "analyst_consent", "reviewers")
FILES = {"decisions": "decisions.jsonl", "controls": "controls.jsonl", "analyst_calls": "analyst_calls.jsonl",
         "analyst_consent": "analyst_consent.jsonl", "review": "run_output.json", "reviewers": "reviewers.jsonl"}


def reviewer_register(workspace: Path) -> dict | None:
    """The verified reviewer register of a signed workspace (SEC-B2), or None for a workspace that has none. Without
    the [secure] extra a signed workspace cannot be verified: it is reported as failing, never as verified."""
    from . import signing
    try:
        anchor = signing.signed_anchor(workspace)
    except signing.SigningError as exc:
        return _failing(f"{exc}: whether this workspace is signed cannot be told")
    if not (Path(workspace) / FILES["reviewers"]).exists():
        if anchor is not None:      # F-05: deleting the register does not make a signed workspace unsigned
            return _failing("This workspace was made signed, but its reviewer register is missing")
        return None
    from . import reviewers
    try:
        state = reviewers.read_register(workspace)
    except ImportError:
        return _failing("Signed decisions need the [secure] extra to be verified")
    if anchor is not None and state["ok"] and state["heads"][:1] != [anchor["head"]]:
        return _failing("The reviewer register does not start with the GENESIS line recorded when this workspace was made signed")
    return state


def _failing(error: str) -> dict:
    return {"ok": False, "error": error, "line": None, "history": [], "records": [], "heads": [], "head": GENESIS, "count": 0}


def decision_chain(folder: Path, items: set[str], register: dict | None, expected_head: str | None = None) -> dict:
    """The decision register of one review: self-declared lines only, or, in a signed workspace, the signed rules."""
    if register is None:
        return verify_chain(folder, items, expected_head)
    from . import ledger, reviewers
    if not register["ok"] or not register["history"]:
        return {"ok": False, "error": "The reviewer register fails verification, so signed decisions cannot be checked",
                "line": None, "records": [], "head": GENESIS, "count": 0, "heads": []}
    try:
        state = reviewers.verify_decisions(folder, register, items)
    except (ImportError, ledger.ChainError) as exc:
        return {"ok": False, "error": str(exc), "line": None, "records": [], "head": GENESIS, "count": 0, "heads": []}
    if state["ok"] and expected_head is not None and state["head"] != expected_head:
        state = {**state, "ok": False, "error": "The register does not end with the expected fingerprint (lines removed or rewritten)"}
    return state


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
    calls = verify_calls(workspace)
    register = reviewer_register(workspace)
    if register is not None:
        journals += 1
        if not register["ok"]:
            problems.append(_problem("reviewers", register, None))
    root = workspace / "reviews"
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        if not folder.is_dir() or not RUN_ID.match(folder.name):
            continue
        reviews += 1
        review = {"id": folder.name, "institution": None, "period": None}
        try:
            run = json.loads(safeio.read_text(folder / "run_output.json"))
            review.update(institution=run["reporting"].get("institution"), period=run["reporting"].get("period"))
            items = {item["id"] for item in run["reviewQueue"]}
        except (OSError, ValueError, KeyError, TypeError):
            problems.append(_problem("review", {"error": "The saved review cannot be read", "line": None}, review))
            if folder.name in expect:
                receipts.append({"review": review, "fingerprint": expect.pop(folder.name), "ok": False, "code": "UNREADABLE", "entry": None,
                                 "since": None, "error": "The saved review cannot be read"})
            continue
        chain, controls = decision_chain(folder, items, register), verify_journal(folder)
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
    return {"ok": not problems, "reviews": reviews, "journals": journals, "problems": problems, "receipts": receipts}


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
