import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pymatrix import analyse
from pymatrix.report import format_github, format_json, format_text
from util import project, workflow


class ReportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_text_clean(self):
        project(self.root, ">=3.10", ("3.10", "3.11"))
        workflow(self.root, ["3.10", "3.11"])

        text = format_text(analyse(self.root))

        self.assertEqual(
            text,
            f'pymatrix: no mismatches in {self.root.as_posix()} '
            '(requires-python ">=3.10"; CI tests 3.10, 3.11)',
        )

    def test_text_clean_without_ci_versions(self):
        project(self.root, ">=3.10", ("3.10",))

        text = format_text(analyse(self.root))

        self.assertIn('(requires-python ">=3.10"; no Python version found in workflows)', text)

    def test_text_with_one_mismatch(self):
        project(self.root, ">=3.11", ("3.10", "3.11"))
        workflow(self.root, ["3.11"])

        text = format_text(analyse(self.root))
        lines = text.splitlines()

        self.assertEqual(
            lines[0],
            f'pymatrix: 1 mismatch in {self.root.as_posix()} '
            '(requires-python ">=3.11"; CI tests 3.11)',
        )
        self.assertEqual(lines[1], "")
        self.assertTrue(lines[2].startswith("pyproject.toml: classifier "))
        self.assertEqual(lines[-1], "1 mismatch found")

    def test_text_with_two_mismatches(self):
        project(self.root, ">=3.11", ("3.10", "3.11"))
        workflow(self.root, ["3.10", "3.11"])

        text = format_text(analyse(self.root))
        lines = text.splitlines()

        self.assertTrue(lines[0].startswith(f"pymatrix: 2 mismatches in {self.root.as_posix()} "))
        self.assertTrue(lines[2].startswith(".github/workflows/ci.yml: CI tests Python 3.10, "))
        self.assertTrue(lines[3].startswith("pyproject.toml: classifier "))
        self.assertEqual(lines[-1], "2 mismatches found")

    def test_json_shape(self):
        project(self.root, ">=3.11", ("3.11",))
        workflow(self.root, ["3.10", "3.11"])

        data = json.loads(format_json(analyse(self.root)))

        self.assertEqual(data["root"], self.root.as_posix())
        self.assertEqual(data["requires_python"], ">=3.11")
        self.assertEqual(data["ci_versions"], {".github/workflows/ci.yml": ["3.10", "3.11"]})
        self.assertEqual(data["python_classifiers"], ["Programming Language :: Python :: 3.11"])
        self.assertEqual(
            data["findings"][0],
            {
                "rule": "ci-outside-requires",
                "file": ".github/workflows/ci.yml",
                "message": 'CI tests Python 3.10, which requires-python ">=3.11" does not allow',
            },
        )
        self.assertEqual(data["notes"], [])

    def test_github_annotations(self):
        project(self.root, ">=3.11", ("3.11",))
        workflow(self.root, ["3.10", "3.11"])

        text = format_github(analyse(self.root))
        lines = text.splitlines()

        self.assertEqual(
            lines[0],
            "::warning file=.github/workflows/ci.yml::CI tests Python 3.10, which "
            'requires-python ">=3.11" does not allow (pymatrix)',
        )
        self.assertEqual(lines[1], 'pymatrix: 1 mismatch, requires-python ">=3.11"')

    def test_github_clean_has_only_the_summary(self):
        project(self.root, ">=3.10", ("3.10",))
        workflow(self.root, ["3.10"])

        text = format_github(analyse(self.root))

        self.assertEqual(text, 'pymatrix: 0 mismatches, requires-python ">=3.10"')


if __name__ == "__main__":
    unittest.main()
