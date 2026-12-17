"""Committed contract artifacts: schemas and synthetic fixtures.

These tests guarantee that the files the Databricks pipeline consumes are current,
valid against both the Pydantic models and the generated JSON Schemas, and
consistent with the Day 1 Bronze seed records.
"""

import json
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.contracts.__main__ import main as contracts_cli
from app.contracts.dataset import load_dataset
from app.contracts.fixtures import (
    SYNTHETIC_ANALYZER_VERSION,
    SYNTHETIC_DETECTION_METHOD,
    render_fixtures,
)
from app.contracts.schemas import render_all_schemas
from app.models.contract import (
    AssessmentStatus,
    Confidence,
    FindingCategory,
    Severity,
)

CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"
SCHEMAS_DIR = CONTRACTS_DIR / "schemas"
FIXTURES_DIR = CONTRACTS_DIR / "fixtures"

FIXTURE_SCHEMA = {
    "applications.json": "application.schema.json",
    "assessments.json": "assessment.schema.json",
    "findings.json": "finding.schema.json",
}

# Day 1 seed rows from databricks/notebooks/02_create_bronze_tables.py.
DAY1_SEED_APPLICATIONS = [
    ("APP-001", "Inventory Management System", "Operations",
     ["Python", "Tkinter", "SQLite"], "HIGH", "ACTIVE"),
    ("APP-002", "Permit Management System", "Planning",
     ["ASP.NET", "SQL Server"], "CRITICAL", "MAINTENANCE"),
    ("APP-003", "Transportation Reporting System", "Transportation",
     ["SQL Server", "SSRS"], "HIGH", "ACTIVE"),
    ("APP-004", "Employee Directory", "Human Resources",
     ["PHP", "MySQL"], "MEDIUM", "DEPRECATED"),
    ("APP-005", "Project Tracking System", "Administration",
     ["Microsoft Access", "VBA"], "HIGH", "DEPRECATED"),
]  # fmt: skip


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


# ----------------------------------------------------------------- regeneration
def test_committed_schemas_match_models() -> None:
    for name, expected in render_all_schemas().items():
        assert _read(SCHEMAS_DIR / name) == expected, f"{name} is stale"


def test_committed_fixtures_match_generator() -> None:
    for name, expected in render_fixtures().items():
        assert _read(FIXTURES_DIR / name) == expected, f"{name} is stale"


def test_fixture_generation_is_deterministic() -> None:
    assert render_fixtures() == render_fixtures()


def test_check_command_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert contracts_cli(["check"]) == 0
    assert "up to date" in capsys.readouterr().out


def test_check_command_detects_drift(tmp_path: Path) -> None:
    contracts_cli(["--contracts-dir", str(tmp_path), "generate"])
    (tmp_path / "schemas" / "finding.schema.json").write_text("{}\n", encoding="utf-8")

    assert contracts_cli(["--contracts-dir", str(tmp_path), "check"]) == 1


def test_validate_command_rejects_invalid_dataset(tmp_path: Path) -> None:
    contracts_cli(["--contracts-dir", str(tmp_path), "generate"])
    (tmp_path / "fixtures" / "applications.json").write_text("[]\n", encoding="utf-8")

    assert contracts_cli(["validate", str(tmp_path / "fixtures")]) == 1


# ----------------------------------------------------------------- JSON Schema validity
def test_schemas_are_valid_draft_2020_12() -> None:
    for name in FIXTURE_SCHEMA.values():
        schema = _load_json(SCHEMAS_DIR / name)
        Draft202012Validator.check_schema(schema)
        assert schema["$id"] == f"urn:modernize-ai:contract:1.0.0:{name.split('.')[0]}"


def test_fixtures_validate_against_json_schemas() -> None:
    for fixture, schema_name in FIXTURE_SCHEMA.items():
        validator = Draft202012Validator(_load_json(SCHEMAS_DIR / schema_name))
        for record in _load_json(FIXTURES_DIR / fixture):
            errors = list(validator.iter_errors(record))
            assert errors == [], f"{fixture}: {errors[0].message if errors else ''}"


@pytest.mark.parametrize(
    "record_change",
    [
        {"severity": "SEVERE"},
        {"line_number": 0},
        {"detected_at": "2026-12-02T10:00:00+01:00"},
        {"extra_field": 1},
        {"source_file": None},  # line_number is set on the first fixture finding
    ],
)
def test_json_schema_rejects_invalid_findings(record_change: dict[str, object]) -> None:
    validator = Draft202012Validator(_load_json(SCHEMAS_DIR / "finding.schema.json"))
    record = _load_json(FIXTURES_DIR / "findings.json")[0] | record_change

    assert not validator.is_valid(record)


# ----------------------------------------------------------------- fixture content
def test_fixture_counts() -> None:
    dataset = load_dataset(FIXTURES_DIR)

    assert len(dataset.applications) == 5
    assert len(dataset.assessments) == 10
    assert len(dataset.findings) == 50


def test_fixture_applications_match_day1_seed_records() -> None:
    records = _load_json(FIXTURES_DIR / "applications.json")

    assert [tuple(r.values()) for r in records] == [
        (app_id, name, dept, stack, crit, status)
        for app_id, name, dept, stack, crit, status in DAY1_SEED_APPLICATIONS
    ]


def test_fixtures_are_marked_synthetic() -> None:
    dataset = load_dataset(FIXTURES_DIR)

    assert all(a.assessment_id.startswith("ASM-SYN-") for a in dataset.assessments)
    assert all(a.analyzer_version == SYNTHETIC_ANALYZER_VERSION for a in dataset.assessments)
    assert all(f.finding_id.startswith("FND-SYN-") for f in dataset.findings)
    assert all(f.detection_method == SYNTHETIC_DETECTION_METHOD for f in dataset.findings)


def test_fixtures_cover_every_controlled_value() -> None:
    dataset = load_dataset(FIXTURES_DIR)

    assert {f.category for f in dataset.findings} == set(FindingCategory)
    assert {f.severity for f in dataset.findings} == set(Severity)
    assert {f.confidence for f in dataset.findings} == set(Confidence)


def test_fixtures_include_zero_finding_and_failed_assessments() -> None:
    dataset = load_dataset(FIXTURES_DIR)
    counts = Counter(f.assessment_id for f in dataset.findings)
    statuses = Counter(a.assessment_status for a in dataset.assessments)

    assert statuses == {AssessmentStatus.COMPLETED: 9, AssessmentStatus.FAILED: 1}
    completed_without_findings = [
        a.assessment_id
        for a in dataset.assessments
        if a.assessment_status is AssessmentStatus.COMPLETED and counts[a.assessment_id] == 0
    ]
    assert completed_without_findings == ["ASM-SYN-0008"]
    assert all(a.application_id for a in dataset.assessments)
    assert {a.application_id for a in dataset.assessments} == {
        "APP-001",
        "APP-002",
        "APP-003",
        "APP-004",
        "APP-005",
    }


def test_fixtures_include_null_source_locations() -> None:
    dataset = load_dataset(FIXTURES_DIR)

    assert any(f.source_file is None for f in dataset.findings)
    assert any(f.source_file is not None and f.line_number is None for f in dataset.findings)


def test_fixture_timestamps_use_utc_z_format() -> None:
    for fixture, field in (
        ("assessments.json", "assessment_timestamp"),
        ("findings.json", "detected_at"),
    ):
        for record in _load_json(FIXTURES_DIR / fixture):
            assert record[field].endswith(".000Z")
