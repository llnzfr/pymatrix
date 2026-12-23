"""Shared helpers for the pymatrix tests."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path

from pymatrix.cli import main


def write(root: Path, rel: str, text: str = "") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def project(root: Path, requires: str = ">=3.10", classifiers: tuple[str, ...] = ("3.10", "3.11")) -> None:
    lines = [
        "[project]",
        'name = "sample"',
        'version = "0.1.0"',
        f'requires-python = "{requires}"',
        "classifiers = [",
        *[f'  "Programming Language :: Python :: {version}",' for version in classifiers],
        "]",
        "",
    ]
    write(root, "pyproject.toml", "\n".join(lines))


def workflow(root: Path, versions, rel: str = ".github/workflows/ci.yml") -> Path:
    listing = "\n".join(f'          - "{version}"' for version in versions)
    text = (
        "name: CI\n"
        "jobs:\n"
        "  test:\n"
        "    strategy:\n"
        "      matrix:\n"
        "        python-version:\n"
        f"{listing}\n"
        "    steps:\n"
        "      - run: pytest\n"
    )
    return write(root, rel, text)


def run_cli(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


__all__ = ["project", "run_cli", "workflow", "write"]
