import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pymatrix import ScanError, analyse, parse_specifier, parse_version, spec_allows
from util import project, workflow, write


def allows(spec, version):
    return spec_allows(parse_specifier(spec), parse_version(version))


class SpecifierTests(unittest.TestCase):
    def test_versions_parse(self):
        self.assertEqual(parse_version("3.10"), (3, 10))
        self.assertEqual(parse_version("3.12.4"), (3, 12, 4))
        self.assertEqual(parse_version(" 3.13 "), (3, 13))
        self.assertIsNone(parse_version("3"))
        self.assertIsNone(parse_version("pypy3.10"))
        self.assertIsNone(parse_version("3.10.0.1"))
        self.assertIsNone(parse_version("${{ matrix.python-version }}"))

    def test_specifiers_allow_and_reject(self):
        self.assertTrue(allows(">=3.10", "3.10"))
        self.assertTrue(allows(">=3.10", "3.12.4"))
        self.assertFalse(allows(">=3.10", "3.9"))
        self.assertTrue(allows(">=3.10,<3.13", "3.12.9"))
        self.assertFalse(allows(">=3.10,<3.13", "3.13"))
        self.assertTrue(allows("~=3.11", "3.12"))
        self.assertFalse(allows("~=3.11", "4.0"))
        self.assertFalse(allows("~=3.11", "3.10"))
        self.assertTrue(allows("~=3.10.1", "3.10.9"))
        self.assertFalse(allows("~=3.10.1", "3.11"))
        self.assertTrue(allows("==3.11.*", "3.11.5"))
        self.assertFalse(allows("==3.11.*", "3.12"))
        self.assertTrue(allows("!=3.12.*", "3.11.2"))
        self.assertFalse(allows("!=3.12.*", "3.12.1"))
        self.assertTrue(allows(">=3.10, !=3.10.0", "3.10.1"))
        self.assertFalse(allows(">=3.10, !=3.10.0", "3.10"))

    def test_bad_specifiers_raise(self):
        for spec in ("", "=", "^3.10", ">=3.10,", "~=3", ">=3.10.0.1", ">=3.10.*"):
            with self.subTest(spec=spec), self.assertRaises(ScanError):
                parse_specifier(spec)


class AnalyseTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_clean_project_has_no_findings(self):
        project(self.root, ">=3.10", ("3.10", "3.11"))
        workflow(self.root, ["3.10", "3.11"])

        result = analyse(self.root)

        self.assertEqual(result.findings, [])
        self.assertEqual(result.ci_versions, {".github/workflows/ci.yml": ["3.10", "3.11"]})
        self.assertEqual(
            result.python_classifiers,
            [
                "Programming Language :: Python :: 3.10",
                "Programming Language :: Python :: 3.11",
            ],
        )
        self.assertEqual(result.notes, [])

    def test_ci_version_outside_requires_python(self):
        project(self.root, ">=3.10")
        workflow(self.root, ["3.9", "3.10", "3.11"])

        result = analyse(self.root)

        self.assertEqual(len(result.findings), 1)
        finding = result.findings[0]
        self.assertEqual(finding.rule, "ci-outside-requires")
        self.assertEqual(finding.file, ".github/workflows/ci.yml")
        self.assertIn("CI tests Python 3.9", finding.message)
        self.assertIn('">=3.10"', finding.message)

    def test_classifier_outside_requires_python(self):
        project(self.root, ">=3.11", ("3.10", "3.11"))
        workflow(self.root, ["3.11"])

        result = analyse(self.root)

        self.assertEqual(len(result.findings), 1)
        finding = result.findings[0]
        self.assertEqual(finding.rule, "classifier-outside-requires")
        self.assertEqual(finding.file, "pyproject.toml")
        self.assertIn("Programming Language :: Python :: 3.10", finding.message)
        self.assertIn("outside requires-python", finding.message)

    def test_missing_minimum_version_in_ci(self):
        project(self.root, ">=3.11", ("3.11", "3.12"))
        workflow(self.root, ["3.12", "3.13"])

        result = analyse(self.root)

        self.assertEqual(len(result.findings), 1)
        finding = result.findings[0]
        self.assertEqual(finding.rule, "ci-missing-minimum")
        self.assertEqual(finding.file, "pyproject.toml")
        self.assertIn("minimum supported Python 3.11", finding.message)

    def test_minimum_from_compatible_release_and_wildcard(self):
        project(self.root, "~=3.10", ("3.10", "3.11"))
        workflow(self.root, ["3.11"])

        result = analyse(self.root)

        self.assertEqual([f.rule for f in result.findings], ["ci-missing-minimum"])
        self.assertIn("Python 3.10", result.findings[0].message)

        project(self.root, "==3.12.*", ("3.12",))
        workflow(self.root, ["3.12"])
        self.assertEqual(analyse(self.root).findings, [])

        project(self.root, ">3.10", ("3.11",))
        workflow(self.root, ["3.11"])
        self.assertEqual(analyse(self.root).findings, [])

    def test_upper_bound_excludes_a_ci_version(self):
        project(self.root, ">=3.10,<3.13", ("3.10",))
        workflow(self.root, ["3.10", "3.13"])

        result = analyse(self.root)

        self.assertEqual([f.rule for f in result.findings], ["ci-outside-requires"])
        self.assertIn("CI tests Python 3.13", result.findings[0].message)

    def test_inline_and_block_lists_are_read(self):
        project(self.root, ">=3.10", ("3.10",))
        write(
            self.root,
            ".github/workflows/ci.yml",
            "jobs:\n"
            "  a:\n"
            "    strategy:\n"
            "      matrix:\n"
            '        python-version: [ "3.10", \'3.11\' ]\n'
            "  b:\n"
            "    strategy:\n"
            "      matrix:\n"
            "        python-version:\n"
            "          - 3.12\n"
            '          - "3.13" # newest\n',
        )

        result = analyse(self.root)

        self.assertEqual(result.findings, [])
        self.assertEqual(
            result.ci_versions[".github/workflows/ci.yml"],
            ["3.10", "3.11", "3.12", "3.13"],
        )

    def test_block_list_can_sit_at_the_key_indent(self):
        project(self.root, ">=3.10", ("3.10",))
        write(
            self.root,
            ".github/workflows/ci.yml",
            "jobs:\n"
            "  test:\n"
            "    strategy:\n"
            "      matrix:\n"
            "        python-version:\n"
            '        - "3.10"\n'
            '        - "3.11"\n'
            "        os: [ubuntu-latest]\n",
        )

        result = analyse(self.root)

        self.assertEqual(result.notes, [])
        self.assertEqual(result.ci_versions[".github/workflows/ci.yml"], ["3.10", "3.11"])
        self.assertEqual(result.findings, [])

    def test_dynamic_and_non_version_values_are_skipped_with_notes(self):
        project(self.root, ">=3.11", ("3.11",))
        write(
            self.root,
            ".github/workflows/ci.yml",
            "jobs:\n"
            "  plan:\n"
            "    steps:\n"
            "      - run: echo\n"
            "        with:\n"
            "          python-version: ${{ fromJSON(needs.plan.outputs.matrix) }}\n"
            "  test:\n"
            "    strategy:\n"
            "      matrix:\n"
            "        python-version:\n"
            '          - "3.11"\n'
            "          - pypy3.10\n"
            "    steps:\n"
            "      - uses: actions/setup-python@v6\n"
            "        with:\n"
            "          python-version: ${{ matrix.python-version }}\n",
        )

        result = analyse(self.root)

        self.assertEqual(result.findings, [])
        self.assertEqual(result.ci_versions[".github/workflows/ci.yml"], ["3.11"])
        self.assertEqual(len(result.notes), 2)
        self.assertTrue(any("${{" in note for note in result.notes))
        self.assertTrue(any("pypy3.10" in note for note in result.notes))

    def test_several_workflows_report_per_file_and_read_yaml_extension(self):
        project(self.root, ">=3.10")
        workflow(self.root, ["3.10"], ".github/workflows/a.yml")
        workflow(self.root, ["3.9"], ".github/workflows/b.yaml")

        result = analyse(self.root)

        self.assertEqual(sorted(result.ci_versions), [".github/workflows/a.yml", ".github/workflows/b.yaml"])
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0].file, ".github/workflows/b.yaml")

    def test_no_workflows_folder_is_clean(self):
        project(self.root, ">=3.10")

        result = analyse(self.root)

        self.assertEqual(result.findings, [])
        self.assertEqual(result.ci_versions, {})
        self.assertEqual(result.notes, [])

    def test_workflow_without_python_version_skips_the_minimum_check(self):
        project(self.root, ">=3.11", ("3.11",))
        write(self.root, ".github/workflows/ci.yml", "jobs:\n  test:\n    steps:\n      - run: pytest\n")

        result = analyse(self.root)

        self.assertEqual(result.findings, [])
        self.assertEqual(result.ci_versions, {})

    def test_non_python_classifiers_are_ignored(self):
        project(self.root, ">=3.10", ("3.10", "3.11"))
        write(
            self.root,
            "pyproject.toml",
            '[project]\nname = "sample"\nrequires-python = ">=3.10"\nclassifiers = [\n'
            '  "Programming Language :: Python :: 3 :: Only",\n'
            '  "Programming Language :: Python :: Implementation :: CPython",\n'
            '  "Topic :: Software Development :: Quality Assurance",\n'
            '  "Programming Language :: Python :: 3.10",\n'
            "]\n",
        )
        workflow(self.root, ["3.10"])

        result = analyse(self.root)

        self.assertEqual(result.python_classifiers, ["Programming Language :: Python :: 3.10"])
        self.assertEqual(result.findings, [])

    def test_missing_pyproject_raises(self):
        with self.assertRaises(ScanError) as caught:
            analyse(self.root)
        self.assertIn("pyproject.toml not found", str(caught.exception))

    def test_missing_requires_python_raises(self):
        write(self.root, "pyproject.toml", '[project]\nname = "sample"\n')
        with self.assertRaises(ScanError) as caught:
            analyse(self.root)
        self.assertIn("requires-python", str(caught.exception))

    def test_invalid_toml_raises(self):
        write(self.root, "pyproject.toml", "[project\nname = ")
        with self.assertRaises(ScanError) as caught:
            analyse(self.root)
        self.assertIn("cannot read pyproject.toml", str(caught.exception))

    def test_invalid_requires_python_raises(self):
        write(self.root, "pyproject.toml", '[project]\nrequires-python = "^3.10"\n')
        with self.assertRaises(ScanError) as caught:
            analyse(self.root)
        self.assertIn("invalid requires-python", str(caught.exception))

    def test_own_project_is_clean(self):
        own = Path(__file__).resolve().parent.parent
        result = analyse(own)
        self.assertEqual(result.findings, [])


if __name__ == "__main__":
    unittest.main()
