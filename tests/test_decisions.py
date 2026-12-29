"""Decision register: validation, append-only storage, hash chain and tamper detection."""

from __future__ import annotations

import hashlib
import json
import shutil
import threading
from pathlib import Path

import pytest

from cio_agent.decisions import (
    FILENAME,
    GENESIS,
    ChainError,
    DecisionError,
    append_decision,
    parse_request,
    verify_chain,
)

ITEMS = {"RE-01", "RE-02"}
CLEARED = Path(__file__).resolve().parents[1] / "contract" / "cases" / "approval" / "cleared-3.0.0.json"


def cleared(folder):
    """Contract 3.0, lot 2: the register is bound to a saved review; a cleared 3.0.0 one accepts all four decisions."""
    shutil.copyfile(CLEARED, folder / "run_output.json")
    return folder


def add(folder, item="RE-01", decision="APPROVE", author="A. Chair", comment=""):
    return append_decision(folder, parse_request(
        {"item": item, "decision": decision, "author": author, "comment": comment}, ITEMS), ITEMS)


def lines(folder):
    return (folder / FILENAME).read_bytes().splitlines(keepends=True)


@pytest.fixture()
def three(tmp_path):
    cleared(tmp_path)
    add(tmp_path)
    add(tmp_path, "RE-02", "DEFER", comment="Élément à revoir\nla semaine prochaine")
    add(tmp_path, "RE-01", "REJECT", comment="Corrected")
    return tmp_path


def test_each_line_carries_the_sha256_of_the_previous_line(three):
    raw = [x.rstrip(b"\n") for x in lines(three)]
    prevs = [json.loads(x)["prev"] for x in raw]
    assert prevs == [GENESIS, hashlib.sha256(raw[0]).hexdigest(), hashlib.sha256(raw[1]).hexdigest()]
    state = verify_chain(three, ITEMS)
    assert state["ok"] and state["head"] == hashlib.sha256(raw[2]).hexdigest()


def test_correction_is_a_new_line_and_earlier_bytes_do_not_change(three):
    before = (three / FILENAME).read_bytes()
    record = add(three, "RE-01", "ESCALATE", comment="Second correction")
    assert record["supersedes"] == 3 and record["authorStatus"] == "SELF_DECLARED"
    assert (three / FILENAME).read_bytes().startswith(before)


@pytest.mark.parametrize("decision", ["REJECT", "DEFER", "ESCALATE"])
@pytest.mark.parametrize("comment", ["", "  \n "])
def test_comment_required(decision, comment):
    with pytest.raises(DecisionError, match="comment is required"):
        parse_request({"item": "RE-01", "decision": decision, "author": "A", "comment": comment}, ITEMS)


def test_approve_needs_no_comment():
    assert parse_request({"item": "RE-01", "decision": "APPROVE", "author": "A"}, ITEMS)["comment"] == ""


@pytest.mark.parametrize("change", [
    {"item": "RE-99"}, {"item": None}, {"item": ["RE-01"]}, {"decision": "EXECUTE"}, {"decision": ["APPROVE"]},
    {"author": " "}, {"author": 3}, {"author": "x" * 121}, {"author": "a\nb"}, {"author": "a‮b"}, {"author": "\ud800"},
    {"comment": "x" * 2001}, {"comment": None}, {"comment": "\x00"}, {"recordedAt": "2020-01-01"}, {"prev": GENESIS},
])
def test_invalid_requests_are_refused(change):
    with pytest.raises(DecisionError):
        parse_request({"item": "RE-01", "decision": "APPROVE", "author": "A", "comment": "", **change}, ITEMS)


def edit(x):
    x[0] = x[0].replace(b"A. Chair", b"B. Chair")


def drop_first(x):
    del x[0]


def drop_middle(x):
    del x[1]


def swap(x):
    x[0], x[1] = x[1], x[0]


def duplicate(x):
    x.insert(1, x[0])


def blank(x):
    x.insert(1, b"\n")


def garbage(x):
    x[1] = b"not json\n"


def cut(x):
    x[-1] = x[-1][:-5]


def last_decision(x):
    x[-1] = x[-1].replace(b'"REJECT"', b'"EXECUTE"')


@pytest.mark.parametrize("tamper", [edit, drop_first, drop_middle, swap, duplicate, blank, garbage, cut, last_decision])
def test_tampering_is_reported_and_blocks_new_decisions(three, tamper):
    x = lines(three)
    tamper(x)
    (three / FILENAME).write_bytes(b"".join(x))
    altered = (three / FILENAME).read_bytes()
    state = verify_chain(three, ITEMS)
    assert not state["ok"] and state["error"] and state["line"]
    with pytest.raises(ChainError):
        add(three)
    assert (three / FILENAME).read_bytes() == altered


def test_truncation_needs_the_recorded_head_to_be_detected(three):
    head = verify_chain(three, ITEMS)["head"]
    (three / FILENAME).write_bytes(b"".join(lines(three)[:-1]))
    assert verify_chain(three, ITEMS)["ok"]                       # documented limit of a hash chain
    assert not verify_chain(three, ITEMS, expected_head=head)["ok"]


def test_symbolic_link_is_refused(tmp_path):
    target = tmp_path / "elsewhere"
    target.write_bytes(b"")
    (tmp_path / FILENAME).symlink_to(target)
    with pytest.raises(ChainError):
        add(tmp_path)
    assert target.read_bytes() == b""


def test_concurrent_decisions_keep_one_valid_chain(tmp_path):
    cleared(tmp_path)
    threads = [threading.Thread(target=add, args=(tmp_path,)) for _ in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    state = verify_chain(tmp_path, ITEMS)
    assert state["ok"] and state["count"] == 20
