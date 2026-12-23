"""Compare requires-python with the CI matrix and trove classifiers."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?$")
SPEC_RE = re.compile(r"^(~=|==|!=|<=|>=|<|>)\s*(\d+(?:\.\d+){0,2})(\.\*)?$")
CLASSIFIER_RE = re.compile(r"^Programming Language :: Python :: (\d+\.\d+)$")
PYTHON_VERSION_KEY = re.compile(r"^(\s*)(?:-\s+)?python-version\s*:\s*(.*)$")


class ScanError(Exception):
    """The project cannot be checked (missing files, invalid requires-python)."""


@dataclass(frozen=True)
class Finding:
    rule: str
    file: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"rule": self.rule, "file": self.file, "message": self.message}


@dataclass(frozen=True)
class Clause:
    op: str
    version: tuple[int, ...]
    wildcard: bool


@dataclass
class Result:
    root: str
    requires_python: str
    ci_versions: dict[str, list[str]]
    python_classifiers: list[str]
    findings: list[Finding]
    notes: list[str]

    def all_ci_versions(self) -> list[str]:
        seen: list[str] = []
        for versions in self.ci_versions.values():
            for version in versions:
                if version not in seen:
                    seen.append(version)
        return sorted(seen, key=parse_version)

    def to_dict(self) -> dict[str, object]:
        return {
            "root": self.root,
            "requires_python": self.requires_python,
            "ci_versions": {key: list(value) for key, value in sorted(self.ci_versions.items())},
            "python_classifiers": list(self.python_classifiers),
            "findings": [finding.to_dict() for finding in self.findings],
            "notes": list(self.notes),
        }


def parse_version(text: str) -> tuple[int, ...] | None:
    match = VERSION_RE.match(text.strip())
    if match is None:
        return None
    parts = [int(match.group(1)), int(match.group(2))]
    if match.group(3) is not None:
        parts.append(int(match.group(3)))
    return tuple(parts)


def format_version(version: tuple[int, ...]) -> str:
    return ".".join(str(part) for part in version)


def _cmp(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    length = max(len(left), len(right))
    a = left + (0,) * (length - len(left))
    b = right + (0,) * (length - len(right))
    return (a > b) - (a < b)


def parse_specifier(spec: str) -> list[Clause]:
    text = spec.strip()
    if not text:
        raise ScanError("requires-python is empty")
    clauses: list[Clause] = []
    for raw in text.split(","):
        part = raw.strip()
        if not part:
            raise ScanError(f"invalid requires-python {spec!r}: empty clause")
        match = SPEC_RE.match(part)
        if match is None:
            raise ScanError(f"invalid requires-python {spec!r}: cannot read {part!r}")
        op, raw_version, star = match.groups()
        version = parse_version(raw_version)
        if version is None or (star and op not in ("==", "!=")):
            raise ScanError(f"invalid requires-python {spec!r}: cannot read {part!r}")
        if op == "~=" and len(version) < 2:
            raise ScanError(f"invalid requires-python {spec!r}: ~= needs a minor version")
        clauses.append(Clause(op=op, version=version, wildcard=bool(star)))
    return clauses


def _clause_allows(clause: Clause, version: tuple[int, ...]) -> bool:
    op = clause.op
    if op in ("==", "!=") and clause.wildcard:
        same = version[: len(clause.version)] == clause.version
        return same if op == "==" else not same
    if op == "~=":
        if _cmp(version, clause.version) < 0:
            return False
        upper = clause.version[:-2] + (clause.version[-2] + 1,)
        return version[: len(upper)] < upper
    if op in ("==", "!="):
        equal = _cmp(version, clause.version) == 0
        return equal if op == "==" else not equal
    comparison = _cmp(version, clause.version)
    if op == ">=":
        return comparison >= 0
    if op == ">":
        return comparison > 0
    if op == "<=":
        return comparison <= 0
    return comparison < 0


def spec_allows(clauses: list[Clause], version: tuple[int, ...]) -> bool:
    return all(_clause_allows(clause, version) for clause in clauses)


def _minimum(clauses: list[Clause]) -> tuple[int, ...] | None:
    candidates = [
        clause.version for clause in clauses if clause.op in (">=", "~=", "==")
    ]
    if not candidates:
        return None
    best = candidates[0]
    for candidate in candidates[1:]:
        if _cmp(candidate, best) > 0:
            best = candidate
    if not spec_allows(clauses, best):
        return None
    return best


def _clean_scalar(raw: str) -> str | None:
    text = raw.strip()
    if not text or text.startswith("#"):
        return None
    if text[0] in ("'", '"'):
        quote = text[0]
        end = text.find(quote, 1)
        value = text[1:end] if end > 0 else text[1:]
        return value.strip() or None
    value = text.split("#", 1)[0].strip()
    return value or None


def _collect(
    scalar: str | None,
    rel: str,
    raw: str,
    found: list[str],
    notes: list[str],
) -> None:
    if scalar is None:
        notes.append(f"{rel}: could not read python-version {raw!r}")
        return
    # A setup-python step usually repeats the matrix value: skip it silently, the matrix itself is read above.
    if re.fullmatch(r"\$\{\{\s*matrix\.[\w-]+\s*\}\}", scalar):
        return
    version = parse_version(scalar)
    if version is None:
        notes.append(f"{rel}: skipped non-version python-version {scalar!r}")
        return
    text = format_version(version)
    if text not in found:
        found.append(text)


def _versions_in_workflow(text: str, rel: str, notes: list[str]) -> list[str]:
    found: list[str] = []
    lines = text.replace("\r", "").split("\n")
    index = 0
    while index < len(lines):
        match = PYTHON_VERSION_KEY.match(lines[index])
        if match is None:
            index += 1
            continue
        indent = len(match.group(1))
        raw_value = match.group(2).strip()
        if raw_value.startswith("#"):
            raw_value = ""
        if raw_value == "":
            item = index + 1
            while item < len(lines):
                candidate = lines[item]
                stripped = candidate.strip()
                if not stripped or stripped.startswith("#"):
                    item += 1
                    continue
                candidate_indent = len(candidate) - len(candidate.lstrip())
                if candidate_indent < indent or not stripped.startswith("-"):
                    break
                scalar = _clean_scalar(stripped[1:])
                _collect(scalar, rel, stripped[1:].strip(), found, notes)
                item += 1
            index = item
            continue
        if raw_value.startswith("["):
            close = raw_value.rfind("]")
            inner = raw_value[1:close] if close > 0 else raw_value[1:]
            for part in inner.split(","):
                scalar = _clean_scalar(part)
                _collect(scalar, rel, part.strip(), found, notes)
        else:
            scalar = _clean_scalar(raw_value)
            _collect(scalar, rel, raw_value, found, notes)
        index += 1
    return found


def _workflow_files(root: Path) -> list[Path]:
    folder = root / ".github" / "workflows"
    if not folder.is_dir():
        return []
    return [
        path
        for path in sorted(folder.iterdir())
        if path.is_file() and path.suffix in (".yml", ".yaml")
    ]


def _load_project(root: Path) -> tuple[str, list[str]]:
    path = root / "pyproject.toml"
    if not path.is_file():
        raise ScanError(f"pyproject.toml not found in {root.as_posix()}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ScanError(f"cannot read pyproject.toml: {exc}") from exc
    project = data.get("project")
    if not isinstance(project, dict):
        raise ScanError("pyproject.toml has no [project] table")
    spec = project.get("requires-python")
    if not isinstance(spec, str) or not spec.strip():
        raise ScanError("pyproject.toml has no [project].requires-python")
    classifiers = project.get("classifiers", [])
    if not isinstance(classifiers, list) or not all(
        isinstance(entry, str) for entry in classifiers
    ):
        raise ScanError("pyproject.toml classifiers must be a list of strings")
    return spec.strip(), classifiers


def analyse(root: Path) -> Result:
    """Check one project: requires-python against workflows and classifiers."""
    root = Path(root)
    spec, classifiers = _load_project(root)
    clauses = parse_specifier(spec)
    findings: list[Finding] = []
    notes: list[str] = []

    ci_versions: dict[str, list[str]] = {}
    seen_ci: list[tuple[str, tuple[int, ...]]] = []
    for path in _workflow_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            notes.append(f"{rel}: cannot read: {exc}")
            continue
        versions = _versions_in_workflow(text, rel, notes)
        if versions:
            ci_versions[rel] = versions
        for text_version in versions:
            parsed = parse_version(text_version)
            assert parsed is not None
            seen_ci.append((rel, parsed))
            if not spec_allows(clauses, parsed):
                findings.append(
                    Finding(
                        rule="ci-outside-requires",
                        file=rel,
                        message=(
                            f"CI tests Python {text_version}, which requires-python "
                            f"\"{spec}\" does not allow"
                        ),
                    )
                )

    python_classifiers: list[str] = []
    for entry in classifiers:
        stripped = entry.strip()
        match = CLASSIFIER_RE.match(stripped)
        if match is None:
            continue
        version = parse_version(match.group(1))
        if version is None:
            continue
        python_classifiers.append(stripped)
        if not spec_allows(clauses, version):
            findings.append(
                Finding(
                    rule="classifier-outside-requires",
                    file="pyproject.toml",
                    message=(
                        f"classifier \"{stripped}\" is outside requires-python \"{spec}\""
                    ),
                )
            )

    minimum = _minimum(clauses)
    if minimum is not None and seen_ci:
        if not any(version[: len(minimum)] == minimum for _, version in seen_ci):
            findings.append(
                Finding(
                    rule="ci-missing-minimum",
                    file="pyproject.toml",
                    message=(
                        f"CI never tests the minimum supported Python "
                        f"{format_version(minimum)} (requires-python \"{spec}\")"
                    ),
                )
            )

    order = {
        "ci-outside-requires": 0,
        "ci-missing-minimum": 1,
        "classifier-outside-requires": 2,
    }
    findings.sort(key=lambda f: (f.file, order.get(f.rule, 9), f.message))
    return Result(
        root=root.as_posix(),
        requires_python=spec,
        ci_versions=ci_versions,
        python_classifiers=python_classifiers,
        findings=findings,
        notes=notes,
    )
