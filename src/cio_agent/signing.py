"""``cio-control signing``: signed decisions through signed envelopes (SEC-B2, owner decisions B-D1 to B-D6).

The workspace stays with one OS account, the operator's. Each reviewer signs on their own account or computer, with a
key kept in that account's keychain (B-D1, KEYCHAIN):

1. ``signing key`` (reviewer's account): a new key, and an enrolment file the key itself signs (proof of possession).
2. ``signing genesis`` / ``enrol`` / ``role`` / ``revoke`` / ``exception`` / ``policy`` / ``start`` / ``decide``
   (operator): a request file holding the exact line to sign, bound to its place in its file, its review and the state of
   the reviewer register, with a nonce and an expiry (24 hours at most).
3. ``signing sign`` (signer's account): shows what will be signed, then signs it.
4. ``signing submit`` (operator): checks and writes the line. If anything moved in between, the request is made again.

The first submission, GENESIS, makes the workspace signed, one way (B-D4): a backup is written first, and from then on
self-declared decisions are refused. Print the GENESIS fingerprint and keep it in the committee minutes (B-D3).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import keystore, ledger, reviewers, safeio

WORKSPACE_FILE = "workspace.json"
ENROLMENT = "cio-control-enrolment"
_RUN = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")


class SigningError(RuntimeError):
    """A request cannot be prepared, signed or submitted. Nothing was written."""


# ---------- the workspace's id and the OS account ----------

def workspace_id(workspace: Path, create: bool = False) -> str:
    """The workspace's random id (32 hex), kept in workspace.json. Created once, never changed."""
    path = Path(workspace) / WORKSPACE_FILE
    if path.exists():
        try:
            value = json.loads(safeio.read_text(path))["workspaceId"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise SigningError(f"{WORKSPACE_FILE} is damaged") from exc
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{32}", value):
            raise SigningError(f"{WORKSPACE_FILE} is damaged")
        return value
    if not create:
        raise SigningError("This workspace has no id yet: run cio-control signing id")
    if not Path(workspace).is_dir():
        raise SigningError(f"There is no workspace at {workspace}")
    value = secrets.token_hex(16)
    safeio.write_private(path, json.dumps({"format": "cio-control-workspace", "workspaceId": value}, indent=2) + "\n")
    return value


def os_account() -> str:
    """This OS account, as the register names it: ``uid:N`` (macOS, Linux) or ``sid:S-...`` (Windows)."""
    if hasattr(os, "getuid"):
        return f"uid:{os.getuid()}"
    return f"sid:{safeio._current_sid()}"


def item_ids(workspace: Path):
    def ids(run_id: str) -> set[str]:
        if not _RUN.match(run_id):
            raise SigningError("Not a review id")
        try:
            run = json.loads(safeio.read_text(Path(workspace) / "reviews" / run_id / "run_output.json"))
            return {item["id"] for item in run["reviewQueue"]}
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise SigningError(f"Review {run_id} cannot be read") from exc
    return ids


def signed(workspace: Path) -> bool:
    """The workspace records signed decisions only: it holds a reviewer register, or it was made signed (F-05)."""
    return (Path(workspace) / reviewers.FILENAME).exists() or signed_anchor(workspace) is not None


def state_name(ws_id: str) -> str:
    return f"state:{ws_id}"


def signed_anchor(workspace: Path) -> dict | None:
    """{head, at} of the GENESIS line when this workspace was made signed, or None (F-05). Kept in two places a
    restore or a deleted register file does not undo together: workspace.json and, on the account that made the
    workspace signed, the OS keychain. No keychain here: workspace.json alone. A damaged workspace.json: SigningError."""
    path = Path(workspace) / WORKSPACE_FILE
    if not path.exists():
        return None
    ws_id = workspace_id(workspace)
    anchor = json.loads(safeio.read_text(path)).get("signedSince")
    if anchor is None:
        try:
            entry = keystore.get(state_name(ws_id))
        except keystore.KeyStoreError:
            entry = None
        anchor = entry.get("signedSince") if isinstance(entry, dict) else None
    if anchor is not None and not (isinstance(anchor, dict) and set(anchor) == {"head", "at"}
                                   and isinstance(anchor["head"], str) and re.fullmatch(r"[0-9a-f]{64}", anchor["head"])):
        raise SigningError(f"{WORKSPACE_FILE} is damaged")
    return anchor


def record_anchor(workspace: Path, head: str, at: str, out=print) -> None:
    """After GENESIS: the workspace is signed from now on, in workspace.json and in this account's keychain."""
    path = Path(workspace) / WORKSPACE_FILE
    value = json.loads(safeio.read_text(path))
    anchor = {"head": head, "at": at}
    safeio.replace_private(path, json.dumps({**value, "signedSince": anchor}, indent=2) + "\n")
    try:
        keystore.put(state_name(value["workspaceId"]), {"signedSince": anchor})
    except keystore.KeyStoreError as exc:
        out(f"Warning: the keychain did not record that this workspace is signed ({exc}); workspace.json does.")


# ---------- the reviewer's side ----------

def enrolment(ws_id: str, reviewer: str, name: str) -> dict:
    """A new key in this account's keychain, and the enrolment file that proves it is held here."""
    record = {"reviewer": reviewer, "name": name, "osAccount": os_account(), "assurance": "KEYCHAIN"}
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", reviewer):
        raise SigningError("A reviewer id is 2 to 40 lower-case letters, digits or hyphens")
    public = keystore.create_signing_key(ws_id, reviewer)
    record["publicKey"] = keystore.b64(public)
    sign, _ = keystore.signer(ws_id, reviewer)
    proof = keystore.b64(sign(reviewers.possession_bytes(ws_id, record)))
    return {"format": ENROLMENT, "version": 1, "workspaceId": ws_id, **record, "possession": proof}


SUBJECT = (("item", "Item"), ("nextStep", "Next step"), ("owner", "Owner"), ("authority", "Authority"), ("due", "Due"),
           ("rationale", "Rationale"))


def summary(request: dict) -> list[str]:
    """What the signer is asked to sign, in words. Shown before signing."""
    r, out = request["record"], []
    kind = r.get("kind") or "DECISION"
    out.append(f"Workspace {request['workspaceId']}" + ("" if request["scope"] == "-" else f", review {request['scope']}"))
    out.append(f"Signer: {request['signer']}. Line {r.get('seq')} of the "
               + ("reviewer register" if request["purpose"] == "reviewer" else "decision register"))
    if kind == "DECISION":
        out.append(f"Decision: {r['decision']} on item {r['item']}")
        subject = request.get("subject") if isinstance(request.get("subject"), dict) else {}
        for key, label in SUBJECT:
            out.append(f"  {label}: {subject.get(key, '(not shown)')}")
        out.append(f"Comment: {r['comment'] or '(none)'}")
    elif kind in ("GENESIS", "ENROL"):
        out.append(f"{kind}: {r['reviewer']} ({r['name']}), roles {', '.join(r['roles'])}, declared account {r['osAccount']}")
        out.append(f"Key: {r['publicKey']}")
    elif kind == "SIGNING_STARTS":
        out.append("Signing starts for this review: from this line on, only signed decisions. One way.")
    else:
        details = {k: v for k, v in r.items() if k in ("reviewer", "roles", "reason", "compromisedAfter", "quorum")}
        out.append(f"{kind}: {json.dumps(details, ensure_ascii=False)}")
    out.append(f"Expires: {r['envelope']['expiresAt']}")
    # a request comes from another account: nothing in it may move the cursor or rewrite the terminal
    return ["".join(c if c.isprintable() else "\ufffd" for c in line) for line in out]


def sign_file(path: Path, *, confirm=input, out=print, review: Path | None = None) -> Path:
    """Sign a request with this account's key for its signer; write ``<name>.signed.json`` beside it. The item shown
    must be the item the line signs; with ``review`` (a copy of the saved review's run_output.json), the line must also
    be about that file. Either check failing: nothing is signed."""
    request = _load(path)
    try:
        reviewers.check_subject(reviewers._request(request), None if review is None else Path(review).read_bytes())
    except OSError as exc:
        raise SigningError(f"{review} cannot be read") from exc
    except reviewers.Refused as exc:
        raise SigningError(str(exc)) from exc
    if review is not None:
        out("The saved review given matches this request.")
    try:
        sign, _ = keystore.signer(request["workspaceId"], request["signer"])
    except keystore.KeyStoreError as exc:
        raise SigningError(str(exc)) from exc
    for line in summary(request):
        out(line)
    if confirm("Sign this line? Type yes: ").strip().lower() != "yes":
        raise SigningError("Not signed")
    try:
        answer = reviewers.sign_request(request, sign)
    except reviewers.Refused as exc:
        raise SigningError(str(exc)) from exc
    target = path.with_name(path.name.removesuffix(".json").removesuffix(".request") + ".signed.json")
    _write(target, answer)
    return target


# ---------- the operator's side ----------

def _load(path: Path) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SigningError(f"{path} cannot be read as JSON") from exc
    if not isinstance(value, dict):
        raise SigningError(f"{path} is not a CIO Control file")
    return value


def _write(path: Path, value: dict) -> None:
    if path.exists():
        raise SigningError(f"{path} already exists; nothing was overwritten")
    safeio.write_private(path, json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def _from_enrolment(path: Path, ws_id: str) -> dict:
    e = _load(path)
    if e.get("format") != ENROLMENT or e.get("version") != 1:
        raise SigningError(f"{path} is not an enrolment file")
    if e.get("workspaceId") != ws_id:
        raise SigningError("This enrolment is for another workspace")
    return {k: e[k] for k in ("reviewer", "name", "publicKey", "osAccount", "assurance", "possession") if k in e}


def prepare(workspace: Path, action: str, args: argparse.Namespace, now: datetime | None = None) -> dict:
    """The request for one action. Every rule but the signature is checked here."""
    workspace = Path(workspace)
    ttl = timedelta(hours=args.hours)
    if action in ("start", "decide"):
        register = reviewers.read_register(workspace)
        if not register["ok"] or not register["history"]:
            raise SigningError("This workspace has no valid reviewer register: begin with signing genesis")
        if not _RUN.match(args.review) or not (workspace / "reviews" / args.review).is_dir():
            raise SigningError(f"There is no review {args.review}")
        request = None if action == "start" else {"item": args.item, "decision": args.decision, "comment": args.comment}
        return reviewers.prepare_decision(workspace / "reviews" / args.review, register, item_ids(workspace)(args.review),
                                          args.by, request, now=now, ttl=ttl)
    if action == "genesis":
        if signed(workspace):
            raise SigningError("This workspace already has a reviewer register")
        ws_id = workspace_id(workspace, create=True)
        person = _from_enrolment(args.enrolment, ws_id)
        person.pop("possession", None)                       # GENESIS is signed by the same key: that is the proof
        record = {"kind": "GENESIS", "by": person["reviewer"], "workspaceId": ws_id, "quorum": 1, "sharedAccounts": False,
                  **person, "roles": ["OWNER"]}
    else:
        ws_id = workspace_id(workspace)
        if action == "enrol":
            record = {"kind": "ENROL", "by": args.by, **_from_enrolment(args.enrolment, ws_id), "roles": sorted(args.roles)}
        elif action == "role":
            record = {"kind": "ROLE", "by": args.by, "reviewer": args.reviewer, "roles": sorted(args.roles)}
        elif action == "revoke":
            record = {"kind": "REVOKE", "by": args.by, "reviewer": args.reviewer, "reason": args.reason,
                      "compromisedAfter": args.compromised_after}
        elif action == "exception":
            record = {"kind": "EXCEPTION", "by": args.by, "reviewer": args.reviewer, "reason": args.reason}
        elif action == "policy":
            record = {"kind": "POLICY", "by": args.by, "quorum": args.quorum, "sharedAccounts": False}
        else:
            raise SigningError(f"Unknown action {action}")
    return reviewers.prepare_register(workspace, record, now=now, ttl=ttl)


def submit_file(workspace: Path, path: Path, *, backup_first=None, now: datetime | None = None) -> tuple[dict, str | None]:
    """Write a signed line. Returns (the line, the GENESIS fingerprint when this line created the register)."""
    workspace, answer = Path(workspace), _load(path)
    genesis = answer.get("purpose") == "reviewer" and isinstance(answer.get("record"), dict) and answer["record"].get("kind") == "GENESIS"
    if genesis:
        if signed(workspace):
            raise SigningError("This workspace already has a reviewer register")
        if answer.get("workspaceId") != workspace_id(workspace):
            raise SigningError("This request is for another workspace")
        if backup_first is None:
            raise SigningError("A backup is written before signing starts (B-D4)")
        backup_first()
    record = reviewers.submit(workspace, answer, item_ids(workspace), now=now)
    fingerprint = reviewers.read_register(workspace)["heads"][0] if genesis else None
    if genesis:
        record_anchor(workspace, fingerprint, record["recordedAt"])
    return record, fingerprint


# ---------- command line ----------

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cio-control signing", description=__doc__.split("\n\n")[0])
    p.add_argument("--workspace", type=Path, default=None, help="Folder where reviews are saved")
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("id", help="print the workspace's id (created once)")
    k = sub.add_parser("key", help="reviewer's account: create your key and your enrolment file")
    k.add_argument("--workspace-id", required=True)
    k.add_argument("--reviewer", required=True)
    k.add_argument("--name", required=True)
    k.add_argument("--out", type=Path)

    def request(name: str, text: str) -> argparse.ArgumentParser:
        q = sub.add_parser(name, help=text)
        q.add_argument("--hours", type=int, default=24, choices=range(1, 25), metavar="1-24", help="the request expires after (default 24)")
        q.add_argument("--out", type=Path, help="request file (default: signing-requests/ beside the workspace)")
        return q
    g = request("genesis", "create the reviewer register; its first OWNER is the institution's owner")
    g.add_argument("enrolment", type=Path)
    e = request("enrol", "enrol a reviewer from their enrolment file")
    e.add_argument("enrolment", type=Path)
    e.add_argument("--roles", required=True, type=lambda s: s.split(","))
    e.add_argument("--by", required=True)
    r = request("role", "change a reviewer's roles")
    r.add_argument("reviewer")
    r.add_argument("--roles", required=True, type=lambda s: s.split(","))
    r.add_argument("--by", required=True)
    v = request("revoke", "revoke a reviewer")
    v.add_argument("reviewer")
    v.add_argument("--reason", required=True)
    v.add_argument("--compromised-after", default=None, help="ISO time after which this key's signatures are disputed")
    v.add_argument("--by", required=True)
    x = request("exception", "a written exception: an OWNER may also approve")
    x.add_argument("reviewer")
    x.add_argument("--reason", required=True)
    x.add_argument("--by", required=True)
    o = request("policy", "change the quorum")
    o.add_argument("--quorum", type=int, required=True)
    o.add_argument("--by", required=True)
    s = request("start", "start signing for a review (one way)")
    s.add_argument("review")
    s.add_argument("--by", required=True)
    d = request("decide", "request a signed decision")
    d.add_argument("review")
    d.add_argument("--item", required=True)
    d.add_argument("--decision", required=True)
    d.add_argument("--comment", default="")
    d.add_argument("--by", required=True)
    sg = sub.add_parser("sign", help="signer's account: sign a request file")
    sg.add_argument("request", type=Path)
    sg.add_argument("--review", type=Path, help="a copy of the review's run_output.json, to check the request against it")
    sm = sub.add_parser("submit", help="write a signed line into the workspace")
    sm.add_argument("answer", type=Path)
    st = sub.add_parser("status", help="verify the reviewer register and list its reviewers")
    st.add_argument("--anchor", help="the GENESIS fingerprint from the committee minutes")
    return p


def main(argv: list[str], default_workspace: Path, backup_first) -> int:
    args = parser().parse_args(argv)
    workspace = args.workspace or default_workspace
    try:
        if args.action == "id":
            print(workspace_id(workspace, create=True))
        elif args.action == "key":
            value = enrolment(args.workspace_id, args.reviewer, args.name)
            target = args.out or Path(f"{args.reviewer}.enrolment.json")
            _write(target, value)
            print(f"Key created in {keystore.store_name()}; enrolment file: {target}. Give it to the workspace operator.")
        elif args.action == "sign":
            print(f"Signed: {sign_file(args.request, review=args.review)}. Return this file to the workspace operator.")
        elif args.action == "submit":
            record, fingerprint = submit_file(workspace, args.answer, backup_first=lambda: backup_first(workspace))
            print(f"Recorded: line {record['seq']}.")
            if fingerprint:
                print(f"GENESIS fingerprint: {fingerprint}\nWrite it in the committee minutes (B-D3): it is the only way to "
                      "tell this register from a consistent replacement. From now on, decisions in this workspace are signed.")
        elif args.action == "status":
            state = reviewers.read_register(workspace, anchor=args.anchor)
            print(("Register verified" if state["ok"] else f"Register FAILS: {state['error']}")
                  + ("" if state["anchored"] is None else ", anchored to the minutes" if state["anchored"] else ""))
            for p in (state["history"][-1].people.values() if state["history"] else []):
                print(f"  {p.id} ({p.name}): {', '.join(sorted(p.roles))}, {p.account}, {'active' if p.active else 'revoked'}")
            return 0 if state["ok"] else 1
        else:
            request = prepare(workspace, args.action, args)
            folder = Path(workspace).resolve().parent / "signing-requests"
            safeio.private_root(folder)
            line = request["record"]
            target = args.out or folder / f"{line.get('kind', 'decision').lower()}-{line['seq']}-{line['envelope']['nonce'][:8]}.request.json"
            _write(target, request)
            print(f"Request written: {target}\nSigner: {request['signer']}. It expires at {line['envelope']['expiresAt']}.")
    except (SigningError, reviewers.Refused, ledger.ChainError, keystore.KeyStoreError, ValueError) as exc:
        print(f"Refused: {exc}. Nothing was written.", file=sys.stderr)
        return 1
    return 0
