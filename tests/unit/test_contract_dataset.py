"""Cross-record integrity and dataset serialization tests."""

import re
from pathlib import Path

import pytest

from app.contracts.dataset import (
    DATASET_FILES,
    ContractDataset,
    DatasetError,
    IntegrityError,
    find_integrity_violations,
    load_dataset,
    write_dataset,
)
from app.contracts.fixtures import build_fixture_dataset
from app.models.contract import Application, Assessment, AssessmentStatus, Finding


@pytest.fixture
def dataset() -> ContractDataset:
    return build_fixture_dataset()


def _replace_first(records: list, **changes: object) -> list:
    return [records[0].model_copy(update=changes), *records[1:]]


def test_fixture_dataset_has_no_violations(dataset: ContractDataset) -> None:
    assert find_integrity_violations(dataset) == []


def test_duplicate_identifiers_are_reported(dataset: ContractDataset) -> None:
    broken = ContractDataset(
        applications=[*dataset.applications, dataset.applications[0]],
        assessments=[*dataset.assessments, dataset.assessments[0]],
        findings=[*dataset.findings, dataset.findings[0]],
    )

    violations = find_integrity_violations(broken)

    assert "duplicate application_id APP-001" in violations
    assert "duplicate assessment_id ASM-SYN-0001" in violations
    assert "duplicate finding_id FND-SYN-0001" in violations


def test_orphan_assessment_is_reported(dataset: ContractDataset) -> None:
    broken = ContractDataset(
        applications=dataset.applications[1:],  # drop APP-001
        assessments=dataset.assessments,
        findings=[],
    )

    assert any("unknown application APP-001" in v for v in find_integrity_violations(broken))


def test_orphan_finding_is_reported(dataset: ContractDataset) -> None:
    broken = ContractDataset(
        applications=dataset.applications,
        assessments=dataset.assessments,
        findings=_replace_first(dataset.findings, assessment_id="ASM-SYN-9999"),
    )

    assert any("unknown assessment ASM-SYN-9999" in v for v in find_integrity_violations(broken))


def test_finding_application_mismatch_is_reported(dataset: ContractDataset) -> None:
    broken = ContractDataset(
        applications=dataset.applications,
        assessments=dataset.assessments,
        findings=_replace_first(dataset.findings, application_id="APP-002"),
    )

    assert any("does not match assessment" in v for v in find_integrity_violations(broken))


@pytest.mark.parametrize(
    "status", [AssessmentStatus.FAILED, AssessmentStatus.PENDING, AssessmentStatus.RUNNING]
)
def test_findings_on_non_completed_assessment_are_reported(
    dataset: ContractDataset, status: AssessmentStatus
) -> None:
    broken = ContractDataset(
        applications=dataset.applications,
        assessments=_replace_first(dataset.assessments, assessment_status=status),
        findings=dataset.findings,
    )

    assert any(f"belongs to {status.value}" in v for v in find_integrity_violations(broken))


def test_finding_detected_before_assessment_is_reported(dataset: ContractDataset) -> None:
    first = dataset.findings[0]
    broken = ContractDataset(
        applications=dataset.applications,
        assessments=dataset.assessments,
        findings=_replace_first(dataset.findings, detected_at=first.detected_at.replace(year=2025)),
    )

    assert any("detected before assessment" in v for v in find_integrity_violations(broken))


def test_write_and_load_round_trip(dataset: ContractDataset, tmp_path: Path) -> None:
    written = write_dataset(dataset, tmp_path)

    assert set(written) == {"applications", "assessments", "findings"}
    assert load_dataset(tmp_path) == dataset
    # LF line endings regardless of platform.
    assert b"\r\n" not in written["findings"].read_bytes()


def test_write_refuses_inconsistent_dataset(dataset: ContractDataset, tmp_path: Path) -> None:
    broken = ContractDataset(
        applications=[], assessments=dataset.assessments, findings=dataset.findings
    )

    with pytest.raises(IntegrityError):
        write_dataset(broken, tmp_path)
    assert not any(tmp_path.iterdir())


def test_empty_dataset_is_valid(tmp_path: Path) -> None:
    write_dataset(ContractDataset(), tmp_path)

    assert load_dataset(tmp_path) == ContractDataset()


def test_load_reports_missing_file(dataset: ContractDataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    (tmp_path / DATASET_FILES["findings"]).unlink()

    with pytest.raises(DatasetError, match=r"findings\.json is missing"):
        load_dataset(tmp_path)


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("applications.json", "{not json"),
        ("applications.json", '{"application_id": "APP-001"}'),  # object, not array
        ("findings.json", '[{"finding_id": "FND-1"}]'),
    ],
)
def test_load_reports_invalid_records(
    dataset: ContractDataset, tmp_path: Path, filename: str, content: str
) -> None:
    write_dataset(dataset, tmp_path)
    (tmp_path / filename).write_text(content, encoding="utf-8")

    with pytest.raises(DatasetError, match=re.escape(filename)):
        load_dataset(tmp_path)


def test_load_reports_integrity_violations(dataset: ContractDataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    (tmp_path / DATASET_FILES["applications"]).write_text("[]\n", encoding="utf-8")

    with pytest.raises(IntegrityError, match="unknown application"):
        load_dataset(tmp_path)


def test_dataset_types_are_contract_models(dataset: ContractDataset) -> None:
    assert all(isinstance(a, Application) for a in dataset.applications)
    assert all(isinstance(a, Assessment) for a in dataset.assessments)
    assert all(isinstance(f, Finding) for f in dataset.findings)
