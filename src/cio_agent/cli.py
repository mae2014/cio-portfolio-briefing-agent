"""Command-line entry point; read local files, generate Markdown, never trade."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .audit import write_audit
from .briefing import generate_briefing
from .export import write_run_output
from .loader import InputError, load_inputs
from .rules import collect_exceptions


def main(argv: list[str] | None = None, *, generated_meta: bool = False) -> int:
    """``generated_meta``: the local server's in-process statement that it wrote meta.json (contract 3.0, section 3.2).
    Deliberately not a command-line option: a user-supplied meta.json is DECLARED or NOT_DECLARED."""
    parser = argparse.ArgumentParser(description="Validate weekly inputs and generate a CIO briefing (no transactions).")
    parser.add_argument("--config", type=Path, required=True, help="YAML configuration file")
    parser.add_argument("--data-dir", type=Path, required=True, help="Directory containing input CSV/JSON files")
    parser.add_argument("--output", type=Path, default=Path("output/briefing.md"), help="Markdown output file")
    parser.add_argument("--audit-dir", type=Path, default=None, help="Audit evidence folder (default: sibling 'audit' of output)")
    parser.add_argument("--check-only", action="store_true", help="Validate inputs without writing a report")
    parser.add_argument("--run-output", type=Path, default=None,
                        help="Also export the run as JSON for the CIO Control frontend (contract/run_output.schema.json)")
    parser.add_argument("--allow-client-data", action="store_true",
                        help="Accept CONFIDENTIAL client files (local processing only); default refuses non-synthetic data")
    args = parser.parse_args(argv)
    audit_dir = args.audit_dir or (args.output.parent / "audit")
    if args.run_output is not None and args.run_output.exists():
        args.run_output.unlink()  # never leave a previous run's export behind a failed run
    try:
        inputs = load_inputs(args.config, args.data_dir, allow_client_data=args.allow_client_data,
                             generated_meta=generated_meta)
        if args.check_only:
            write_audit(audit_dir, status="VALIDATED_ONLY", config_path=args.config, data_dir=args.data_dir, briefing=None, exceptions=[])
            print("Inputs validated; source values remain unverified.")
            return 0
        report = generate_briefing(inputs)
        exceptions = collect_exceptions(inputs)
        audit_path = write_audit(audit_dir, status="DRAFT_CREATED", config_path=args.config, data_dir=args.data_dir, briefing=report, exceptions=exceptions)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        if args.run_output is not None:
            write_run_output(args.run_output, inputs=inputs, audit_path=audit_path, briefing_path=args.output, data_dir=args.data_dir)
            print(f"Wrote run output: {args.run_output}")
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
