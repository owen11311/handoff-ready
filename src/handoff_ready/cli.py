"""Command line interface for handoff-ready."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import TEMPLATE, check_file, check_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="handoff-ready",
        description="Check that a Markdown handoff note can actually be resumed by the next person or agent.",
    )
    parser.add_argument("--version", action="version", version=f"handoff-ready {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser(
        "check",
        help="check handoff files, directories (searched recursively for .md), or - for stdin",
    )
    check.add_argument("files", nargs="+", type=Path)
    check.add_argument("--format", choices=("text", "json"), default="text")
    check.add_argument(
        "--strict",
        action="store_true",
        help="treat warnings as failures (exit 1)",
    )
    check.add_argument(
        "--no-freshness",
        action="store_true",
        help="skip freshness warnings (date, done evidence, next conditions)",
    )
    check.add_argument(
        "--max-lines",
        type=int,
        default=200,
        help="warn when a handoff is longer than this many lines (0 disables)",
    )

    init = sub.add_parser("init", help="write a handoff template")
    init.add_argument("file", type=Path)
    init.add_argument("--force", action="store_true", help="overwrite an existing file")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "init":
        if args.file.exists() and not args.force:
            print(f"refusing to overwrite existing file: {args.file}", file=sys.stderr)
            return 2
        args.file.parent.mkdir(parents=True, exist_ok=True)
        args.file.write_text(TEMPLATE, encoding="utf-8")
        print(f"wrote template: {args.file}")
        return 0

    paths: list[Path] = []
    for path in args.files:
        if str(path) == "-":
            paths.append(path)
        elif path.is_dir():
            found = sorted(path.rglob("*.md"))
            if not found:
                print(f"no .md files under {path}", file=sys.stderr)
                return 2
            paths.extend(found)
        else:
            paths.append(path)

    reports = []
    for path in paths:
        try:
            if str(path) == "-":
                reports.append(
                    check_text(
                        sys.stdin.read(), Path("<stdin>"),
                        max_lines=args.max_lines,
                        freshness=not args.no_freshness,
                    )
                )
            else:
                reports.append(check_file(path, max_lines=args.max_lines, freshness=not args.no_freshness))
        except OSError as exc:
            print(f"cannot read {path}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        except UnicodeDecodeError:
            print(f"cannot read {path}: not valid UTF-8", file=sys.stderr)
            return 2

    if args.format == "json":
        print(json.dumps([r.to_dict() for r in reports], ensure_ascii=False, indent=2))
    else:
        for report in reports:
            if not report.issues:
                print(f"{report.path}: OK")
            for issue in report.issues:
                location = f"{report.path}:{issue.line}" if issue.line else report.path
                print(f"{location}: {issue.level} [{issue.code}] {issue.message}")
            for clue in report.clues:
                location = f"{report.path}:{clue.line}" if clue.line else report.path
                print(f"{location}: clue [{clue.kind}] {clue.text}")

    failed = any(not r.ok for r in reports)
    if args.strict and any(r.warnings for r in reports):
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
