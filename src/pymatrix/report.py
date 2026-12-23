"""Render pymatrix results as text, JSON or GitHub Actions annotations."""

from __future__ import annotations

import json

from .scanner import Result


def _mismatches(count: int) -> str:
    return f"{count} mismatch" if count == 1 else f"{count} mismatches"


def _context(result: Result) -> str:
    versions = result.all_ci_versions()
    if not versions:
        ci = "no Python version found in workflows"
    else:
        ci = "CI tests " + ", ".join(versions)
    return f'requires-python "{result.requires_python}"; {ci}'


def format_json(result: Result) -> str:
    return json.dumps(result.to_dict(), indent=2, sort_keys=True)


def format_text(result: Result) -> str:
    context = _context(result)
    if not result.findings:
        return f"pymatrix: no mismatches in {result.root} ({context})"
    lines = [
        f"pymatrix: {_mismatches(len(result.findings))} in {result.root} ({context})",
        "",
    ]
    for finding in result.findings:
        lines.append(f"{finding.file}: {finding.message}")
    lines.append("")
    lines.append(f"{_mismatches(len(result.findings))} found")
    return "\n".join(lines)


def format_github(result: Result) -> str:
    lines = [
        f"::warning file={finding.file}::{finding.message} (pymatrix)"
        for finding in result.findings
    ]
    lines.append(
        f"pymatrix: {_mismatches(len(result.findings))}, "
        f'requires-python "{result.requires_python}"'
    )
    return "\n".join(lines)
