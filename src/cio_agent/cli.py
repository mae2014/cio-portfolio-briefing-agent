"""Command-line entry point; read local files, generate Markdown, never trade."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .audit import write_audit
from .briefing import generate_briefing
from .loader import InputError, load_inputs
from .rules import allocations, liquidity_outlook, manager_watchlist, open_exceptions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate weekly inputs and generate a CIO briefing (no transactions).")
    parser.add_argument("--config", type=Path, required=True, help="YAML configuration file")
    parser.add_argument("--data-dir", type=Path, required=True, help="Directory containing input CSV/JSON files")
    parser.add_argument("--output", type=Path, default=Path("output/briefing.md"), help="Markdown output file")
    parser.add_argument("--audit-dir", type=Path, default=None, help="Audit evidence folder (default: sibling 'audit' of output)")
    parser.add_argument("--check-only", action="store_true", help="Validate inputs without writing a report")
    args = parser.parse_args(argv)
    audit_dir = args.audit_dir or (args.output.parent / "audit")
    try:
        inputs = load_inputs(args.config, args.data_dir)
        if args.check_only:
            write_audit(audit_dir, status="VALIDATED_ONLY", config_path=args.config, data_dir=args.data_dir, briefing=None, exceptions=[])
            print("Inputs validated; source values remain unverified.")
            return 0
        report = generate_briefing(inputs)
        exceptions: list[dict[str, object]] = []
        for item in allocations(inputs):
            if item.status == "BREACH" or item.concentration_status == "BREACH":
                exceptions.append({"type": "allocation_or_concentration", "asset_class": item.asset_class, "status": item.status, "concentration": item.concentration_status})
        for item in liquidity_outlook(inputs):
            if item.status == "CONSTRAINT":
                exceptions.append({"type": "liquidity", "period": item.period, "projected_cash": item.projected_cash})
        for item in open_exceptions(inputs):
            exceptions.append({"type": "compliance", "id": item["exception_id"], "materiality": item["materiality"]})
        for item in manager_watchlist(inputs):
            exceptions.append({"type": "manager_watch", "manager": item["manager"]})
        write_audit(audit_dir, status="DRAFT_CREATED", config_path=args.config, data_dir=args.data_dir, briefing=report, exceptions=exceptions)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    except (InputError, OSError) as exc:
        try:
            write_audit(audit_dir, status="BLOCKED_DATA_QUALITY", config_path=args.config, data_dir=args.data_dir, briefing=None, exceptions=[{"type": "data_quality", "message": str(exc)}], errors=[str(exc)])
        except OSError as audit_exc:
            print(f"AUDIT ERROR: {audit_exc}", file=sys.stderr)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote briefing: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
