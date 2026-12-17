"""Bandit security analyzer, run as a bounded subprocess.

Bandit parses Python source into an AST and applies security checks. It does not
import or execute the scanned code. ModernizeAI invokes it with:

* an argument list (no shell) using the current interpreter (``python -m bandit``);
* only the vetted file list from source discovery, with relative paths and the
  sample root as working directory;
* ``--exit-zero``, so a non-zero exit status always means an execution failure,
  never "issues found";
* a timeout, and JSON written to a private temporary file.

Bandit's own ``errors`` array (for example files it could not parse) and malformed
or unexpected JSON are analysis failures. They are never treated as zero findings.

Mapping to the contract: ``category = SECURITY``, ``finding_type = BANDIT-<test_id>``,
``detection_method = BANDIT``, and severity/confidence copied from Bandit
(``UNDEFINED`` becomes ``INFO`` for severity and ``LOW`` for confidence). Issue
text for the hardcoded-password checks (B105-B107) is replaced so that suspected
secret values are never exported.
"""

import json
import subprocess  # required to run Bandit; always invoked without a shell
import sys
import tempfile
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from pathlib import Path, PurePosixPath, PureWindowsPath

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.analyzers.base import (
    AnalysisTarget,
    AnalyzerError,
    AnalyzerFinding,
    AnalyzerResult,
    sorted_findings,
)
from app.models.contract import Confidence, FindingCategory, Severity

ANALYZER_NAME = "bandit"
DETECTION_METHOD = "BANDIT"
DEFAULT_TIMEOUT_SECONDS = 60
_MAX_STDERR_CHARS = 500

_SEVERITY = {
    "HIGH": Severity.HIGH,
    "MEDIUM": Severity.MEDIUM,
    "LOW": Severity.LOW,
    "UNDEFINED": Severity.INFO,
}
_CONFIDENCE = {
    "HIGH": Confidence.HIGH,
    "MEDIUM": Confidence.MEDIUM,
    "LOW": Confidence.LOW,
    "UNDEFINED": Confidence.LOW,
}

# Bandit's hardcoded-password checks quote the suspected secret in issue_text.
# Replace that text so credentials never reach exports, logs or Databricks.
_REDACTED_ISSUE_TEXT = {
    "B105": "Possible hardcoded password string (value redacted).",
    "B106": "Possible hardcoded password passed as a function argument (value redacted).",
    "B107": "Possible hardcoded password used as a default argument (value redacted).",
}


# --------------------------------------------------------------------------- report schema
class _BanditCwe(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int | None = None


class BanditIssue(BaseModel):
    """The subset of a Bandit JSON result that ModernizeAI relies on."""

    model_config = ConfigDict(extra="ignore")

    filename: str = Field(min_length=1)
    line_number: int = Field(ge=1)
    test_id: str = Field(pattern=r"^B[0-9]{3}$")
    test_name: str
    issue_text: str = Field(min_length=1)
    issue_severity: str
    issue_confidence: str
    issue_cwe: _BanditCwe | None = None


class BanditFileError(BaseModel):
    model_config = ConfigDict(extra="ignore")
    filename: str
    reason: str


class BanditReport(BaseModel):
    model_config = ConfigDict(extra="ignore")
    errors: list[BanditFileError]
    results: list[BanditIssue]


# --------------------------------------------------------------------------- analyzer
def _bandit_version() -> str:
    try:
        return package_version("bandit")
    except PackageNotFoundError:
        return "unavailable"


def _relative_report_path(filename: str, root: Path) -> str:
    """Normalize Bandit's filename (e.g. ``.\\inventory.py``) to a root-relative POSIX path."""
    path = PureWindowsPath(filename) if "\\" in filename else PurePosixPath(filename)
    candidate = Path(*path.parts)
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve().relative_to(root.resolve()).as_posix()


class BanditAnalyzer:
    """Runs Bandit on vetted files and normalizes its JSON report."""

    name = ANALYZER_NAME

    def __init__(self, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS) -> None:
        self._timeout_seconds = timeout_seconds

    def version(self) -> str:
        return f"bandit-{_bandit_version()}"

    def _command(self, report_path: Path, target: AnalysisTarget) -> list[str]:
        return [
            sys.executable,
            "-m",
            "bandit",
            "--format",
            "json",
            "--output",
            str(report_path),
            "--quiet",
            "--exit-zero",
            *(source.relative_path for source in target.files),
        ]

    def _failure(self, message: str) -> AnalyzerResult:
        return AnalyzerResult(
            analyzer=self.name,
            version=self.version(),
            errors=(AnalyzerError(self.name, message),),
        )

    def analyze(self, target: AnalysisTarget) -> AnalyzerResult:
        if not target.files:
            return AnalyzerResult(analyzer=self.name, version=self.version())

        with tempfile.TemporaryDirectory(prefix="modernize-bandit-") as temp_dir:
            report_path = Path(temp_dir) / "bandit.json"
            try:
                completed = subprocess.run(  # noqa: S603 - fixed argv, no shell, vetted paths
                    self._command(report_path, target),
                    cwd=target.root,
                    capture_output=True,
                    text=True,
                    timeout=self._timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return self._failure(f"bandit timed out after {self._timeout_seconds} seconds")
            except OSError as exc:
                return self._failure(f"bandit could not be started ({exc.strerror})")

            if completed.returncode != 0:
                stderr = (completed.stderr or "").strip()[-_MAX_STDERR_CHARS:]
                return self._failure(
                    f"bandit exited with status {completed.returncode}: {stderr or 'no output'}"
                )
            try:
                raw = report_path.read_text(encoding="utf-8")
            except OSError:
                return self._failure("bandit did not produce a JSON report")

        return self.parse_report(raw, target.root)

    def parse_report(self, raw: str, root: Path) -> AnalyzerResult:
        """Validate a Bandit JSON report and map it to analyzer findings."""
        try:
            report = BanditReport.model_validate(json.loads(raw))
        except json.JSONDecodeError:
            return self._failure("bandit produced malformed JSON")
        except ValidationError as exc:
            return self._failure(f"bandit JSON report has an unexpected structure: {exc}")

        errors = tuple(
            AnalyzerError(self.name, error.reason, self._safe_relative(error.filename, root))
            for error in report.errors
        )
        findings: list[AnalyzerFinding] = []
        for issue in report.results:
            try:
                source_file = _relative_report_path(issue.filename, root)
            except ValueError:
                errors += (AnalyzerError(self.name, "result refers to a file outside the root"),)
                continue
            cwe = f", CWE-{issue.issue_cwe.id}" if issue.issue_cwe and issue.issue_cwe.id else ""
            issue_text = _REDACTED_ISSUE_TEXT.get(issue.test_id, issue.issue_text)
            findings.append(
                AnalyzerFinding(
                    category=FindingCategory.SECURITY,
                    finding_type=f"BANDIT-{issue.test_id}",
                    severity=_SEVERITY.get(issue.issue_severity.upper(), Severity.INFO),
                    confidence=_CONFIDENCE.get(issue.issue_confidence.upper(), Confidence.LOW),
                    source_file=source_file,
                    line_number=issue.line_number,
                    description=f"{issue_text} (Bandit {issue.test_id} {issue.test_name}{cwe})",
                    detection_method=DETECTION_METHOD,
                    fingerprint=issue.test_id,
                )
            )
        return AnalyzerResult(
            analyzer=self.name,
            version=self.version(),
            findings=sorted_findings(findings),
            errors=errors,
        )

    @staticmethod
    def _safe_relative(filename: str, root: Path) -> str | None:
        try:
            return _relative_report_path(filename, root)
        except ValueError:
            return None
