"""The Control: the gate every text for the committee must pass before it is displayed.

``control_text`` is the only function to call. It reads the saved run itself, checks the text, appends the verdict to
``controls.jsonl`` and only then returns the text to display. If the text is refused there is no text in the result; if
the verdict cannot be recorded, or the run or rules cannot be read, ``ControlUnavailable`` is raised. In both cases
nothing may be displayed. A refused text is never corrected.

What acceptance proves: every figure is a formatted field of this run, and no listed wording is used. What it does not
prove: that the sentence uses the right field, or that its reasoning is sound. Human review remains required.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import ledger, safeio
from .formats import LANGUAGES
from .resources import asset_path
from .sourced import FORMATS, SourceError, references, render

FILENAME = "controls.jsonl"
CONFIG = asset_path("config/control.yaml")
CATEGORIES = ("advice", "buy_sell", "approval", "guarantee", "return_promise", "false_assurance")
CONDITIONAL = {"false_assurance"}  # only when the run holds an open finding
MAX_VIOLATIONS = 50
AGENT = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
RUN_ID = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}\Z")
RECORD_FIELDS = {"seq", "prev", "recordedAt", "agent", "verdict", "runId", "runSha256", "configSha256", "textSha256",
                 "textChars", "renderedSha256", "violations"}
VIOLATION_FIELDS = {"code", "message", "start", "end", "line", "column", "excerpt"}

# Everything else (other scripts, look-alike letters, math alphabets, emoji) is refused.
LETTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZœŒŸ" + "".join(
    chr(c) for c in range(0xC0, 0x100) if c not in (0xD7, 0xF7)))
ALLOWED = LETTERS | frozenset("0123456789 \n  !\"#%&'()*+,-./:;=?@[]_{}~$£€‘’“”«»–—…·•−")
SIGNS = frozenset("%‰+=~$£€¥−<>≈±×÷")


class ControlUnavailable(RuntimeError):
    """The Control could not do its work or record it. Nothing may be displayed."""


@dataclass(frozen=True)
class Violation:
    code: str
    message: str
    start: int
    end: int
    line: int
    column: int
    excerpt: str


@dataclass(frozen=True)
class ControlResult:
    accepted: bool
    text: str | None  # the text to display; always None when refused
    violations: tuple[Violation, ...]
    record: dict


@dataclass(frozen=True)
class Rules:
    sha256: str
    max_chars: int
    fields: dict[str, list[str]]
    forbidden: list[tuple[str, re.Pattern]]
    number_words: re.Pattern
    sign_words: frozenset[str]


def _strings(value: object, name: str) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(x, str) and x.strip() for x in value):
        raise ControlUnavailable(f"Control rules: {name} must be a non-empty list of texts")
    return value


def load_rules(path: Path = CONFIG) -> Rules:
    """Read and check the rules. An absent, incomplete or malformed file stops the Control."""
    try:
        raw = path.read_bytes()
        data = yaml.safe_load(raw)
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as exc:
        raise ControlUnavailable("The Control rules cannot be read") from exc
    if not isinstance(data, dict) or set(data) != {"version", "max_chars", "fields", "forbidden", "number_words", "sign_words"}:
        raise ControlUnavailable("Control rules: unexpected structure")
    if data["version"] != 1 or type(data["max_chars"]) is not int or not 1 <= data["max_chars"] <= 100_000:
        raise ControlUnavailable("Control rules: unsupported version or max_chars")
    fields, forbidden, numbers = data["fields"], data["forbidden"], data["number_words"]
    if not isinstance(fields, dict) or set(fields) != set(FORMATS):
        raise ControlUnavailable("Control rules: fields must list every format")
    if not isinstance(forbidden, dict) or set(forbidden) != set(CATEGORIES):
        raise ControlUnavailable("Control rules: forbidden must list every category")
    patterns = []
    for category in CATEGORIES:
        languages = forbidden[category]
        if not isinstance(languages, dict) or set(languages) != {"en", "fr"}:
            raise ControlUnavailable(f"Control rules: {category} needs en and fr")
        for language in ("en", "fr"):
            for p in _strings(languages[language], f"{category}.{language}"):
                try:
                    patterns.append((category, re.compile(p)))
                except re.error as exc:
                    raise ControlUnavailable(f"Control rules: invalid pattern in {category}.{language}") from exc
    if not isinstance(numbers, dict) or set(numbers) != {"en", "fr"}:
        raise ControlUnavailable("Control rules: number_words needs en and fr")
    words = sorted({w for k in ("en", "fr") for w in _strings(numbers[k], f"number_words.{k}")}, key=len, reverse=True)
    return Rules(
        sha256=hashlib.sha256(raw).hexdigest(), max_chars=data["max_chars"],
        fields={f: _strings(v, f"fields.{f}") for f, v in fields.items()}, forbidden=patterns,
        number_words=re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + r")\b"),
        sign_words=frozenset(_strings(data["sign_words"], "sign_words")),
    )


def _fold(chars: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """Lower case, no accents, plain apostrophes and single spaces; each character keeps its position."""
    out: list[tuple[str, int]] = []
    for ch, pos in chars:
        if ch.isspace():
            if not out or out[-1][0] != " ":
                out.append((" ", pos))
            continue
        ch = {"’": "'", "‘": "'", "œ": "oe", "Œ": "oe", "–": "-", "—": "-", "−": "-"}.get(ch, ch)
        out.extend((c, pos) for c in unicodedata.normalize("NFKD", ch).casefold() if not unicodedata.combining(c))
    return out


def _joined(chars: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """Same text with separators inside words removed (guar-anteed, a.p.p.r.o.v.e.d)."""
    return [c for i, c in enumerate(chars)
            if not (c[0] in "-_.*'·•/:,;~#+=@&|" and 0 < i < len(chars) - 1 and chars[i - 1][0].isalpha() and chars[i + 1][0].isalpha())]


def _unspaced(chars: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """Same text with letter-spaced words closed up (a p p r o v e d)."""
    string = "".join(c for c, _ in chars)
    drop = {i for m in re.finditer(r"(?<![^\W_])(?:[a-z] ){3,}[a-z](?![^\W_])", string) for i in range(m.start(), m.end()) if string[i] == " "}
    return [c for i, c in enumerate(chars) if i not in drop]


def _matches(pattern: re.Pattern, chars: list[tuple[str, int]]) -> list[tuple[int, int]]:
    string = "".join(c for c, _ in chars)
    return [(chars[m.start()][1], chars[m.end() - 1][1] + 1) for m in pattern.finditer(string) if m.end() > m.start()]


def _excerpt(text: str, start: int, end: int) -> str:
    """At most 40 characters, with anything unusual made visible."""
    return "".join(c if c in ALLOWED and c != "\n" else c.encode("unicode_escape", "replace").decode("ascii") for c in text[start:min(end, start + 40)])


def _open_findings(run: dict) -> bool:
    findings = run.get("exceptions") if isinstance(run, dict) else None
    return isinstance(findings, list) and any(isinstance(e, dict) and e.get("status", "OPEN") in ("OPEN", "INVESTIGATING", "ACKNOWLEDGED") for e in findings)


def _examine(text: object, run: dict, rules: Rules, displayed: object, lang: str = "en") -> tuple[list[Violation], str | None]:
    """All the checks. Returns (violations, rendered text); the rendered text is None as soon as one check fails."""
    found: dict[tuple[str, int, int], Violation] = {}
    source = text if isinstance(text, str) else ""

    def refuse(code: str, message: str, start: int = 0, end: int = 0) -> None:
        if (code, start, end) not in found:
            line = source.count("\n", 0, start) + 1
            column = start - (source.rfind("\n", 0, start) + 1) + 1
            found[(code, start, end)] = Violation(code, message, start, end, line, column, _excerpt(source, start, end))

    if not isinstance(text, str):
        refuse("NOT_TEXT", "A text is expected")
    elif len(text) > rules.max_chars:
        refuse("TOO_LONG", f"The text has {len(text)} characters; the limit is {rules.max_chars}", rules.max_chars, rules.max_chars + 1)
    elif not text.strip():
        refuse("EMPTY", "The text is empty")
    if found:
        return list(found.values()), None
    assert isinstance(text, str)

    refs = references(text)
    inside = bytearray(len(text))
    for r in refs:
        inside[r.start:r.end] = b"\x01" * (r.end - r.start)

    for i, ch in enumerate(text):
        category = unicodedata.category(ch)
        if (category[0] == "C" and ch != "\n") or category in ("Zl", "Zp", "Mn", "Me"):
            refuse("INVISIBLE_CHARACTER", f"Invisible or combining character U+{ord(ch):04X}", i, i + 1)
        elif unicodedata.numeric(ch, None) is not None and not inside[i]:
            refuse("HARD_CODED_NUMBER", "A figure is written directly; cite the field of the run", i, i + 1)
        elif ch in SIGNS and not inside[i]:
            refuse("HARD_CODED_SIGN", "A sign or unit is written directly; it belongs to the cited figure", i, i + 1)
        elif ch not in ALLOWED:
            refuse("UNSUPPORTED_CHARACTER", f"Character U+{ord(ch):04X} is not allowed", i, i + 1)
        elif ch in "{}" and not inside[i]:
            refuse("MALFORMED_REFERENCE", "A reference is written {{format:pointer}}", i, i + 1)

    # Group adjacent digits and separators into one violation.
    for m in re.finditer(r"[0-9](?:[0-9.,:/   -]*[0-9])?", text):
        if any(("HARD_CODED_NUMBER", i, i + 1) in found for i in range(m.start(), m.end())):
            for i in range(m.start(), m.end()):
                found.pop(("HARD_CODED_NUMBER", i, i + 1), None)
            refuse("HARD_CODED_NUMBER", "A figure or date is written directly; cite the field of the run", m.start(), m.end())

    plain = [(("\0" if inside[i] else ch), i) for i, ch in enumerate(text)]
    folded = _fold(plain)
    for variant in (folded, _joined(folded), _unspaced(folded)):
        for start, end in _matches(rules.number_words, variant):
            refuse("HARD_CODED_NUMBER", "A number or date is written in words; cite the field of the run", start, end)
    for m in re.finditer(r"(?<![^\W_])[IVX]{2,}(?![^\W_])", "".join(c for c, _ in plain)):
        refuse("HARD_CODED_NUMBER", "A Roman numeral is written directly", m.start(), m.end())

    pieces: list[tuple[str, int]] = []
    last = 0
    for r in refs:
        # A neighbour must not change the figure: no digit, sign, letter or other reference against it.
        before, after = text[r.start - 1:r.start], text[r.end:r.end + 1]
        previous = text[:r.start].rstrip()
        if (before and not before.isspace() and before not in "(«“‘\"'[") or (after and not after.isspace() and after not in ".,;:!?)»”’\"']…"):
            refuse("ADJACENT_TO_REFERENCE", "A reference must stand alone", max(r.start - 1, 0), min(r.end + 1, len(text)))
        elif previous[-1:] in ("-", "–", "—") and not previous[:-1].rstrip().endswith("}}"):
            refuse("ADJACENT_TO_REFERENCE", "A dash before a figure reads as a minus sign", len(previous) - 1, r.end)
        word = re.search(r"([^\W\d_]+)\W*\Z", previous)
        if word and "".join(c for c, _ in _fold([(c, 0) for c in word.group(1)])) in rules.sign_words:
            refuse("ADJACENT_TO_REFERENCE", "The word before the reference changes its sign", len(previous) - len(word.group(0)), r.end)
        pieces.extend((c, last + i) for i, c in enumerate(text[last:r.start]))
        last = r.end
        try:
            pieces.extend((c, r.start) for c in render(run, r.body, rules.fields, lang))
        except SourceError as exc:
            refuse(exc.code, str(exc), r.start, r.end)
    pieces.extend((c, last + i) for i, c in enumerate(text[last:]))

    # Wording is checked on what the reader would see, values from the run included.
    folded = _fold(pieces)
    for variant in (folded, _joined(folded), _unspaced(folded)):
        for category, pattern in rules.forbidden:
            if category in CONDITIONAL and not _open_findings(run):
                continue
            for start, end in _matches(pattern, variant):
                refuse("FORBIDDEN_WORDING", f"Wording not allowed ({category})", start, max(end, start + 1))

    rendered = "".join(c for c, _ in pieces)
    if len(rendered) > rules.max_chars:
        refuse("TOO_LONG", "The text is too long once its figures are filled in")
    if not found and displayed is not None and displayed != rendered:
        refuse("DISPLAY_MISMATCH", "The text meant for display is not exactly the sourced text", 0, len(text))
    violations = sorted(found.values(), key=lambda v: (v.start, v.end, v.code))
    return violations, (None if violations else rendered)


def _check(rec: dict, seq: int, _earlier: list) -> str | None:
    """Shape of one journal line. A line that contradicts itself makes the journal invalid."""
    if set(rec) != RECORD_FIELDS:
        return "unexpected record structure"
    if type(rec["seq"]) is not int or rec["seq"] != seq:
        return f"sequence number is not {seq}"
    if rec["verdict"] not in ("ACCEPTED", "REJECTED") or not isinstance(rec["agent"], str) or not AGENT.match(rec["agent"]):
        return "unexpected verdict or agent"
    if not isinstance(rec["runId"], str) or not RUN_ID.match(rec["runId"]):
        return "unexpected run id"
    if not all(isinstance(rec[k], str) and SHA256.match(rec[k]) for k in ("runSha256", "configSha256", "textSha256")):
        return "unexpected fingerprint"
    if type(rec["textChars"]) is not int or rec["textChars"] < 0:
        return "unexpected text length"
    try:
        if datetime.fromisoformat(rec["recordedAt"]).tzinfo is None:
            return "recording time has no timezone"
    except (TypeError, ValueError):
        return "unexpected recording time"
    violations = rec["violations"]
    if not isinstance(violations, list) or not all(isinstance(v, dict) and set(v) == VIOLATION_FIELDS for v in violations):
        return "unexpected reasons"
    accepted = rec["verdict"] == "ACCEPTED"
    has_text = isinstance(rec["renderedSha256"], str) and bool(SHA256.match(rec["renderedSha256"]))
    if accepted != (not violations) or accepted != has_text or (not accepted and rec["renderedSha256"] is not None):
        return "the verdict contradicts its reasons"
    return None


def verify_journal(review: Path, expected_head: str | None = None) -> dict:
    """Verify controls.jsonl: every fingerprint, every line."""
    return ledger.verify_file(review / FILENAME, _check, expected_head)


def control_text(text: object, review: Path, agent: str, *, displayed: object = None, config: Path = CONFIG,
                 journal_excerpts: bool = True, lang: str = "en") -> ControlResult:
    """Accept or refuse a text for the committee, record the verdict, and return the text only if it is accepted.

    ``review`` is the folder of a saved review; the run is read from it, never supplied by the caller. ``displayed``
    is an already formatted version to compare, character for character, with the sourced text. With
    ``journal_excerpts=False`` the journal keeps codes and positions only (the result still carries the full reasons).
    """
    if not isinstance(agent, str) or not AGENT.match(agent):
        raise ControlUnavailable("The calling agent must be named")
    if lang not in LANGUAGES:
        raise ControlUnavailable("Unknown language")
    rules = load_rules(config)
    try:
        raw = safeio.read_private(review / "run_output.json")
        run = json.loads(raw.decode("utf-8"))
        run_id = run["reporting"]["runId"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        raise ControlUnavailable("The saved run cannot be read") from exc
    if not isinstance(run_id, str) or not RUN_ID.match(run_id) or run_id != review.name:
        raise ControlUnavailable("The saved run does not belong to this review")

    violations, rendered = _examine(text, run, rules, displayed, lang)
    shown = violations[:MAX_VIOLATIONS]
    content = text if isinstance(text, str) else ""

    def build(_earlier: list) -> dict:
        return {
            "recordedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "agent": agent,
            "verdict": "REJECTED" if violations else "ACCEPTED", "runId": run_id,
            "runSha256": hashlib.sha256(raw).hexdigest(), "configSha256": rules.sha256,
            "textSha256": hashlib.sha256(content.encode("utf-8", "surrogatepass")).hexdigest(), "textChars": len(content),
            "renderedSha256": hashlib.sha256(rendered.encode("utf-8")).hexdigest() if rendered is not None else None,
            "violations": [vars(v) if journal_excerpts else {**vars(v), "message": v.code, "excerpt": ""} for v in shown],
        }
    try:
        record = ledger.append(review / FILENAME, build, _check)
    except (ledger.ChainError, ledger.LedgerFull, OSError, ValueError) as exc:
        raise ControlUnavailable(f"The verdict could not be recorded: {exc}") from exc
    return ControlResult(not violations, rendered, tuple(violations), record)
