"""Shared by the Analyst tests: a saved review and a fake provider. No network."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from cio_agent.providers import ProviderReply

ROOT = Path(__file__).resolve().parents[1]
BASE = json.loads((ROOT / "contract" / "examples" / "valid_with_findings.json").read_text(encoding="utf-8"))
KEY = "sk-ant-test-SECRET-0123456789"  # not a real key


def save(workspace: Path, run: dict | None = None) -> Path:
    run = copy.deepcopy(BASE) if run is None else run
    folder = workspace / "reviews" / run["reporting"]["runId"]
    folder.mkdir(parents=True)
    (folder / "run_output.json").write_text(json.dumps(run), encoding="utf-8")
    return folder


def index(run: dict, collection: str, **match) -> int:
    return next(i for i, x in enumerate(run[collection]) if all(x[k] == v for k, v in match.items()))


def blocks(*pairs) -> str:
    return json.dumps({"blocks": [{"template": t, "ref": r} for t, r in pairs]})


def good_summary(run: dict | None = None) -> str:
    run = BASE if run is None else run
    return blocks(("allocation_breach", f"/policy/{index(run, 'policy', status='BREACH')}"), ("liquidity_constraint", "/liquidity/0"),
                  ("compliance_high", f"/exceptions/{index(run, 'exceptions', materiality='HIGH')}"),
                  ("manager_watch", f"/exceptions/{index(run, 'exceptions', category='Manager Oversight')}"))


class FakeProvider:
    """Replies in order; an exception in the list is raised; a callable is called."""

    name = "fake"

    def __init__(self, *replies, ready=None):
        self.replies, self.requests, self.not_ready = list(replies), [], ready

    def ready(self):
        return self.not_ready

    def complete(self, request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        if callable(reply) and not isinstance(reply, type):
            reply = reply()
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, ProviderReply) else ProviderReply(text=reply, input_tokens=1200, output_tokens=80, model=request.model)
