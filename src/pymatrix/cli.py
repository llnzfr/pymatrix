"""Command-line entry point for pymatrix."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .report import format_github, format_json, format_text
from .scanner import ScanError, analyse


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pymatrix",
        description="Check that requires-python, the CI test matrix and the classifiers agree.",
    )
    parser.add_argument(
        "path", nargs="?", default=".", help="project directory (default: %(default)s)"
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="output format (default: %(default)s)",
    )
    parser.add_argument(
        "--fail-on",
        choices=("mismatches", "none"),
        default="mismatches",
        help="when to exit with status 1 (default: %(default)s)",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    args = parser.parse_args(argv)

    root = Path(args.path)
    if not root.is_dir():
        parser.error(f"{args.path} is not a directory")
    try:
        result = analyse(root)
    except ScanError as exc:
        parser.error(str(exc))

    for note in result.notes:
        print(f"pymatrix: note: {note}", file=sys.stderr)

    if args.format == "json":
        output = format_json(result)
    elif args.format == "github":
        output = format_github(result)
    else:
        output = format_text(result)
    print(output)

    if args.fail_on == "mismatches" and result.findings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
