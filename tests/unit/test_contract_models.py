"""Record-level validation tests for the data contract models."""

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from pydantic import ValidationError

from app.models.contract import (
    CONTRACT_VERSION,
    Application,
    Assessment,
    AssessmentStatus,
    BusinessCriticality,
    Confidence,
    Finding,
    FindingCategory,
    LifecycleStatus,
    Severity,
    format_utc_timestamp,
)


def application(**overrides: Any) -> dict[str, Any]:
    record = {
        "application_id": "APP-001",
        "application_name": "Inventory Management System",
        "department": "Operations",
        "technology_stack": ["Python", "Tkinter", "SQLite"],
        "business_criticality": "HIGH",
        "lifecycle_status": "ACTIVE",
    }
    return record | overrides


def assessment(**overrides: Any) -> dict[str, Any]:
    record = {
        "assessment_id": "ASM-SYN-0001",
        "application_id": "APP-001",
        "assessment_timestamp": "2026-12-02T09:00:00.000Z",
        "analyzer_version": "synthetic-fixture-1.0.0",
        "assessment_status": "COMPLETED",
    }
    return record | overrides


def finding(**overrides: Any) -> dict[str, Any]:
    record = {
        "finding_id": "FND-SYN-0001",
        "assessment_id": "ASM-SYN-0001",
        "application_id": "APP-001",
        "category": "SECURITY",
        "finding_type": "SQL_INJECTION_RISK",
        "severity": "HIGH",
        "confidence": "MEDIUM",
        "source_file": "inventory/app.py",
        "line_number": 12,
        "description": "Query text is assembled by string concatenation.",
        "detection_method": "SYNTHETIC",
        "detected_at": "2026-12-02T09:00:15.000Z",
    }
    return record | overrides


def test_contract_version_is_1_0_0() -> None:
    assert CONTRACT_VERSION == "1.0.0"


def test_controlled_vocabularies_match_contract() -> None:
    assert [s.value for s in Severity] == ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
    assert [c.value for c in Confidence] == ["HIGH", "MEDIUM", "LOW"]
    assert [c.value for c in FindingCategory] == [
        "SECURITY",
        "ARCHITECTURE",
        "DEPENDENCY",
        "DATABASE",
        "MAINTAINABILITY",
    ]
    assert [b.value for b in BusinessCriticality] == ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    assert [s.value for s in LifecycleStatus] == ["ACTIVE", "MAINTENANCE", "DEPRECATED", "RETIRED"]
    assert [s.value for s in AssessmentStatus] == ["PENDING", "RUNNING", "COMPLETED", "FAILED"]


def test_contract_field_names_match_contract() -> None:
    assert list(Application.model_fields) == [
        "application_id",
        "application_name",
        "department",
        "technology_stack",
        "business_criticality",
        "lifecycle_status",
    ]
    assert list(Assessment.model_fields) == [
        "assessment_id",
        "application_id",
        "assessment_timestamp",
        "analyzer_version",
        "assessment_status",
    ]
    assert list(Finding.model_fields) == [
        "finding_id",
        "assessment_id",
        "application_id",
        "category",
        "finding_type",
        "severity",
        "confidence",
        "source_file",
        "line_number",
        "description",
        "detection_method",
        "detected_at",
    ]


def test_valid_records_round_trip_through_json() -> None:
    for model, record in (
        (Application, application()),
        (Assessment, assessment()),
        (Finding, finding()),
    ):
        parsed = model.model_validate(record)
        assert parsed.model_dump(mode="json") == record


# ----------------------------------------------------------------- required / extra fields
@pytest.mark.parametrize(
    ("model", "record", "field"),
    [
        (Application, application(), "department"),
        (Assessment, assessment(), "analyzer_version"),
        (Finding, finding(), "detected_at"),
        (Finding, finding(), "source_file"),  # nullable, but the key is required
    ],
)
def test_missing_field_is_rejected(model: type, record: dict[str, Any], field: str) -> None:
    del record[field]

    with pytest.raises(ValidationError, match=field):
        model.model_validate(record)


@pytest.mark.parametrize(
    ("model", "record"),
    [(Application, application()), (Assessment, assessment()), (Finding, finding())],
)
def test_unexpected_field_is_rejected(model: type, record: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        model.model_validate(record | {"risk_score": 9})


@pytest.mark.parametrize("value", ["", "   ", "\t"])
def test_blank_required_strings_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        Application.model_validate(application(application_name=value))
    with pytest.raises(ValidationError):
        Finding.model_validate(finding(description=value))


# ----------------------------------------------------------------- vocabularies
@pytest.mark.parametrize(
    ("model", "record", "field", "value"),
    [
        (Finding, finding(), "severity", "SEVERE"),
        (Finding, finding(), "severity", "high"),  # case-sensitive
        (Finding, finding(), "confidence", "CERTAIN"),
        (Finding, finding(), "category", "PERFORMANCE"),
        (Application, application(), "business_criticality", "URGENT"),
        (Application, application(), "lifecycle_status", "SUNSET"),
        (Assessment, assessment(), "assessment_status", "PARTIAL"),
    ],
)
def test_invalid_vocabulary_values_are_rejected(
    model: type, record: dict[str, Any], field: str, value: str
) -> None:
    with pytest.raises(ValidationError, match=field):
        model.model_validate(record | {field: value})


# ----------------------------------------------------------------- identifiers
@pytest.mark.parametrize("value", ["APP-1", "APP-0001", "app-001", "APP001", " APP-001"])
def test_invalid_application_ids_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError, match="application_id"):
        Application.model_validate(application(application_id=value))


@pytest.mark.parametrize("value", ["ASM-SYN-0001", "ASM-20261216T143000Z-1A2B3C4D", "ASM-7"])
def test_valid_assessment_ids(value: str) -> None:
    assert Assessment.model_validate(assessment(assessment_id=value)).assessment_id == value


@pytest.mark.parametrize(
    "value", ["ASM-", "ASM-syn-0001", "ASM--1", "FND-SYN-0001", "ASM-" + "A" * 61]
)
def test_invalid_assessment_ids_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError, match="assessment_id"):
        Assessment.model_validate(assessment(assessment_id=value))


@pytest.mark.parametrize("value", ["FND-", "FND-a1", "ASM-SYN-0001", "FND-SYN 1"])
def test_invalid_finding_ids_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError, match="finding_id"):
        Finding.model_validate(finding(finding_id=value))


# ----------------------------------------------------------------- technology_stack
@pytest.mark.parametrize("value", [[], [""], ["Python", None], ["Python", "  "]])
def test_invalid_technology_stack_is_rejected(value: list[Any]) -> None:
    with pytest.raises(ValidationError, match="technology_stack"):
        Application.model_validate(application(technology_stack=value))


# ----------------------------------------------------------------- source location
def test_null_source_location_is_allowed() -> None:
    parsed = Finding.model_validate(finding(source_file=None, line_number=None))

    assert parsed.source_file is None
    assert parsed.line_number is None


def test_file_without_line_is_allowed() -> None:
    assert Finding.model_validate(finding(line_number=None)).line_number is None


def test_line_without_file_is_rejected() -> None:
    with pytest.raises(ValidationError, match="line_number requires source_file"):
        Finding.model_validate(finding(source_file=None))


@pytest.mark.parametrize("value", [0, -1, 2_147_483_648, "12", 12.0, True])
def test_invalid_line_numbers_are_rejected(value: object) -> None:
    with pytest.raises(ValidationError, match="line_number"):
        Finding.model_validate(finding(line_number=value))


def test_line_number_upper_bound_is_spark_int_max() -> None:
    assert Finding.model_validate(finding(line_number=2_147_483_647)).line_number == 2_147_483_647


# ----------------------------------------------------------------- timestamps
@pytest.mark.parametrize(
    "value",
    [
        "2026-12-02T09:00:00Z",
        "2026-12-02T09:00:00.5Z",
        "2026-12-02T09:00:00.123456Z",
        "2026-12-02T09:00:00+00:00",
        datetime(2026, 12, 2, 9, tzinfo=UTC),
        datetime(2026, 12, 2, 9, tzinfo=timezone(timedelta(0))),
    ],
)
def test_utc_timestamps_are_accepted(value: object) -> None:
    parsed = Assessment.model_validate(assessment(assessment_timestamp=value))

    assert parsed.assessment_timestamp.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-02T09:00:00",  # naive
        "2026-12-02T10:00:00+01:00",  # non-UTC offset
        "2026-12-02T09:00:00-00:30",
        "2026-12-02",  # date only
        "2026-12-02 09:00:00Z",  # space separator
        "02/12/2026 09:00",
        1_796_000_000,  # epoch number
        datetime(2026, 12, 2, 9),  # naive datetime
        datetime(2026, 12, 2, 10, tzinfo=timezone(timedelta(hours=1))),
    ],
)
def test_non_utc_or_malformed_timestamps_are_rejected(value: object) -> None:
    with pytest.raises(ValidationError, match="assessment_timestamp"):
        Assessment.model_validate(assessment(assessment_timestamp=value))


def test_timestamps_serialize_as_utc_milliseconds_with_z() -> None:
    parsed = Finding.model_validate(finding(detected_at="2026-12-02T09:00:15.123456+00:00"))

    assert parsed.model_dump(mode="json")["detected_at"] == "2026-12-02T09:00:15.123Z"
    assert format_utc_timestamp(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)) == (
        "2026-01-02T03:04:05.000Z"
    )


def test_records_are_immutable() -> None:
    parsed = Application.model_validate(application())

    with pytest.raises(ValidationError):
        parsed.department = "Finance"  # type: ignore[misc]
