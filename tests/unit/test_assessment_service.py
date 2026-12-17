"""Tests for assessment orchestration with fake analyzers."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.analyzers.base import AnalysisTarget, AnalyzerError, AnalyzerFinding, AnalyzerResult
from app.contracts.dataset import find_integrity_violations
from app.models.contract import AssessmentStatus, Confidence, FindingCategory, Severity
from app.services.assessment import AssessmentService, finding_id_for
from app.services.registry import TargetRegistry

START = datetime(2026, 12, 16, 14, 30, tzinfo=UTC)


def _finding(line: int = 3, fingerprint: str = "f") -> AnalyzerFinding:
    return AnalyzerFinding(
        category=FindingCategory.MAINTAINABILITY,
        finding_type="AST-LONG-FUNCTION",
        severity=Severity.LOW,
        confidence=Confidence.HIGH,
        source_file="main.py",
        line_number=line,
        description="Function is long.",
        detection_method="AST_RULE",
        fingerprint=fingerprint,
    )


@dataclass
class FakeAnalyzer:
    name: str = "fake"
    findings: tuple[AnalyzerFinding, ...] = ()
    errors: tuple[AnalyzerError, ...] = ()
    raises: bool = False
    seen: list[AnalysisTarget] = field(default_factory=list)

    def version(self) -> str:
        return f"{self.name}-1.0"

    def analyze(self, target: AnalysisTarget) -> AnalyzerResult:
        self.seen.append(target)
        if self.raises:
            raise RuntimeError("bug")
        return AnalyzerResult(self.name, self.version(), self.findings, self.errors)


def _clock() -> Iterator[datetime]:
    current = START
    while True:
        yield current
        current += timedelta(seconds=1)


@pytest.fixture
def samples_root(tmp_path: Path) -> Path:
    sample = tmp_path / "legacy_inventory"
    sample.mkdir()
    (sample / "main.py").write_text("x = 1\n", encoding="utf-8")
    return tmp_path


def _service(samples_root: Path, *analyzers: FakeAnalyzer, id_suffix: str = "ABCD1234"):
    ticks = _clock()
    return AssessmentService(
        registry=TargetRegistry(samples_root),
        analyzers=analyzers,
        clock=lambda: next(ticks),
        token_factory=lambda: id_suffix,
    )


def test_successful_run_is_completed_with_contract_findings(samples_root: Path) -> None:
    analyzer = FakeAnalyzer(findings=(_finding(3), _finding(9, "g")))

    run = _service(samples_root, analyzer).assess("APP-001")

    assert run.assessment.assessment_id == "ASM-20261216T143000Z-ABCD1234"
    assert run.assessment.assessment_status is AssessmentStatus.COMPLETED
    assert run.assessment.assessment_timestamp == START
    assert run.assessment.analyzer_version == "modernize-ai-0.1.0;fake-1.0"
    assert [f.line_number for f in run.findings] == [3, 9]
    assert all(f.application_id == "APP-001" for f in run.findings)
    assert all(f.detected_at > START for f in run.findings)
    assert find_integrity_violations(run.to_dataset()) == []
    assert [f.relative_path for f in analyzer.seen[0].files] == ["main.py"]


def test_successful_run_with_zero_findings_is_completed(samples_root: Path) -> None:
    run = _service(samples_root, FakeAnalyzer()).assess("APP-001")

    assert run.assessment.assessment_status is AssessmentStatus.COMPLETED
    assert run.findings == ()


def test_analyzer_error_fails_assessment_and_drops_findings(samples_root: Path) -> None:
    good = FakeAnalyzer("good", findings=(_finding(),))
    bad = FakeAnalyzer("bad", errors=(AnalyzerError("bad", "syntax error", "main.py"),))

    run = _service(samples_root, good, bad).assess("APP-001")

    assert run.assessment.assessment_status is AssessmentStatus.FAILED
    assert run.findings == ()
    assert [e.message for e in run.errors] == ["syntax error"]
    assert find_integrity_violations(run.to_dataset()) == []


def test_analyzer_exception_fails_assessment(samples_root: Path) -> None:
    run = _service(samples_root, FakeAnalyzer(raises=True)).assess("APP-001")

    assert run.assessment.assessment_status is AssessmentStatus.FAILED
    assert run.errors[0].message == "analyzer raised an unexpected error"


def test_discovery_error_fails_assessment_without_running_analyzers(
    samples_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.analyzers import sources

    monkeypatch.setattr(sources, "MAX_FILE_BYTES", 1)
    analyzer = FakeAnalyzer(findings=(_finding(),))

    run = _service(samples_root, analyzer).assess("APP-001")

    assert run.assessment.assessment_status is AssessmentStatus.FAILED
    assert analyzer.seen == []
    assert run.errors[0].analyzer == "discovery"


def test_finding_ids_are_stable_for_the_same_assessment(samples_root: Path) -> None:
    findings = (_finding(3), _finding(9, "g"))

    first = _service(samples_root, FakeAnalyzer(findings=findings)).assess("APP-001")
    again = _service(samples_root, FakeAnalyzer(findings=findings)).assess("APP-001")

    assert first.assessment.assessment_id == again.assessment.assessment_id
    assert [f.finding_id for f in first.findings] == [f.finding_id for f in again.findings]


def test_new_assessment_gets_new_ids(samples_root: Path) -> None:
    findings = (_finding(),)

    first = _service(samples_root, FakeAnalyzer(findings=findings), id_suffix="AAAA0000").assess(
        "APP-001"
    )
    second = _service(samples_root, FakeAnalyzer(findings=findings), id_suffix="BBBB1111").assess(
        "APP-001"
    )

    assert first.assessment.assessment_id != second.assessment.assessment_id
    assert first.findings[0].finding_id != second.findings[0].finding_id


def test_identical_analyzer_findings_get_distinct_ids(samples_root: Path) -> None:
    run = _service(samples_root, FakeAnalyzer(findings=(_finding(), _finding()))).assess("APP-001")

    assert len({f.finding_id for f in run.findings}) == 2


def test_finding_id_format() -> None:
    finding_id = finding_id_for("ASM-20261216T143000Z-ABCD1234", _finding())

    assert finding_id.startswith("FND-")
    assert len(finding_id) == 20
    assert finding_id == finding_id.upper()
