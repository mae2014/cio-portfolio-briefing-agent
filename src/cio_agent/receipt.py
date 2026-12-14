"""Receipts of the decision register: its head fingerprint, kept outside this computer.

The hash chain (cio_agent.ledger) detects any change to a line that another line already follows. It cannot detect,
on its own, a change to the last line that stays valid, nor the removal of the last lines: the file is then a shorter
or different chain that still holds. A receipt closes that gap. After each recorded decision the interface shows

    <review>=<fingerprint>   for example 20261126T090000Z-0123456789ab=3f9a0c1d2e4b

with the time of the last decision; the committee note prints it at its foot. Kept in the minutes or an e-mail, it is
checked later with ``cio-control verify --expect <review>=<fingerprint>`` (or ``restore ARCHIVE --expect ...``, or the
field in Data checks).

A receipt holds if its fingerprint is the head of the register after some entry k: entries recorded after the
receipt are normal and are counted. It fails if no entry of the register ends with that fingerprint: lines were
removed or rewritten after the receipt was taken.

The short form is the first 12 hexadecimal characters (48 bits) of the SHA-256: enough to catch any change made by
hand or by a program that does not aim at it, but a forger with large computing means could search for a rewrite
that matches 12 characters. The full 64-character fingerprint (Details) is accepted wherever the short one is.
"""

from __future__ import annotations

import re

SHORT = 12
REVIEW = r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}"
TEXT = re.compile(rf"\s*({REVIEW})\s*=\s*([0-9a-fA-F]{{{SHORT},64}})\s*\Z")


class ReceiptError(ValueError):
    """The receipt is not written as <review>=<fingerprint>."""


def parse(text: object) -> tuple[str, str]:
    """``<review>=<fingerprint>`` -> (review id, fingerprint in lower case). Raises ReceiptError."""
    m = TEXT.match(text) if isinstance(text, str) else None
    if not m:
        raise ReceiptError("A receipt is written <review>=<fingerprint>: the review folder name, '=', then at least "
                           f"{SHORT} hexadecimal characters of the register fingerprint")
    return m.group(1), m.group(2).lower()


def of(review: str, state: dict) -> dict | None:
    """The receipt of a verified register, or None when it is empty or fails verification."""
    if not state["ok"] or not state["count"]:
        return None
    short = state["head"][:SHORT]
    return {"review": review, "fingerprint": short, "head": state["head"], "count": state["count"],
            "recordedAt": state["records"][-1]["recordedAt"], "text": f"{review}={short}"}


def match(state: dict, fingerprint: str) -> dict:
    """Compare a verified register with a receipt. {ok, code, entry, since, error}: ``entry`` is the entry the receipt
    was taken after, ``since`` the number of entries recorded after it; ``code`` is MATCH, MISMATCH or CHAIN_FAILED."""
    fingerprint = fingerprint.lower()
    if not state["ok"]:
        return {"ok": False, "code": "CHAIN_FAILED", "entry": None, "since": None, "error": f"The register fails verification ({state['error']})"}
    for k in range(len(state["heads"]), 0, -1):
        if state["heads"][k - 1].startswith(fingerprint):
            return {"ok": True, "code": "MATCH", "entry": k, "since": state["count"] - k, "error": None}
    return {"ok": False, "code": "MISMATCH", "entry": None, "since": None,
            "error": f"Lines removed or rewritten after this receipt ({fingerprint[:SHORT]}): no entry of the register ends with it"}
