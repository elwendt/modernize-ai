"""Shared analyzer types.

Analyzers emit :class:`AnalyzerFinding` objects: contract-ready facts without
identifiers or timestamps. The assessment service assigns finding IDs,
assessment IDs and ``detected_at`` when it turns them into contract records.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from app.models.contract import Confidence, FindingCategory, Severity


@dataclass(frozen=True)
class SourceFile:
    """A vetted source file inside an approved sample root."""

    path: Path  # absolute, resolved path inside the sample root
    relative_path: str  # POSIX path relative to the sample root (exported as source_file)


@dataclass(frozen=True)
class AnalyzerFinding:
    """A finding established by an analyzer, before contract IDs are assigned."""

    category: FindingCategory
    finding_type: str
    severity: Severity
    confidence: Confidence
    source_file: str | None
    line_number: int | None
    description: str
    detection_method: str
    # Distinguishes findings that share type and location (e.g. two names imported
    # on one line). Feeds the deterministic finding ID; never exported.
    fingerprint: str = ""


@dataclass(frozen=True)
class AnalyzerError:
    """A problem that prevented complete analysis (read, parse or execution error)."""

    analyzer: str
    message: str
    source_file: str | None = None


@dataclass(frozen=True)
class AnalyzerResult:
    """Outcome of one analyzer run."""

    analyzer: str
    version: str
    findings: tuple[AnalyzerFinding, ...] = ()
    errors: tuple[AnalyzerError, ...] = ()

    @property
    def succeeded(self) -> bool:
        return not self.errors


@dataclass(frozen=True)
class AnalysisTarget:
    """What an analyzer is allowed to read: an approved root and its vetted files."""

    root: Path
    files: tuple[SourceFile, ...] = field(default_factory=tuple)


class Analyzer(Protocol):
    """A deterministic analyzer over a vetted set of source files."""

    name: str

    def version(self) -> str:
        """Return the analyzer's version string."""
        ...

    def analyze(self, target: AnalysisTarget) -> AnalyzerResult:
        """Analyze ``target`` without importing or executing it."""
        ...


def sorted_findings(findings: Sequence[AnalyzerFinding]) -> tuple[AnalyzerFinding, ...]:
    """Return findings in a stable order (file, line, type, fingerprint)."""
    return tuple(
        sorted(
            findings,
            key=lambda f: (f.source_file or "", f.line_number or 0, f.finding_type, f.fingerprint),
        )
    )
