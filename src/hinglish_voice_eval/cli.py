"""Command line interface.

Exit code is 0 when the pass rate meets --min-pass-rate (default: all cases
must pass), 1 when it does not, and 2 for usage/loading errors. That makes
it usable directly as a CI step.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agent import HttpAgent, MockAgent
from .cases import load_cases
from .report import format_table
from .runner import run_cases


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hinglish-voice-eval",
        description="Eval harness for Hindi/Hinglish voice agents (transcripts only).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run test cases against an agent")
    run.add_argument("cases", help="path to a YAML cases file")
    run.add_argument(
        "--agent", choices=["mock", "http"], default="mock",
        help="mock (default, no API key) or http",
    )
    run.add_argument("--url", help="endpoint URL, required with --agent http")
    run.add_argument("--json", metavar="PATH", help="also write JSON report to PATH")
    run.add_argument(
        "--min-pass-rate", type=float, default=1.0,
        help="pass rate needed for exit code 0 (default 1.0 = all pass)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        cases = load_cases(args.cases)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.agent == "http":
        if not args.url:
            print("error: --url is required with --agent http", file=sys.stderr)
            return 2
        agent = HttpAgent(args.url)
    else:
        agent = MockAgent()

    try:
        report = run_cases(cases, agent)
    except Exception as exc:  # agent/HTTP errors should fail the run, not crash silently
        print(f"error: agent failed: {exc}", file=sys.stderr)
        return 2

    print(format_table(report))

    if args.json:
        Path(args.json).write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"\nJSON report written to {args.json}")

    return 0 if report.pass_rate >= args.min_pass_rate else 1


if __name__ == "__main__":
    raise SystemExit(main())
