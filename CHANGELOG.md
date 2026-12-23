# Changelog

## 0.1.0 - 2026-12-23

First release.

- `pymatrix [PATH]` reads `[project].requires-python` and the Python version
  classifiers from `pyproject.toml`, collects the `python-version` values of
  every workflow under `.github/workflows/`, and reports mismatches:
  - CI tests a Python version that `requires-python` does not allow;
  - CI never tests the minimum version `requires-python` allows;
  - a `Programming Language :: Python :: X.Y` classifier sits outside
    `requires-python`.
- Understands `python-version` as a single scalar, an inline list and a block
  list, quoted or unquoted, with or without a trailing comment. Dynamic values
  (`${{ ... }}`), `pypy...` and other non-version strings are skipped with a
  note on stderr; a workflow can mix `python-version` with other matrix keys.
- `requires-python` specifiers: `>=`, `>`, `<=`, `<`, `==`, `!=`, `~=`,
  wildcards (`==3.12.*`, `!=3.11.*`) and comma-separated clauses.
- `--fail-on mismatches|none`; output formats `text`, `json` and `github`
  (workflow annotations); exit codes 0 clean, 1 mismatches, 2 errors.
- Zero dependencies (standard library `tomllib`), Python 3.11+; CI runs the
  tests on Python 3.11 to 3.14.
