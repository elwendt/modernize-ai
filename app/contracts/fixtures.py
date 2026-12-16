"""Deterministic synthetic fixtures for the shared data contract.

The fixture set is fictional and generated without randomness, so regeneration is
byte-for-byte reproducible:

- 5 applications: identical to the project owner's Day 1 Bronze seed records
  (``APP-001`` .. ``APP-005``), so the same identifier always means the same entity.
- 10 assessments (``ASM-SYN-0001`` .. ``ASM-SYN-0010``), two per application:
  9 COMPLETED (``ASM-SYN-0008`` deliberately has zero findings) and 1 FAILED.
- 50 findings (``FND-SYN-0001`` .. ``FND-SYN-0050``) on the 8 COMPLETED assessments
  that have findings, covering every category, severity and confidence value.

Every synthetic finding uses ``detection_method = "SYNTHETIC"`` and every synthetic
assessment uses ``analyzer_version = "synthetic-fixture-1.0.0"``; real analyzer
output never uses either value. ``SYN`` in identifiers keeps synthetic IDs from
colliding with real assessment IDs.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.contracts.dataset import DATASET_FILES, ContractDataset, dump_records, validate_integrity
from app.models.contract import (
    Application,
    Assessment,
    AssessmentStatus,
    BusinessCriticality,
    Confidence,
    Finding,
    FindingCategory,
    LifecycleStatus,
    Severity,
)

SYNTHETIC_ANALYZER_VERSION = "synthetic-fixture-1.0.0"
SYNTHETIC_DETECTION_METHOD = "SYNTHETIC"

# Must stay identical to the Day 1 seed rows in
# databricks/notebooks/02_create_bronze_tables.py (modernizeai.bronze.applications).
SEED_APPLICATIONS: tuple[Application, ...] = (
    Application(
        application_id="APP-001",
        application_name="Inventory Management System",
        department="Operations",
        technology_stack=["Python", "Tkinter", "SQLite"],
        business_criticality=BusinessCriticality.HIGH,
        lifecycle_status=LifecycleStatus.ACTIVE,
    ),
    Application(
        application_id="APP-002",
        application_name="Permit Management System",
        department="Planning",
        technology_stack=["ASP.NET", "SQL Server"],
        business_criticality=BusinessCriticality.CRITICAL,
        lifecycle_status=LifecycleStatus.MAINTENANCE,
    ),
    Application(
        application_id="APP-003",
        application_name="Transportation Reporting System",
        department="Transportation",
        technology_stack=["SQL Server", "SSRS"],
        business_criticality=BusinessCriticality.HIGH,
        lifecycle_status=LifecycleStatus.ACTIVE,
    ),
    Application(
        application_id="APP-004",
        application_name="Employee Directory",
        department="Human Resources",
        technology_stack=["PHP", "MySQL"],
        business_criticality=BusinessCriticality.MEDIUM,
        lifecycle_status=LifecycleStatus.DEPRECATED,
    ),
    Application(
        application_id="APP-005",
        application_name="Project Tracking System",
        department="Administration",
        technology_stack=["Microsoft Access", "VBA"],
        business_criticality=BusinessCriticality.HIGH,
        lifecycle_status=LifecycleStatus.DEPRECATED,
    ),
)

# Fictional source paths per application, matching each technology stack.
_SOURCE_FILES: dict[str, tuple[str, str, str]] = {
    "APP-001": ("inventory/app.py", "inventory/database.py", "inventory/ui/main_window.py"),
    "APP-002": (
        "Permits/Controllers/PermitController.cs",
        "Permits/Data/PermitRepository.cs",
        "Permits/Web.config",
    ),
    "APP-003": (
        "Reports/RouteSummary.rdl",
        "Database/StoredProcedures/usp_GetRouteSummary.sql",
        "Database/Views/vw_RouteMetrics.sql",
    ),
    "APP-004": ("directory/search.php", "directory/includes/db.php", "directory/admin/edit.php"),
    "APP-005": (
        "ProjectTracker/Modules/modReporting.bas",
        "ProjectTracker/Forms/frmProjectEntry.cls",
        "ProjectTracker/Queries/qryOpenProjects.sql",
    ),
}


@dataclass(frozen=True)
class _Template:
    category: FindingCategory
    finding_type: str
    severity: Severity
    confidence: Confidence
    description: str
    location: str  # "line": file and line; "file": file only; "none": application-level


_S, _A, _DP, _DB, _M = (
    FindingCategory.SECURITY,
    FindingCategory.ARCHITECTURE,
    FindingCategory.DEPENDENCY,
    FindingCategory.DATABASE,
    FindingCategory.MAINTAINABILITY,
)
_TEMPLATES: tuple[_Template, ...] = (
    _Template(_S, "SQL_INJECTION_RISK", Severity.HIGH, Confidence.MEDIUM,
              "Query text is assembled by string concatenation with user-supplied input.", "line"),
    _Template(_S, "HARDCODED_CREDENTIAL", Severity.CRITICAL, Confidence.HIGH,
              "Configuration contains an embedded credential literal (fictional placeholder).",
              "line"),
    _Template(_S, "WEAK_HASH_ALGORITHM", Severity.MEDIUM, Confidence.HIGH,
              "Passwords are hashed with an obsolete algorithm and no salt.", "line"),
    _Template(_S, "MISSING_INPUT_VALIDATION", Severity.MEDIUM, Confidence.LOW,
              "A request parameter is used without length or format validation.", "line"),
    _Template(_S, "DEBUG_MODE_ENABLED", Severity.LOW, Confidence.HIGH,
              "Debug or verbose error output is enabled in configuration.", "file"),
    _Template(_A, "UI_DATA_ACCESS_COUPLING", Severity.MEDIUM, Confidence.MEDIUM,
              "User-interface code opens database connections and runs queries directly.",
              "line"),
    _Template(_A, "GLOBAL_MUTABLE_STATE", Severity.LOW, Confidence.MEDIUM,
              "Shared mutable state is modified from several modules.", "line"),
    _Template(_A, "MONOLITHIC_MODULE", Severity.MEDIUM, Confidence.LOW,
              "A single module combines presentation, business rules and data access.", "file"),
    _Template(_DP, "UNSUPPORTED_RUNTIME", Severity.HIGH, Confidence.HIGH,
              "The application runs on a platform version that is past end of support.", "none"),
    _Template(_DP, "OUTDATED_LIBRARY", Severity.MEDIUM, Confidence.MEDIUM,
              "A third-party component is several major versions behind its current release.",
              "file"),
    _Template(_DP, "UNPINNED_DEPENDENCY", Severity.INFO, Confidence.HIGH,
              "Dependency versions are not pinned, so builds are not reproducible.", "none"),
    _Template(_DB, "MISSING_FOREIGN_KEY", Severity.MEDIUM, Confidence.MEDIUM,
              "Related tables are joined on columns without a foreign key constraint.", "file"),
    _Template(_DB, "MISSING_INDEX", Severity.LOW, Confidence.LOW,
              "A frequently filtered column has no supporting index.", "line"),
    _Template(_DB, "SELECT_STAR_QUERY", Severity.INFO, Confidence.HIGH,
              "A query selects all columns instead of an explicit column list.", "line"),
    _Template(_M, "LONG_FUNCTION", Severity.LOW, Confidence.HIGH,
              "A routine exceeds 100 lines and mixes several responsibilities.", "line"),
    _Template(_M, "MISSING_ERROR_HANDLING", Severity.MEDIUM, Confidence.MEDIUM,
              "Database errors are neither handled nor reported to the user.", "line"),
    _Template(_M, "DUPLICATED_LOGIC", Severity.LOW, Confidence.MEDIUM,
              "Validation logic is duplicated across several forms.", "file"),
    _Template(_M, "UNUSED_CODE", Severity.INFO, Confidence.LOW,
              "A routine is never referenced and appears to be dead code.", "line"),
)  # fmt: skip

# Findings per assessment, in assessment order. 0 = no findings (ASM-SYN-0008 is a
# completed zero-finding run; ASM-SYN-0010 FAILED and therefore has none).
_FINDING_COUNTS = (8, 6, 7, 6, 6, 5, 6, 0, 6, 0)
_FAILED_ASSESSMENT = 10
_FIRST_RUN = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
_SECOND_RUN = datetime(2026, 12, 9, 9, 0, tzinfo=UTC)


def _assessments() -> list[Assessment]:
    records = []
    for number in range(1, 11):
        app_index = (number - 1) // 2  # 0..4
        base = _FIRST_RUN if number % 2 == 1 else _SECOND_RUN
        records.append(
            Assessment(
                assessment_id=f"ASM-SYN-{number:04d}",
                application_id=SEED_APPLICATIONS[app_index].application_id,
                assessment_timestamp=base + timedelta(minutes=30 * app_index),
                analyzer_version=SYNTHETIC_ANALYZER_VERSION,
                assessment_status=(
                    AssessmentStatus.FAILED
                    if number == _FAILED_ASSESSMENT
                    else AssessmentStatus.COMPLETED
                ),
            )
        )
    return records


def _findings(assessments: list[Assessment]) -> list[Finding]:
    records = []
    index = 0  # global finding index, drives deterministic variation
    for assessment, count in zip(assessments, _FINDING_COUNTS, strict=True):
        files = _SOURCE_FILES[assessment.application_id]
        for position in range(count):
            # Stepping by 5 through 18 templates (coprime) visits every template.
            template = _TEMPLATES[(index * 5) % len(_TEMPLATES)]
            source_file = None if template.location == "none" else files[index % len(files)]
            line_number = 12 + (index * 37) % 380 if template.location == "line" else None
            records.append(
                Finding(
                    finding_id=f"FND-SYN-{index + 1:04d}",
                    assessment_id=assessment.assessment_id,
                    application_id=assessment.application_id,
                    category=template.category,
                    finding_type=template.finding_type,
                    severity=template.severity,
                    confidence=template.confidence,
                    source_file=source_file,
                    line_number=line_number,
                    description=template.description,
                    detection_method=SYNTHETIC_DETECTION_METHOD,
                    detected_at=assessment.assessment_timestamp
                    + timedelta(seconds=15 * (position + 1)),
                )
            )
            index += 1
    return records


def build_fixture_dataset() -> ContractDataset:
    """Build and integrity-check the synthetic fixture dataset."""
    assessments = _assessments()
    dataset = ContractDataset(
        applications=list(SEED_APPLICATIONS),
        assessments=assessments,
        findings=_findings(assessments),
    )
    validate_integrity(dataset)
    return dataset


def render_fixtures() -> dict[str, str]:
    """Map each fixture filename to its rendered JSON text."""
    dataset = build_fixture_dataset()
    return {
        DATASET_FILES["applications"]: dump_records(dataset.applications),
        DATASET_FILES["assessments"]: dump_records(dataset.assessments),
        DATASET_FILES["findings"]: dump_records(dataset.findings),
    }
