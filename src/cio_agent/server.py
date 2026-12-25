"""Local workspace server: serves the CIO Control interface and runs the engine on files the user supplies.

Security posture (deliberately narrow):
- binds to 127.0.0.1 only; refuses requests whose Host or Origin is not this local address;
- each run happens in a private temporary folder; a successful review is then saved in the workspace folder
  on this computer (default ./workspace), so the user can find and reopen it;
- committee decisions are appended to decisions.jsonl next to the review; engine output files are never modified;
- the Analyst is off until someone consents; then, on a click, listed fields of a run go to the model provider (analyst.py);
  the API key stays in the environment of this process; without consent nothing leaves the computer;
- no request logging;
- the engine is the same CLI pipeline, called with --allow-client-data; it still fails closed.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import errno
import getpass
import hashlib
import http.client
import io
import json
import logging
import math
import os
import re
import secrets
import socket
import sys
import tempfile
import threading
import time
import webbrowser
from datetime import date, datetime, timezone
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml

from . import __version__, errorlog, safeio
from . import session as sessions
from .analyst import AnalystError, generate, load_config, payload, sent_fields, usage
from .backup import BackupError, backup, restore
from .cli import main as engine_main
from .consent import consent_state, record_consent, scope_of
from .decisions import ChainError, DecisionError, JournalError, append_decision, parse_request
from .formats import LANGUAGES
from .integrity import check_workspace, decision_chain, reviewer_register
from .loader import InputError, exact_money
from .providers import Provider, make_provider
from .receipt import ReceiptError
from .receipt import of as receipt_of
from .receipt import parse as parse_receipt
from .resources import asset_path, default_workspace

CSV_FILES = ("portfolio.csv", "policy.csv", "liquidity.csv", "managers.csv", "compliance.csv")
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_BODY_BYTES = 6 * MAX_FILE_BYTES
MAX_DECISION_BYTES = 16 * 1024
FRONTEND = asset_path("frontend/index.html")
DEFAULT_WORKSPACE = default_workspace()
RUN_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")
IDLE_TIMEOUT = 30          # seconds without a byte on a connection: it is closed (SEC-004)
HEADER_DEADLINE = 4        # seconds from the first byte of a request to the end of its headers
BODY_DEADLINE = 120        # seconds to receive a request body (at most MAX_BODY_BYTES)
MAX_CONNECTIONS = 32       # connections handled at once; one more is answered 503 and closed
MAX_JSON_DEPTH = 64
MAX_SESSION_BYTES = 1024
CONTROL_HEADER = "X-CIO-Control"
SESSION_REQUIRED = "No valid session: open CIO Control again with `cio-control open`"
LAUNCH_SPENT = "This opening link has expired or was already used: run `cio-control open`"
DECISIONS_PATH = re.compile(r"^/api/reviews/([^/]+)/decisions\Z")
ANALYST_PATH = re.compile(r"^/api/reviews/([^/]+)/analyst\Z")
PREVIEW_PATH = re.compile(r"^/api/reviews/([^/]+)/analyst/preview\Z")
ANALYST_STATUS = {"CONSENT_MISSING": 403, "CONSENT_REVOKED": 403, "UNKNOWN_TARGET": 404, "NOTHING_TO_SAY": 409, "RUN_UNREADABLE": 409,
                  "REVIEW_CAP_REACHED": 429, "DAY_CAP_REACHED": 429, "TIMEOUT": 504, "RATE_LIMITED": 502, "AUTH": 502, "UNAVAILABLE": 502,
                  "DECLINED": 502, "TRUNCATED": 502, "BAD_REPLY": 502}
STANDARD_STRESS = [
    {"name": "Capital calls +50%", "outflow_multiplier": 1.5, "inflow_haircut_pct": 0,
     "description": "Every expected outflow is 50% larger than forecast."},
    {"name": "Distributions withheld", "outflow_multiplier": 1.0, "inflow_haircut_pct": 100,
     "description": "No expected inflow arrives within the horizon."},
    {"name": "Combined", "outflow_multiplier": 1.5, "inflow_haircut_pct": 100, "description": "Both shocks at once."},
]


class RequestError(ValueError):
    """A problem with what the user sent; reported back as a 400 with a readable message."""


def _text(settings: dict, key: str, default: str | None = None, limit: int = 120) -> str:
    value = settings.get(key, default)
    if value is None or not str(value).strip():
        raise RequestError(f"Missing setting: {key}")
    value = str(value).strip()
    if len(value) > limit:
        raise RequestError(f"Setting too long: {key}")
    return value


def _number(settings: dict, key: str, default: float | None = None, minimum: float = 0) -> float:
    try:
        value = float(settings.get(key, default))
    except (TypeError, ValueError) as exc:
        raise RequestError(f"Setting must be a number: {key}") from exc
    if value != value or value < minimum:  # NaN or below minimum
        raise RequestError(f"Setting out of range: {key}")
    return value


MONEY_SETTINGS = ("liquidity_floor",)


def _money(settings: dict, key: str) -> float:
    """An amount of the setup form, checked on the value as written before any conversion (LIQ-002).

    The request body is read with exact decimals, so a JSON number reaches here as written; the browser sends the
    amount as decimal text. Either is accepted only when a float carries it exactly; otherwise the run is refused and
    nothing is saved, never rounded."""
    value = settings.get(key)
    if isinstance(value, Decimal):
        written = format(value, "f") if value.is_finite() else str(value)
    elif isinstance(value, int) and not isinstance(value, bool):
        written = str(value)
    elif isinstance(value, float):  # Python callers: what the float holds is exactly what they pass
        written = repr(value)
    elif isinstance(value, str):
        written = value
    else:
        raise RequestError(f"Setting must be a number: {key}")
    try:
        amount = exact_money(written, f"Setting {key}", minimum=None)
    except InputError as exc:
        raise RequestError(str(exc)) from exc
    if amount < 0:  # the same refusal and message as every other setting below its minimum
        raise RequestError(f"Setting out of range: {key}")
    return amount


def json_settings(settings: dict) -> dict:
    """Settings read with exact decimals: amounts keep the written value; other numbers become floats as before."""
    return {k: v if k in MONEY_SETTINGS or not isinstance(v, Decimal) else float(v) for k, v in settings.items()}


def _iso_date(settings: dict, key: str) -> str:
    raw = _text(settings, key)
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise RequestError(f"Setting must be a date (YYYY-MM-DD): {key}") from exc


def _language(value: object) -> str:
    if value in (None, ""):
        return "en"
    if value not in LANGUAGES:
        raise RequestError("Setting must be en or fr: language")
    return str(value)


def build_config(settings: dict) -> tuple[dict, datetime]:
    """Translate the setup form into the engine's YAML configuration. Every value is checked here first."""
    cutoff_raw = _text(settings, "data_cutoff")
    try:
        cutoff = datetime.fromisoformat(cutoff_raw)
    except ValueError as exc:
        raise RequestError("data_cutoff must be ISO 8601 with a timezone") from exc
    if cutoff.tzinfo is None:
        raise RequestError("data_cutoff requires a timezone")
    config = {
        "report": {
            "institution": _text(settings, "institution"),
            "reporting_period_start": _iso_date(settings, "reporting_period_start"),
            "reporting_period_end": _iso_date(settings, "reporting_period_end"),
            "data_cutoff": cutoff.isoformat(),
            "committee_date": _iso_date(settings, "committee_date"),
            "currency": _text(settings, "currency", limit=8).upper(),
            "language": _language(settings.get("language")),
            **({"place": _text(settings, "place", limit=60)} if str(settings.get("place") or "").strip() else {}),
        },
        "monitoring": {
            "allocation_watch_buffer_pp": _number(settings, "allocation_watch_buffer_pp", 1.0),
            "liquidity_floor": _money(settings, "liquidity_floor"),
            "max_valuation_age_days": int(_number(settings, "max_valuation_age_days", 7, minimum=1)),
            "cash_asset_class": _text(settings, "cash_asset_class", "Cash"),
            "max_asset_class_concentration_pct": _number(settings, "max_asset_class_concentration_pct", 45.0),
        },
        "governance": {
            "allocation_decision_owner": _text(settings, "allocation_decision_owner", "Investment Committee"),
            "trading_enabled": False,
        },
    }
    if settings.get("standard_stress", True):
        config["stress"] = {"scenarios": STANDARD_STRESS}
    return config, cutoff


class BodyError(ValueError):
    """The request body is not acceptable JSON; the message is safe to show."""


def _unique_keys(pairs: list) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise BodyError("The request body repeats a key")
        out[key] = value
    return out


class _NonFinite:
    """Placeholder for NaN, Infinity or an overflowing number: refused after parsing, with the key that held it."""


def _no_constant(name: str) -> _NonFinite:
    return _NonFinite()


def _finite(text: str) -> float | _NonFinite:
    value = float(text)
    return value if math.isfinite(value) else _NonFinite()


def parse_body(raw: bytes, *, exact: bool = False):
    """The one parser of request bodies (SEC-005). Refuses malformed UTF-8 or JSON, a repeated key, NaN or Infinity, a
    number too large to be finite and nesting deeper than MAX_JSON_DEPTH; every refusal is a ValueError. ``exact``:
    decimal numbers stay Decimal exactly as written (LIQ-002), never passing through float."""
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys, parse_constant=_no_constant,
                           parse_float=Decimal if exact else _finite)
    except RecursionError:
        raise BodyError("The request body is not valid JSON") from None
    stack = [(value, 1, None)]
    while stack:
        node, depth, key = stack.pop()
        if depth > MAX_JSON_DEPTH:
            raise BodyError("The request body is nested too deeply")
        if isinstance(node, _NonFinite):
            raise BodyError(f"Not a finite number: {key}" if key else "The request body holds a number that is not finite")
        if isinstance(node, dict):
            stack.extend((v, depth + 1, k) for k, v in node.items())
        elif isinstance(node, list):
            stack.extend((v, depth + 1, key) for v in node)
    return value


def run_engine(settings: dict, files: dict[str, str], workspace: Path | None = None) -> tuple[int, dict]:
    """Run the real engine on the supplied files in a private temporary folder. Returns (http status, body)."""
    unknown = set(files) - set(CSV_FILES)
    if unknown:
        raise RequestError(f"Unexpected file(s): {', '.join(sorted(unknown))}")
    missing = [f for f in CSV_FILES if f not in files]
    if missing:
        raise RequestError(f"Missing file(s): {', '.join(missing)}")
    config, cutoff = build_config(settings)
    with tempfile.TemporaryDirectory(prefix="cio-run-") as tmp:
        root = Path(tmp)
        data, out = root / "data", root / "out"
        data.mkdir()
        manifest_files = {}
        for name in CSV_FILES:
            content = files[name]
            if not isinstance(content, str):
                raise RequestError(f"{name} must be text")
            raw = content.encode("utf-8")
            if len(raw) > MAX_FILE_BYTES:
                raise RequestError(f"{name} is larger than 5 MB")
            (data / name).write_bytes(raw)
            manifest_files[name] = {"source": "uploaded by the user to the local workspace", "owner": config["report"]["institution"],
                                    "as_of": cutoff.isoformat(), "classification": "CONFIDENTIAL",
                                    "sha256": hashlib.sha256(raw).hexdigest()}
        meta = {"dataset_type": "client_unverified", "verified": False,
                "portfolio_source": "files supplied by the user; not reconciled to custody records",
                "notice": "Processed locally. Source values are not independently verified."}
        meta_raw = json.dumps(meta, indent=2).encode("utf-8")
        (data / "meta.json").write_bytes(meta_raw)
        manifest_files["meta.json"] = {"source": "generated by the local workspace", "owner": config["report"]["institution"],
                                       "as_of": cutoff.isoformat(), "classification": "CONFIDENTIAL",
                                       "sha256": hashlib.sha256(meta_raw).hexdigest()}
        dataset_id = "CLIENT-" + hashlib.sha256(b"".join(files[n].encode() for n in CSV_FILES)).hexdigest()[:12].upper()
        (data / "data_manifest.json").write_text(json.dumps({"dataset_id": dataset_id, "classification": "CONFIDENTIAL",
                                                             "files": manifest_files}, indent=2), encoding="utf-8")
        (root / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = engine_main(["--config", str(root / "config.yaml"), "--data-dir", str(data),
                                "--output", str(out / "briefing.md"), "--run-output", str(out / "run_output.json"),
                                "--allow-client-data"])
        if code != 0:
            message = re.sub(r"^ERROR:\s*", "", err.getvalue().strip().splitlines()[-1] if err.getvalue().strip() else "Engine refused the inputs")
            return HTTPStatus.UNPROCESSABLE_ENTITY, {"ok": False, "state": "BLOCKED_DATA_QUALITY", "error": message}
        run = json.loads((out / "run_output.json").read_text(encoding="utf-8"))
        briefing = (out / "briefing.md").read_text(encoding="utf-8")
        # the amount saved for reopening is the exact one the engine used (never a Decimal, never re-rounded)
        kept = {**settings, "liquidity_floor": config["monitoring"]["liquidity_floor"]}
        saved = save_review(workspace, run, briefing, kept, files) if workspace else None
        return HTTPStatus.OK, {"ok": True, "run": run, "briefing": briefing, "savedTo": saved}


def save_review(workspace: Path, run: dict, briefing: str, settings: dict, files: dict[str, str]) -> str:
    """Keep a successful review on this computer: results, the settings used and a copy of the input files."""
    run_id = run["reporting"]["runId"]
    if not RUN_ID.match(run_id):
        raise RequestError("Unexpected run id")
    folder = workspace / "reviews" / run_id
    safeio.private_root(workspace)
    try:  # all or nothing: written into a private staging folder, then renamed into place (SEC-003)
        with safeio.publish_folder(workspace, folder) as staging:
            os.mkdir(staging / "inputs", safeio.PRIVATE_DIR)
            safeio.write_private(staging / "run_output.json", json.dumps(run, ensure_ascii=False, indent=2))
            safeio.write_private(staging / "briefing.md", briefing)
            safeio.write_private(staging / "settings.json", json.dumps(settings, ensure_ascii=False, indent=2))
            for name in CSV_FILES:
                safeio.write_private(staging / "inputs" / name, files[name])
    except safeio.AlreadyPublished as exc:  # a saved review (and the decisions bound to it) is never overwritten
        raise RequestError("This review is already saved; run again in a moment") from exc
    except OSError as exc:
        errorlog.log("SAVE_INCOMPLETE", error=type(exc).__name__)
        raise
    return str(folder)


def list_reviews(workspace: Path) -> list[dict]:
    root = workspace / "reviews"
    items = []
    for folder in sorted(root.glob("*"), reverse=True) if root.exists() else []:
        if not RUN_ID.match(folder.name) or not (folder / "run_output.json").exists():
            continue
        try:
            run = json.loads(safeio.read_text(folder / "run_output.json"))
            settings = json.loads(safeio.read_text(folder / "settings.json")) if (folder / "settings.json").exists() else {}
        except ValueError:
            continue
        r = run["reporting"]
        items.append({"id": folder.name, "institution": r.get("institution"), "period": r.get("period"),
                      "committeeDate": r.get("committeeDate"), "currency": r.get("currency"),
                      "findings": len(run.get("exceptions", [])), "created": run.get("runs", [{}])[0].get("started"),
                      "folder": str(folder), "settings": settings})
    return items


def content_security_policy(html: bytes) -> str:
    """Allow exactly the page's own inline script (by hash), its embedded fonts and same-origin calls; nothing else."""
    hashes = " ".join(
        "'sha256-" + base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode() + "'"
        for m in re.finditer(rb"<script>(.*?)</script>", html, re.S)
    )
    return ("default-src 'none'; "
            f"script-src {hashes}; "
            "style-src 'self' 'unsafe-inline'; "
            "font-src data:; "
            "img-src 'self' data: blob:; "
            "connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'")


def review_items(workspace: Path, run_id: str) -> tuple[Path, list[str]] | None:
    """Folder and review-item ids of a saved review, or None. The run output is only ever read."""
    if not RUN_ID.match(run_id):
        return None
    folder = workspace / "reviews" / run_id
    if not (folder / "run_output.json").is_file():
        return None
    run = json.loads(safeio.read_text(folder / "run_output.json"))
    return folder, [item["id"] for item in run["reviewQueue"]]


def decisions_body(folder: Path, items: list[str], expected_head: str | None = None) -> dict:
    """The decisions of a review. In a signed workspace (SEC-B2) the signed rules apply, and the page records nothing:
    decisions are signed on each reviewer's own account (cio-control signing)."""
    register = reviewer_register(folder.parent.parent)
    state = decision_chain(folder, set(items), register, expected_head)
    records = [r for r in state["records"] if r.get("kind") != "SIGNING_STARTS"]
    current = {r["item"]: r["seq"] for r in records} if state["ok"] else {}
    signers = {p.id: p.name for p in register["history"][-1].people.values()} if register and register["history"] else {}
    return {"ok": True, "decisions": records, "current": current, "decided": len(current), "total": len(items),
            "chain": {k: state[k] for k in ("ok", "error", "line", "head", "count")}, "receipt": receipt_of(folder.name, state),
            "signedOnly": register is not None, "signers": signers}


def analyst_body(workspace: Path, provider: Provider | None) -> dict:
    """State of the Analyst for the interface. Says whether a key is present, never what it is."""
    config = load_config()
    consent = consent_state(workspace, config)
    problem = (provider or make_provider(config.provider)).ready()
    return {"ok": True, "active": consent["active"], "registerOk": consent["ok"], "history": consent["history"], "scope": scope_of(config),
            "provider": config.provider, "model": config.model, "fields": sent_fields(), "ready": problem is None, "notReady": problem,
            "caps": {"review": config.max_calls_per_review, "day": config.max_calls_per_day}, "maxWords": config.max_words,
            "callsToday": usage(workspace, None, datetime.now(timezone.utc))[1]}


class _Receiver(io.RawIOBase):
    """The request side of a connection. Each read waits at most the idle timeout, and never past the deadline of the
    current phase: the headers (from the first byte of a request) or the body. Processing and the answer are not
    bounded here, so a long financial run or Analyst call still completes."""

    def __init__(self, sock: socket.socket, idle: float, header: float):
        super().__init__()
        self.sock, self.idle, self.header = sock, idle, header
        self.deadline: float | None = None

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        if self.deadline is None:
            self.sock.settimeout(self.idle)
        else:
            left = self.deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("The request was not received in time")
            self.sock.settimeout(min(self.idle, left))
        count = self.sock.recv_into(buffer)
        if count and self.deadline is None and self.header:
            self.deadline = time.monotonic() + self.header   # a request has started: its headers must follow
        return count

    def phase(self, seconds: float | None) -> None:
        self.deadline = None if seconds is None else time.monotonic() + seconds


class Handler(BaseHTTPRequestHandler):
    server_version = "cio-control"
    sys_version = ""
    timeout = IDLE_TIMEOUT

    def setup(self) -> None:
        super().setup()
        self.rfile.close()            # replaced by a reader that enforces the deadlines
        self._rx = _Receiver(self.connection, getattr(self.server, "idle_timeout", IDLE_TIMEOUT),
                             getattr(self.server, "header_deadline", HEADER_DEADLINE))
        self.rfile = io.BufferedReader(self._rx)

    def handle_one_request(self) -> None:
        self._rx.phase(None)          # waiting for the next request: only the idle timeout applies
        super().handle_one_request()

    def parse_request(self) -> bool:
        ok = super().parse_request()
        self._rx.phase(getattr(self.server, "body_deadline", BODY_DEADLINE))
        return ok

    def _receive(self, length: int) -> bytes | None:
        """The body, or None after answering 408/400: never more than ``length`` bytes, never past the deadline."""
        try:
            raw = self.rfile.read(length)
        except (TimeoutError, OSError):
            self.close_connection = True
            self._send(HTTPStatus.REQUEST_TIMEOUT, {"ok": False, "error": "The request was not received in time"})
            return None
        finally:
            self._rx.phase(None)
            self.connection.settimeout(self._rx.idle)
        if len(raw) != length:
            self.close_connection = True
            self._send(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "The request body is incomplete"})
            return None
        return raw

    def log_message(self, fmt: str, *args) -> None:  # no request logging: nothing about client data leaves the process
        return

    def _local_only(self) -> bool:
        port = self.server.server_address[1]
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in allowed or (origin is not None and origin.split("//")[-1] not in allowed):
            self._send(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Local requests only"})
            return False
        return True

    def _send(self, status: int, body: dict | bytes, content_type: str = "application/json") -> None:
        self._answered = True
        if status >= 500 or (status >= 400 and self.path.split("?")[0] == "/api/run"):
            errorlog.log("HTTP_ERROR" if status >= 500 else "RUN_REFUSED", logging.ERROR if status >= 500 else logging.WARNING,
                         method=self.command, route=errorlog.route(self.path), status=int(status))
        payload = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", getattr(self, "_csp", None) or "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def _guarded(self, handle) -> None:
        """Run a request; an unexpected failure is logged (class and frames only) and answered 500 without detail."""
        self._answered = False
        try:
            handle()
        except Exception as exc:
            errorlog.log_exception("UNEXPECTED", exc, method=self.command, route=errorlog.route(self.path))
            if not self._answered:
                self._send(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Internal error; see workspace/logs"})

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        self._guarded(self._get)

    def do_POST(self) -> None:  # noqa: N802
        self._guarded(self._post)

    def _get(self) -> None:
        if not self._local_only():
            return
        path = self.path.split("?")[0]
        decisions = DECISIONS_PATH.match(path)
        if path not in ("/", "/index.html") and not self._authorised():
            return
        if path in ("/", "/index.html"):
            if not FRONTEND.exists():
                self._send(HTTPStatus.NOT_FOUND, b"frontend/index.html not built: run `make frontend`", "text/plain")
                return
            html = FRONTEND.read_bytes()
            self._csp = content_security_policy(html)
            self._send(HTTPStatus.OK, html, "text/html; charset=utf-8")
        elif path == "/api/integrity":
            self._get_integrity()
        elif path == "/api/health":
            self._send(HTTPStatus.OK, {"ok": True, "engine": __version__, "mode": "local", "files": list(CSV_FILES),
                                       "workspace": str(self.server.workspace)})
        elif decisions:
            self._get_decisions(decisions.group(1))
        elif path == "/api/analyst":
            self._analyst(lambda: (HTTPStatus.OK, analyst_body(self.server.workspace, self.server.provider)))
        elif PREVIEW_PATH.match(path):
            self._get_preview(PREVIEW_PATH.match(path).group(1))
        elif path == "/api/reviews":
            self._send(HTTPStatus.OK, {"ok": True, "reviews": list_reviews(self.server.workspace)})
        elif path.startswith("/api/reviews/"):
            run_id = path.rsplit("/", 1)[-1]
            target = self.server.workspace / "reviews" / run_id / "run_output.json"
            if not RUN_ID.match(run_id) or not target.exists():
                self._send(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Review not found"})
                return
            self._send(HTTPStatus.OK, {"ok": True, "run": json.loads(safeio.read_text(target)),
                                       "folder": str(target.parent)})
        else:
            self._send(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

    def _review(self, run_id: str) -> tuple[Path, list[str]] | None:
        """Find a saved review, or answer 404/409 and return None."""
        try:
            found = review_items(self.server.workspace, run_id)
        except (OSError, ValueError, KeyError, TypeError):
            self._send(HTTPStatus.CONFLICT, {"ok": False, "error": "The saved review cannot be read"})
            return None
        if found is None:
            self._send(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Review not found"})
        return found

    def _get_integrity(self) -> None:
        """Every chain; with ?expect=<review>=<fingerprint> (repeatable), each receipt is compared too."""
        try:
            expect = dict(parse_receipt(v) for v in parse_qs(urlsplit(self.path).query, keep_blank_values=True).get("expect", [])[:20])
        except ReceiptError as exc:
            self._send(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        self._send(HTTPStatus.OK, {"ok": True, "integrity": check_workspace(self.server.workspace, expect)})

    def _get_decisions(self, run_id: str) -> None:
        head = parse_qs(urlsplit(self.path).query, keep_blank_values=True).get("head", [None])[-1]
        if head is not None and not re.fullmatch(r"[0-9a-f]{64}", head):
            self._send(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "head must be a SHA-256 fingerprint"})
            return
        found = self._review(run_id)
        if found is None:
            return
        try:
            self._send(HTTPStatus.OK, decisions_body(*found, head))
        except OSError:
            self._send(HTTPStatus.CONFLICT, {"ok": False, "error": "The decision register cannot be read"})

    def _post_decision(self, run_id: str, raw: bytes) -> None:
        found = self._review(run_id)
        if found is None:
            return
        folder, items = found
        if reviewer_register(self.server.workspace) is not None:
            self._send(HTTPStatus.CONFLICT, {"ok": False, "code": "SIGNED_ONLY", "error": "Decisions in this workspace are signed by "
                                             "each reviewer on their own account: cio-control signing decide. Nothing was recorded."})
            return
        try:
            request = parse_request(parse_body(raw), set(items))
            record = append_decision(folder, request, set(items))
            status, body = HTTPStatus.CREATED, {**decisions_body(folder, items), "record": record}
        except DecisionError as exc:
            status, body = HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)}
        except (ValueError, RecursionError):
            status, body = HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Not valid JSON"}
        except JournalError as exc:
            status, body = HTTPStatus.CONFLICT, {"ok": False, "error": f"Nothing was recorded: {exc}. See cio-control verify."}
        except ChainError as exc:
            status, body = HTTPStatus.CONFLICT, {"ok": False, "error": f"Nothing was recorded: the decision register fails verification. {exc}"}
        except OSError:
            status, body = HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "The decision could not be confirmed as saved; reload before trying again"}
        self._send(status, body)

    def _analyst(self, action) -> None:
        """Run one Analyst action. Failures become a code: no exception text, no data, no key."""
        try:
            status, body = action()
        except AnalystError as exc:
            status, body = ANALYST_STATUS.get(exc.code, HTTPStatus.SERVICE_UNAVAILABLE), {"ok": False, "code": exc.code, "error": exc.code}
        except Exception:
            status, body = HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "code": "INTERNAL", "error": "INTERNAL"}
        self._send(status, body)

    def _get_preview(self, run_id: str) -> None:
        found = self._review(run_id)
        if found is None:
            return
        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
        target = {k: v[-1] for k, v in query.items()}

        def action():
            run = json.loads(safeio.read_text(found[0] / "run_output.json"))
            config = load_config()
            p = payload(run, target, config)
            return HTTPStatus.OK, {"ok": True, "provider": config.provider, "model": config.model, "system": p.system, "user": p.user, "schema": p.schema}
        self._analyst(action)

    def _post_consent(self, raw: bytes) -> None:
        def action():
            config = load_config()
            try:
                body = parse_body(raw)
                if not isinstance(body, dict) or set(body) != {"action", "author", "scope"}:
                    raise ValueError("Expected {action, author, scope}")
                record_consent(self.server.workspace, body["action"], body["author"], body["scope"], config)
            except ChainError:
                return HTTPStatus.CONFLICT, {"ok": False, "code": "REGISTER_ALTERED", "error": "The consent register fails verification"}
            except (ValueError, RecursionError) as exc:
                return HTTPStatus.BAD_REQUEST, {"ok": False, "code": "BAD_REQUEST", "error": "Not valid JSON" if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError, RecursionError)) else str(exc)}
            return HTTPStatus.CREATED, analyst_body(self.server.workspace, self.server.provider)
        self._analyst(action)

    def _post_generate(self, run_id: str, raw: bytes) -> None:
        found = self._review(run_id)
        if found is None:
            return

        def action():
            try:
                target = parse_body(raw)
            except (ValueError, RecursionError):
                target = None
            lang = target.pop("lang", "en") if isinstance(target, dict) else None
            if not isinstance(target, dict) or not set(target) <= {"kind", "id"} or lang not in LANGUAGES:
                return HTTPStatus.BAD_REQUEST, {"ok": False, "code": "BAD_REQUEST", "error": "Expected {kind, id}"}
            config = load_config()
            result = generate(self.server.workspace, found[0], target, self.server.provider or make_provider(config.provider), config, lang=lang)
            accepted = result["status"] == "ACCEPTED"
            return (HTTPStatus.OK if accepted else HTTPStatus.UNPROCESSABLE_ENTITY), {"ok": accepted, **result}
        self._analyst(action)

    def _authorised(self) -> bool:
        """A live session (SEC-001). Localhost binding and the Host and Origin checks are not authentication."""
        if self.server.sessions.check(self.headers.get(sessions.HEADER)):
            return True
        self._send(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": SESSION_REQUIRED})
        return False

    def _controller(self) -> bool:
        """The local command line: it proves itself with the secret of the hand-off file (readable by this OS user only)."""
        given = self.headers.get(CONTROL_HEADER) or ""
        if given and secrets.compare_digest(given.encode(), self.server.control_secret.encode()):
            return True
        self._send(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Not the local command line"})
        return False

    def _post_session(self) -> None:
        path = self.path.split("?")[0]
        if path == "/api/session/launch":
            if self._controller():
                self._send(HTTPStatus.OK, {"ok": True, "url": self.server.launch_url(), "seconds": self.server.sessions.launch_ttl})
            return
        if path == "/api/session/end-all":
            if self._controller():
                self._send(HTTPStatus.OK, {"ok": True, "ended": self.server.sessions.end_all()})
            return
        if path == "/api/session/end":
            if self._authorised():
                self.server.sessions.end(self.headers.get(sessions.HEADER))
                self._send(HTTPStatus.OK, {"ok": True})
            return
        if path != "/api/session":
            self._send(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})
            return
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            self._send(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"ok": False, "error": "Send JSON"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_SESSION_BYTES:
            self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error": "Request too large or empty"})
            return
        raw = self._receive(length)
        if raw is None:
            return
        try:
            body = parse_body(raw)
        except ValueError as exc:
            self._send(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        token = self.server.sessions.exchange(body.get("code") if isinstance(body, dict) else None)
        if token is None:
            errorlog.log("SESSION_REFUSED", logging.WARNING, route="/api/session")
            self._send(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": LAUNCH_SPENT})
            return
        self._send(HTTPStatus.CREATED, {"ok": True, "token": token, "idleSeconds": self.server.sessions.idle,
                                        "absoluteSeconds": self.server.sessions.absolute})

    def _post(self) -> None:
        if not self._local_only():
            return
        if self.path.split("?")[0].startswith("/api/session"):
            self._post_session()
            return
        if not self._authorised():
            return
        decisions = DECISIONS_PATH.match(self.path)
        analyst = ANALYST_PATH.match(self.path)
        consent = self.path == "/api/analyst/consent"
        small = decisions or analyst or consent
        if self.path != "/api/run" and not small:
            self._send(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})
            return
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            self._send(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"ok": False, "error": "Send JSON"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > (MAX_DECISION_BYTES if small else MAX_BODY_BYTES):
            self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error": "Request too large or empty"})
            return
        raw = self._receive(length)
        if raw is None:
            return
        if decisions:
            self._post_decision(decisions.group(1), raw)
            return
        if analyst:
            self._post_generate(analyst.group(1), raw)
            return
        if consent:
            self._post_consent(raw)
            return
        try:
            body = parse_body(raw, exact=True)  # amounts as written (LIQ-002)
            if not isinstance(body, dict) or not isinstance(body.get("settings"), dict) or not isinstance(body.get("files"), dict):
                raise RequestError("Expected {settings: {...}, files: {...}}")
            status, result = run_engine(json_settings(body["settings"]), body["files"], self.server.workspace)
        except (RequestError, ValueError) as exc:
            status, result = HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)}
        self._send(status, result)



class WorkspaceServer(ThreadingHTTPServer):
    """Bound the connections handled at once (SEC-004) and release workspace resources when the local server closes."""

    idle_timeout, header_deadline, body_deadline, max_connections = IDLE_TIMEOUT, HEADER_DEADLINE, BODY_DEADLINE, MAX_CONNECTIONS

    def server_activate(self) -> None:
        self._slots = threading.BoundedSemaphore(self.max_connections)
        super().server_activate()

    def process_request(self, request, client_address) -> None:
        if not self._slots.acquire(blocking=False):
            try:
                request.settimeout(1)
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\nContent-Length: 0\r\n"
                                b"Connection: close\r\nCache-Control: no-store\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)   # starts the thread that releases the slot
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()

    def handle_error(self, request, client_address) -> None:
        """A connection that failed (timeout, reset): logged by class only, never printed with its data."""
        errorlog.log("CONNECTION_FAILED", logging.WARNING, error=type(sys.exc_info()[1]).__name__)

    def launch_url(self) -> str:
        """A one-time opening link (``LAUNCH_TTL`` seconds). The code is in the fragment: never sent in a request line."""
        return f"http://127.0.0.1:{self.server_address[1]}/#c={self.sessions.new_code()}"

    def server_close(self) -> None:
        try:
            super().server_close()
        finally:
            workspace = getattr(self, "workspace", None)
            if workspace is not None:
                errorlog.close(workspace)


def make_server(port: int = 8765, workspace: Path | None = None, provider: Provider | None = None) -> ThreadingHTTPServer:
    workspace = Path(workspace or DEFAULT_WORKSPACE).resolve()
    server = WorkspaceServer(("127.0.0.1", port), Handler)
    server.workspace = workspace
    server.provider = provider  # tests only; otherwise the provider named in config/analyst.yaml
    server.sessions = sessions.Sessions()
    server.control_secret = secrets.token_urlsafe(32)
    safeio.private_root(workspace)
    errorlog.setup(workspace)
    server.integrity = check_workspace(workspace)  # every chain, once at start-up; /api/integrity verifies again
    for problem in server.integrity["problems"]:
        errorlog.log("INTEGRITY_FAILED", journal=problem["journal"], review=(problem["review"] or {}).get("id"), line=problem["line"])
    return server


def review_name(review: dict | None) -> str:
    """How a person recognises a review: institution and period, then its folder name."""
    if not review:
        return "this workspace"
    return " · ".join(x for x in (review.get("institution"), review.get("period")) if x) + f" ({review['id']})" if review.get("institution") else review["id"]


def print_integrity(state: dict, out=None) -> None:
    out = out or sys.stdout
    if state["ok"]:
        print(f"Verified: {state['reviews']} review(s), {state['journals']} journal(s); every chain holds.", file=out)
    else:
        print(f"VERIFICATION FAILED: {len(state['problems'])} journal(s) altered. The other reviews can be read as usual.", file=out)
        for p in state["problems"]:
            where = f", line {p['line']}" if p["line"] else ""
            print(f"  - {review_name(p['review'])}: {p['file']}{where}: {p['error']}", file=out)
    for r in state.get("receipts", []):
        if r["ok"]:
            since = "no entry recorded since" if not r["since"] else f"{r['since']} entr{'y' if r['since'] == 1 else 'ies'} recorded since"
            print(f"Receipt {r['review']['id']}={r['fingerprint']}: matches the register after entry {r['entry']} ({since}).", file=out)
        else:
            print(f"Receipt {r['review']['id']}={r['fingerprint']}: DOES NOT MATCH. {r['error']}", file=out)


def print_storage(workspace: Path, out=None) -> None:
    """What the storage check found (SEC-002, SEC-003): nothing is printed when there is nothing to report."""
    out = out or sys.stdout
    report = safeio.storage_report(workspace)
    for item in report["incomplete"]:
        print(f"Incomplete save (nothing listed, kept for diagnosis): {item['path']}, {item['bytes']} bytes, "
              f"{datetime.fromtimestamp(item['modified'], timezone.utc).isoformat(timespec='seconds')}", file=out)
    if report["loose"]:
        example = "the workspace folder itself" if report["loose"][0] == "." else report["loose"][0]
        print(f"{len(report['loose'])} path(s) of the workspace can be read by other users, for example {example}. "
              "Run: cio-control verify --fix-permissions", file=out)
    for line in report["parents"] + report["acl"]:
        print(f"Storage warning: {line}", file=out)


HANDOFF = Path(".server") / "control.json"   # inside the workspace; never archived (backup.SKIPPED)


def write_handoff(server) -> Path:
    """Where ``cio-control open`` and ``end-sessions`` find the running server: port, process and the control secret.
    Private to this OS user (0600 in a 0700 folder, or a private ACL); replaced whole, never edited in place."""
    target = server.workspace / HANDOFF
    safeio.private_dir(server.workspace, target.parent)
    temp = target.with_name(f".control-{secrets.token_hex(6)}.json")
    safeio.write_private(temp, json.dumps({"port": server.server_address[1], "pid": os.getpid(),
                                           "secret": server.control_secret}))
    os.replace(temp, target)
    return target


def remove_handoff(server) -> None:
    target = server.workspace / HANDOFF
    try:
        if json.loads(safeio.read_text(target)).get("secret") == server.control_secret:   # another server may have replaced it
            target.unlink()
    except (OSError, ValueError):
        pass


def _control(workspace: Path, route: str) -> dict:
    """Ask the server running on ``workspace`` (found through the hand-off file) to act for the command line."""
    target = Path(workspace).resolve() / HANDOFF
    try:
        hand = json.loads(safeio.read_text(target))
        port, secret = int(hand["port"]), str(hand["secret"])
    except (OSError, ValueError, KeyError, TypeError):
        raise RequestError(f"No running CIO Control was found for {Path(workspace).resolve()}: start it with `cio-control serve`") from None
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("POST", route, headers={"Host": f"127.0.0.1:{port}", CONTROL_HEADER: secret})
        answer = conn.getresponse()
        body = json.loads(answer.read() or b"{}")
    except (OSError, ValueError):
        raise RequestError(f"CIO Control does not answer on port {port}: start it with `cio-control serve`") from None
    finally:
        conn.close()
    if answer.status != 200 or not body.get("ok"):
        raise RequestError(f"CIO Control on port {port} refused: {body.get('error', answer.status)}")
    return body


def _announce(url: str, seconds: int, browser: bool) -> None:
    print(f"Open CIO Control: {url}", flush=True)
    print(f"This link works once, within {seconds // 60} minutes. Later, or for another window: cio-control open", flush=True)
    if browser:
        webbrowser.open(url)


def _serve(args) -> int:
    try:
        server = make_server(args.port, args.workspace)
    except OSError as exc:
        errorlog.log("SERVE_FAILED", error=type(exc).__name__, port=args.port)
        if exc.errno in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", -1), 10048):
            print(f"Port {args.port} is already in use: CIO Control may already be open (http://127.0.0.1:{args.port}/), "
                  f"or another program uses it. Close it, or choose another port: cio-control serve --port {args.port + 1}", file=sys.stderr)
        else:
            print(f"CIO Control could not start on port {args.port}: {exc.strerror or type(exc).__name__}", file=sys.stderr)
        return 2
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"CIO Control workspace: {url}  (local only)")
    try:
        write_handoff(server)
    except OSError as exc:
        print(f"Storage warning: `cio-control open` will not find this server ({exc.strerror or type(exc).__name__}). "
              "Use the link below.", file=sys.stderr)
    print(f"Reviews are saved in: {server.workspace / 'reviews'}")
    if isinstance(getattr(server, "integrity", None), dict):
        print_integrity(server.integrity)
    print_storage(server.workspace)
    errorlog.log("SERVE_START", logging.INFO, port=args.port, version=__version__)
    _announce(server.launch_url(), server.sessions.launch_ttl, not args.no_browser)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        remove_handoff(server)
        server.server_close()
    return 0


def _backup(workspace: Path, out: Path | None, plaintext: bool = False) -> Path:
    """Write a backup: encrypted when the workspace's backups are (SEC-C stage 1), never plain instead unless asked."""
    from . import keystore, vault
    try:
        ws_id = vault.enabled(workspace)
        if ws_id and not plaintext:
            return backup(workspace, out, encrypt=(ws_id, vault.current_key(ws_id)))
        held = None if ws_id else vault.held(workspace)
        if held and not plaintext:     # F-06: a missing marker never turns backups plain
            raise vault.VaultError("This workspace's backups are encrypted (its key is in this keychain) but its marker "
                                   "encryption.json is missing: run cio-control encryption repair-marker")
    except (vault.VaultError, keystore.KeyStoreError) as exc:
        raise BackupError(f"{exc}. No plaintext archive was written instead (cio-control backup --plaintext writes one on request)") from None
    if ws_id or held:
        print("Warning: this archive is NOT encrypted (--plaintext). Keep it like the workspace.", file=sys.stderr)
    else:
        print("Warning: this archive is NOT encrypted (backups of this workspace are not set up to be). Keep it like "
              "the workspace.", file=sys.stderr)
    return backup(workspace, out)


def _backup_before_signing(workspace: Path) -> None:
    """B-D4: signing starts only after a backup of a workspace whose journals all verify."""
    from .signing import SigningError
    state = check_workspace(workspace)
    if not state["ok"]:
        raise SigningError("A journal of this workspace fails verification (cio-control verify): signing does not start")
    try:
        print(f"Backup written before signing starts: {_backup(workspace, None)}")
    except BackupError as exc:
        raise SigningError(f"The backup failed, so signing does not start: {exc}") from None


def _opener(use_code: bool):
    """Decrypts an encrypted archive for restore: with this account's keychain, or with the recovery code."""
    from . import vault

    def open_archive(archive: Path, out) -> None:
        if use_code:
            vault.open_to(archive, out, code=vault.parse_code(getpass.getpass("Recovery code: ")))
            return
        with open(archive, "rb") as stream:
            _, header, _, _ = vault.read_head(stream)
        vault.open_to(archive, out, entry=vault.current_key(header["workspaceId"]))
    return open_archive


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["signing"]:
        from . import signing
        return signing.main(argv[1:], DEFAULT_WORKSPACE, _backup_before_signing)
    if argv[:1] == ["encryption"]:
        from . import encryption
        return encryption.main(argv[1:], DEFAULT_WORKSPACE)
    parser = argparse.ArgumentParser(prog="cio-control", description="CIO Control on this computer (127.0.0.1 only). "
                                     "Nothing is sent to Systelia: there is no account, no sign-in and no server that receives data.")
    parser.add_argument("command", nargs="?", choices=["serve", "open", "end-sessions", "backup", "restore", "verify"],
                        default="serve",
                        help="serve (default): open the workspace in the browser; open: a new opening link for the running "
                             "workspace; end-sessions: close every open window's session; backup: write an archive of the "
                             "workspace; restore ARCHIVE: put an archive back; verify: check every journal. "
                             "Also: cio-control signing ... (signed decisions), cio-control encryption ... (encrypted backups)")
    parser.add_argument("archive", nargs="?", type=Path, help="restore only: the archive to restore")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="serve, open: print the link without opening a browser window")
    parser.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE, help="Folder where reviews are saved")
    parser.add_argument("--out", type=Path, help="backup: folder for the archive (default: backups/ beside the workspace)")
    parser.add_argument("--force", action="store_true", help="restore: replace a workspace that already holds files (it is kept aside)")
    parser.add_argument("--fix-permissions", action="store_true",
                        help="verify: make every file and folder of the workspace private to you (reports each change; deletes nothing)")
    parser.add_argument("--plaintext", action="store_true", help="backup: write an unencrypted archive even where backups are encrypted")
    parser.add_argument("--recovery-code", action="store_true", help="restore: open an encrypted archive with the recovery code (asked for)")
    parser.add_argument("--max-size", type=int, metavar="MIB", default=None,
                        help="restore: the most the archive may write, in MiB (default 2048)")
    parser.add_argument("--expect", action="append", default=[], metavar="REVIEW=FINGERPRINT",
                        help="verify, restore: a receipt of a decision register (repeatable); it reveals a changed last line "
                             "or removed final lines, which the chain alone cannot")
    args = parser.parse_args(argv)
    if (args.archive is not None) != (args.command == "restore"):
        parser.error("restore takes one archive; the other commands take none")
    if args.expect and args.command not in ("verify", "restore"):
        parser.error("--expect is for verify and restore")
    if args.fix_permissions and args.command != "verify":
        parser.error("--fix-permissions is for verify")
    if args.plaintext and args.command != "backup":
        parser.error("--plaintext is for backup")
    if args.recovery_code and args.command != "restore":
        parser.error("--recovery-code is for restore")
    if args.max_size is not None and (args.command != "restore" or args.max_size <= 0):
        parser.error("--max-size is for restore and must be a positive number of MiB")
    try:
        expect: dict[str, str] = {}
        for text in args.expect:
            run_id, fingerprint = parse_receipt(text)
            if expect.get(run_id, fingerprint) != fingerprint:
                parser.error(f"two different receipts for review {run_id}")
            expect[run_id] = fingerprint
    except ReceiptError as exc:
        parser.error(str(exc))
    if args.command == "serve":
        return _serve(args)
    if args.command in ("open", "end-sessions"):
        try:
            if args.command == "open":
                answer = _control(args.workspace, "/api/session/launch")
                _announce(answer["url"], int(answer["seconds"]), not args.no_browser)
            else:
                answer = _control(args.workspace, "/api/session/end-all")
                print(f"Ended {answer['ended']} session(s). Every open window must be opened again (cio-control open).")
        except RequestError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        return 0
    if args.command == "verify":
        state = check_workspace(args.workspace, expect)
        print(f"Workspace: {Path(args.workspace).resolve()}")
        print_integrity(state)
        if args.fix_permissions:
            for change in safeio.fix_permissions(Path(args.workspace)):
                print(f"Made private: {change}")
        print_storage(Path(args.workspace))
        return 0 if state["ok"] else 1
    try:
        if args.command == "backup":
            state = check_workspace(args.workspace)
            target = _backup(args.workspace, args.out, args.plaintext)
            print(f"Backup written: {target}")
            left = safeio.incomplete(Path(args.workspace))
            if left:
                print(f"{len(left)} incomplete save(s) were not archived; they stay in the workspace (cio-control verify).")
            print("It holds your reviews and journals: keep it like the workspace. Nothing was sent anywhere.")
            if not state["ok"]:
                print_integrity(state, sys.stderr)
                print("This archive keeps the workspace as it is; it will be refused at restore until the altered journal is dealt with.", file=sys.stderr)
                return 1
            return 0
        limit = {} if args.max_size is None else {"max_bytes": args.max_size * 1024 * 1024}
        result = restore(args.archive, args.workspace, force=args.force, expect=expect, opener=_opener(args.recovery_code), **limit)
    except BackupError as exc:
        print(f"{args.command.capitalize()} refused: {exc}", file=sys.stderr)
        return 1
    print(f"Restored {result['files']} file(s), {result['reviews']} review(s), into {result['workspace']}; every chain verified"
          + (f", {len(expect)} receipt(s) matched." if expect else "."))
    if result["keptAside"]:
        print(f"The previous workspace is kept, unchanged, in {result['keptAside']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
