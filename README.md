<p align="center">
  <img src="assets/banner.svg" alt="pymatrix banner" width="100%">
</p>

<h1 align="center">pymatrix</h1>

<p align="center">
  <a href="https://github.com/llnzfr/pymatrix/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/llnzfr/pymatrix/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
  <img alt="Dependencies: none" src="https://img.shields.io/badge/dependencies-none-brightgreen">
  <a href="https://github.com/llnzfr/pymatrix/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/llnzfr/pymatrix?style=flat&logo=github"></a>
  <a href="https://7owy.fun"><img alt="Support on 7owy.fun" src="https://img.shields.io/badge/%E2%98%95_support-7owy.fun-ff6f91"></a>
</p>

Check that `requires-python`, your GitHub Actions test matrix and your Python
classifiers tell the same story.

Three places in a Python project say which interpreters it supports:
`[project].requires-python` in `pyproject.toml`, the `python-version` matrix of
your workflows, and the `Programming Language :: Python :: X.Y` classifiers.
They drift apart quietly: the minimum version gets dropped from CI after a
runner image changes while `requires-python` still promises it, a classifier
keeps advertising Python 3.9 long after the matrix moved to 3.10, or CI keeps
testing a version that `requires-python` now excludes. `pymatrix` reads all
three and lists every mismatch.

## Install

No dependencies; Python 3.11 or newer (uses the standard library `tomllib`).

```sh
pipx install git+https://github.com/llnzfr/pymatrix
# or
pip install git+https://github.com/llnzfr/pymatrix
```

Run it from a checkout without installing:

```sh
PYTHONPATH=src python -m pymatrix path/to/project
```

## Quick start

```sh
cd your-project
pymatrix
```

The example in [`example/`](example) has `requires-python = ">=3.10"`, a CI
matrix of 3.10, 3.11 and 3.12, and a leftover 3.9 classifier. It produces:

```text
pymatrix: 1 mismatch in example (requires-python ">=3.10"; CI tests 3.10, 3.11, 3.12)

pyproject.toml: classifier "Programming Language :: Python :: 3.9" is outside requires-python ">=3.10"

1 mismatch found
```

It exits with code 1 when something is off, so it works as a CI gate out of
the box; `--fail-on none` always exits 0. `--format github` gives workflow
annotations, and `--format json` prints the full result for other tools.

## What is checked

- **`ci-outside-requires`**: a workflow tests a Python version that
  `requires-python` does not allow. For example, `requires-python = ">=3.10"`
  with `"3.9"` in the matrix, or `>=3.10,<3.13` with `"3.13"`.
- **`ci-missing-minimum`**: the lowest version `requires-python` allows is
  never tested. Only checked when `requires-python` names a lower bound
  (`>=`, `~=` or `==`); a bare `>3.10` does not guess the next release.
- **`classifier-outside-requires`**: a `Programming Language :: Python :: X.Y`
  classifier lies outside `requires-python`. Classifiers such as
  `Python :: 3`, `Python :: 3 :: Only` and `Implementation :: CPython` are
  ignored.

`requires-python` specifiers understood: `>=`, `>`, `<=`, `<`, `==`, `!=`,
`~=`, wildcards (`==3.12.*`, `!=3.11.*`) and comma-separated clauses.

### How the CI versions are read

Every `.yml` / `.yaml` file under `.github/workflows/` is scanned for
`python-version:` entries:

- a single scalar: `python-version: "3.11"` or `python-version: 3.11`;
- an inline list: `python-version: ["3.10", "3.11"]`;
- a block list (`- "3.10"` lines), indented under the key or at the same
  indent as the key;
- quoted or unquoted, with a trailing `# comment`.

A workflow can have several `python-version:` keys (one per job); all of them
are read. A plain `python-version: ${{ matrix.python-version }}` reference
(such as the one in a `setup-python` step) is skipped silently, because the
matrix value itself is already read from the `strategy.matrix` list. Other
dynamic expressions (`${{ fromJSON(...) }}`) and non-version strings
(`pypy3.10`) are skipped with a note on stderr instead of being guessed.

Only `.github/workflows/` is read; `tox.ini`, `noxfile.py` and other files are
out of scope.

## Options

```text
pymatrix [PATH] [--format text|json|github] [--fail-on mismatches|none] [--version]
```

- `PATH` defaults to `.`; it must contain a `pyproject.toml` with
  `[project].requires-python`.
- `--fail-on mismatches` (default) exits 1 when at least one mismatch is
  found; `--fail-on none` exits 0.
- Exit codes: `0` clean, `1` mismatches found, `2` bad arguments, `PATH` not a
  directory, or `pyproject.toml` missing/unreadable/without
  `requires-python`/with an invalid `requires-python` specifier.

## Library use

```python
from pathlib import Path
from pymatrix import analyse

result = analyse(Path("example"))
for finding in result.findings:
    print(finding.file, finding.rule, finding.message)
print(result.ci_versions)   # {'.github/workflows/ci.yml': ['3.10', '3.11', '3.12']}
print(result.notes)         # skipped dynamic or non-version values
```

`analyse(root)` returns a `Result` with `requires_python`, `ci_versions`,
`python_classifiers`, `findings` and `notes`, and raises `ScanError` when the
project cannot be read. `parse_specifier`, `parse_version` and `spec_allows`
are exported for checking a single version against a specifier.

## Limitations

- CI versions are collected from `python-version` keys in
  `.github/workflows/` with a line-based reader, not a full YAML parser.
  Multi-line inline lists and values built from expressions other than the
  matrix are skipped with a note; `include:` / `exclude:` matrix entries are
  not inspected beyond any literal `python-version` lists.
- Prerelease versions (`3.14.0-rc.1`) are not understood.
- No check of `tox.ini`, `noxfile.py`, `setup.py` `python_requires` or
  workflows outside GitHub Actions.

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

MIT License.

## Support this project

If this tool saves you time, you can support its development with crypto:

| Coin | Address |
| --- | --- |
| Bitcoin (BTC) | `bc1qnj5js9852vjmumhcdaha4mnhc7xts35s72cgwj` |
| Ethereum (ETH and EVM chains) | `0x4d294f2d6Aa0561c57BaBF7Bb232F51cC478Ccbe` |
| Solana (SOL) | `2td52UovFixDkG745QpEkVZaACpBnH1EdDWKej9oihLy` |

More about me at [7owy.fun](https://7owy.fun) · GitHub [@llnzfr](https://github.com/llnzfr).
