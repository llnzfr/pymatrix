"""pymatrix: check that requires-python, the CI matrix and classifiers agree."""

from .scanner import Finding, Result, ScanError, analyse, parse_specifier, parse_version, spec_allows

__version__ = "0.1.0"

__all__ = [
    "Finding",
    "Result",
    "ScanError",
    "__version__",
    "analyse",
    "parse_specifier",
    "parse_version",
    "spec_allows",
]
