import contextlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pymatrix import __version__
from pymatrix.cli import main
from util import project, run_cli, workflow, write

EXAMPLE = Path(__file__).resolve().parent.parent / "example"


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_clean_project_exits_zero(self):
        project(self.root, ">=3.10", ("3.10",))
        workflow(self.root, ["3.10"])

        code, out, err = run_cli(str(self.root))

        self.assertEqual(code, 0)
        self.assertIn("no mismatches in ", out)
        self.assertEqual(err, "")

    def test_mismatch_exits_one(self):
        project(self.root, ">=3.11", ("3.10", "3.11"))
        workflow(self.root, ["3.11"])

        code, out, err = run_cli(str(self.root))

        self.assertEqual(code, 1)
        self.assertIn("classifier", out)
        self.assertIn("1 mismatch found", out)
        self.assertEqual(err, "")

    def test_fail_on_none_exits_zero(self):
        project(self.root, ">=3.11", ("3.10", "3.11"))
        workflow(self.root, ["3.11"])

        code, out, _ = run_cli(str(self.root), "--fail-on", "none")

        self.assertEqual(code, 0)
        self.assertIn("1 mismatch found", out)

    def test_json_format(self):
        project(self.root, ">=3.11", ("3.11",))
        workflow(self.root, ["3.10", "3.11"])

        code, out, _ = run_cli(str(self.root), "--format", "json")

        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["findings"][0]["rule"], "ci-outside-requires")
        self.assertEqual(data["requires_python"], ">=3.11")

    def test_github_format(self):
        project(self.root, ">=3.11", ("3.11",))
        workflow(self.root, ["3.10", "3.11"])

        code, out, _ = run_cli(str(self.root), "--format", "github")

        self.assertEqual(code, 1)
        self.assertIn("::warning file=.github/workflows/ci.yml::", out)
        self.assertIn('pymatrix: 1 mismatch, requires-python ">=3.11"', out)

    def test_missing_directory_exits_two(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            main([str(self.root / "missing")])

        self.assertEqual(caught.exception.code, 2)
        self.assertIn("is not a directory", err.getvalue())

    def test_missing_pyproject_exits_two(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            main([str(self.root)])

        self.assertEqual(caught.exception.code, 2)
        self.assertIn("pyproject.toml not found", err.getvalue())

    def test_invalid_requires_python_exits_two(self):
        write(self.root, "pyproject.toml", '[project]\nrequires-python = "^3.10"\n')
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            main([str(self.root)])

        self.assertEqual(caught.exception.code, 2)
        self.assertIn("invalid requires-python", err.getvalue())

    def test_notes_go_to_stderr(self):
        project(self.root, ">=3.11", ("3.11",))
        write(
            self.root,
            ".github/workflows/ci.yml",
            "jobs:\n"
            "  test:\n"
            "    strategy:\n"
            "      matrix:\n"
            "        python-version:\n"
            "          - ${{ fromJSON(needs.plan.outputs.matrix) }}\n"
            '          - "3.11"\n',
        )

        code, out, err = run_cli(str(self.root))

        self.assertEqual(code, 0)
        self.assertIn("no mismatches", out)
        self.assertIn("pymatrix: note: .github/workflows/ci.yml: skipped non-version python-version", err)

    def test_version(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as caught:
            main(["--version"])

        self.assertEqual(caught.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"pymatrix {__version__}")

    def test_bad_format_is_a_usage_error(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            main([str(self.root), "--format", "xml"])

        self.assertEqual(caught.exception.code, 2)
        self.assertIn("invalid choice", err.getvalue())

    def test_example_project(self):
        code, out, err = run_cli(str(EXAMPLE))

        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertIn("pymatrix: 1 mismatch in ", out)
        self.assertIn('CI tests 3.10, 3.11, 3.12', out)
        self.assertIn(
            'pyproject.toml: classifier "Programming Language :: Python :: 3.9" is outside '
            'requires-python ">=3.10"',
            out,
        )


if __name__ == "__main__":
    unittest.main()
