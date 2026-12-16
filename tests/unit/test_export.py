"""Tests for exporting assessment runs."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.analyzers.base import AnalyzerError, AnalyzerResult
from app.contracts.dataset import load_dataset
from app.contracts.portfolio import APPLICATIONS_BY_ID
from app.models.contract import (
    Assessment,
    AssessmentStatus,
    Confidence,
    Finding,
    FindingCategory,
    Severity,
)
from app.services.assessment import AssessmentRun
from app.services.export import ExportConflictError, export_assessment

STARTED = datetime(2026, 12, 16, 14, 30, tzinfo=UTC)
ASSESSMENT_ID = "ASM-20261216T143000Z-ABCD1234"


def _run(
    status: AssessmentStatus = AssessmentStatus.COMPLETED, description: str = "Long."
) -> AssessmentRun:
    assessment = Assessment(
        assessment_id=ASSESSMENT_ID,
        application_id="APP-001",
        assessment_timestamp=STARTED,
        analyzer_version="modernize-ai-0.1.0;fake-1.0",
        assessment_status=status,
    )
    findings = ()
    errors: tuple[AnalyzerError, ...] = ()
    if status is AssessmentStatus.COMPLETED:
        findings = (
            Finding(
                finding_id="FND-0123456789ABCDEF",
                assessment_id=ASSESSMENT_ID,
                application_id="APP-001",
                category=FindingCategory.MAINTAINABILITY,
                finding_type="AST-LONG-FUNCTION",
                severity=Severity.LOW,
                confidence=Confidence.HIGH,
                source_file="inventory.py",
                line_number=122,
                description=description,
                detection_method="AST_RULE",
                detected_at=STARTED,
            ),
        )
    else:
        errors = (AnalyzerError("bandit", "timed out"),)
    return AssessmentRun(
        application=APPLICATIONS_BY_ID["APP-001"],
        assessment=assessment,
        findings=findings,
        analyzer_results=(AnalyzerResult("fake", "fake-1.0", errors=errors),),
        errors=errors,
        inventory=(),
    )


def test_export_writes_contract_and_observations(tmp_path: Path) -> None:
    run = _run()

    result = export_assessment(run, tmp_path)

    assert result.directory == tmp_path / ASSESSMENT_ID
    assert sorted(p.name for p in result.contract_dir.iterdir()) == [
        "applications.json",
        "assessments.json",
        "findings.json",
    ]
    assert load_dataset(result.contract_dir) == run.to_dataset()
    summary = json.loads((result.observations_dir / "run_summary.json").read_text("utf-8"))
    assert summary["assessment_status"] == "COMPLETED"
    assert (result.observations_dir / "inventory.json").is_file()


def test_failed_run_exports_assessment_with_zero_findings(tmp_path: Path) -> None:
    result = export_assessment(_run(AssessmentStatus.FAILED), tmp_path)

    dataset = load_dataset(result.contract_dir)
    assert dataset.assessments[0].assessment_status is AssessmentStatus.FAILED
    assert dataset.findings == []
    summary = json.loads((result.observations_dir / "run_summary.json").read_text("utf-8"))
    assert summary["errors"] == [
        {"analyzer": "bandit", "message": "timed out", "source_file": None}
    ]


def test_re_export_of_same_run_is_identical(tmp_path: Path) -> None:
    first = export_assessment(_run(), tmp_path)
    before = (first.contract_dir / "findings.json").read_bytes()

    export_assessment(_run(), tmp_path)

    assert (first.contract_dir / "findings.json").read_bytes() == before


def test_existing_export_with_different_content_is_not_overwritten(tmp_path: Path) -> None:
    export_assessment(_run(), tmp_path)

    with pytest.raises(ExportConflictError, match="refusing to overwrite"):
        export_assessment(_run(description="Changed."), tmp_path)
