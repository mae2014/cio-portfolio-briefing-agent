"""A workspace with two saved reviews and real journals, for the backup, integrity and log tests. Temporary folders only."""

from __future__ import annotations

import copy
from pathlib import Path

from analyst_helpers import BASE, save

from cio_agent.analyst import load_config
from cio_agent.consent import record_consent, scope_of
from cio_agent.decisions import append_decision, parse_request

SECOND = "20261126T090000Z-0123456789ab"
SECOND_NAME = "Fondation Kribi pour l'Éducation (fictive)"


def decide(folder: Path, run: dict, n: int = 2) -> None:
    items = {r["id"] for r in run["reviewQueue"]}
    for i, item in enumerate(sorted(items)[:n]):
        append_decision(folder, parse_request({"item": item, "decision": "DEFER", "author": "Awa Ndiaye",
                                               "comment": f"Revoir au prochain comité {i}"}, items), items)


def workspace(root: Path) -> dict:
    """workspace/ with review A (BASE) and review B (another run id and institution), three decisions each and a consent."""
    ws = root / "workspace"
    a = save(ws)
    run_b = copy.deepcopy(BASE)
    run_b["reporting"].update(runId=SECOND, institution=SECOND_NAME)
    b = save(ws, run_b)
    decide(a, BASE, 3)
    decide(b, run_b, 3)
    config = load_config()
    record_consent(ws, "GRANT", "Awa Ndiaye", scope_of(config), config)
    (a / "settings.json").write_text('{"institution": "Illustrative Investment Office (synthetic)"}', encoding="utf-8")
    return {"ws": ws, "a": a, "b": b, "run_b": run_b}


def flip(path: Path, line: int = 1) -> None:
    """Change one byte inside the given line (1-based) of a JSON-lines file: a letter of the author's name."""
    raw = bytearray(path.read_bytes())
    start = 0
    for _ in range(line - 1):
        start = raw.index(b"\n", start) + 1
    at = raw.index(b"Awa", start) + 1
    raw[at] = ord("x")
    path.write_bytes(bytes(raw))


def files(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}
