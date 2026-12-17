"""Contract datasets: three JSON arrays (applications, assessments, findings).

A dataset is valid only if every record passes its Pydantic model *and* the
cross-record integrity rules below. The same functions validate synthetic
fixtures and real assessment exports before they are written.
"""

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from app.models.contract import Application, Assessment, AssessmentStatus, Finding

DATASET_FILES = {
    "applications": "applications.json",
    "assessments": "assessments.json",
    "findings": "findings.json",
}

_APPLICATIONS = TypeAdapter(list[Application])
_ASSESSMENTS = TypeAdapter(list[Assessment])
_FINDINGS = TypeAdapter(list[Finding])


class DatasetError(Exception):
    """A dataset could not be read or failed record-level validation."""


class IntegrityError(Exception):
    """A dataset violates cross-record integrity rules."""

    def __init__(self, violations: list[str]) -> None:
        self.violations = violations
        summary = "; ".join(violations[:5])
        more = f" (+{len(violations) - 5} more)" if len(violations) > 5 else ""
        super().__init__(f"{len(violations)} integrity violation(s): {summary}{more}")


@dataclass(frozen=True)
class ContractDataset:
    """Validated applications, assessments and findings."""

    applications: list[Application] = field(default_factory=list)
    assessments: list[Assessment] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


def _duplicates(values: list[str]) -> list[str]:
    return sorted(value for value, count in Counter(values).items() if count > 1)


def find_integrity_violations(dataset: ContractDataset) -> list[str]:
    """Return every cross-record rule violation (empty list when valid).

    Rules:
    1. Identifiers are unique within each entity.
    2. Every assessment references an application in the dataset.
    3. Every finding references an assessment in the dataset, and the finding's
       application_id equals that assessment's application_id.
    4. Findings belong only to COMPLETED assessments (a FAILED, PENDING or RUNNING
       assessment exports zero findings).
    5. A finding is not detected before its assessment started.
    """
    violations: list[str] = []

    for entity, ids in (
        ("application_id", [a.application_id for a in dataset.applications]),
        ("assessment_id", [a.assessment_id for a in dataset.assessments]),
        ("finding_id", [f.finding_id for f in dataset.findings]),
    ):
        violations.extend(f"duplicate {entity} {value}" for value in _duplicates(ids))

    application_ids = {a.application_id for a in dataset.applications}
    for assessment in dataset.assessments:
        if assessment.application_id not in application_ids:
            violations.append(
                f"assessment {assessment.assessment_id} references unknown application "
                f"{assessment.application_id}"
            )

    assessments = {a.assessment_id: a for a in dataset.assessments}
    for finding in dataset.findings:
        assessment = assessments.get(finding.assessment_id)
        if assessment is None:
            violations.append(
                f"finding {finding.finding_id} references unknown assessment "
                f"{finding.assessment_id}"
            )
            continue
        if finding.application_id != assessment.application_id:
            violations.append(
                f"finding {finding.finding_id} application_id {finding.application_id} does "
                f"not match assessment {assessment.assessment_id} ({assessment.application_id})"
            )
        if assessment.assessment_status is not AssessmentStatus.COMPLETED:
            violations.append(
                f"finding {finding.finding_id} belongs to {assessment.assessment_status.value} "
                f"assessment {assessment.assessment_id}"
            )
        if finding.detected_at < assessment.assessment_timestamp:
            violations.append(
                f"finding {finding.finding_id} detected before assessment "
                f"{assessment.assessment_id} started"
            )
    return violations


def validate_integrity(dataset: ContractDataset) -> None:
    """Raise :class:`IntegrityError` if the dataset violates any integrity rule."""
    violations = find_integrity_violations(dataset)
    if violations:
        raise IntegrityError(violations)


def dump_records(records: list[Application] | list[Assessment] | list[Finding]) -> str:
    """Serialize records as a pretty-printed JSON array with a trailing newline."""
    payload = [record.model_dump(mode="json") for record in records]
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def write_dataset(dataset: ContractDataset, directory: Path) -> dict[str, Path]:
    """Validate integrity, then write the three JSON arrays (UTF-8, LF line endings)."""
    validate_integrity(dataset)
    directory.mkdir(parents=True, exist_ok=True)
    contents = {
        "applications": dump_records(dataset.applications),
        "assessments": dump_records(dataset.assessments),
        "findings": dump_records(dataset.findings),
    }
    written: dict[str, Path] = {}
    for name, text in contents.items():
        path = directory / DATASET_FILES[name]
        path.write_text(text, encoding="utf-8", newline="\n")
        written[name] = path
    return written


def load_dataset(directory: Path) -> ContractDataset:
    """Read and validate a dataset directory (records and integrity)."""
    loaded = {}
    for name, adapter in (
        ("applications", _APPLICATIONS),
        ("assessments", _ASSESSMENTS),
        ("findings", _FINDINGS),
    ):
        path = directory / DATASET_FILES[name]
        try:
            loaded[name] = adapter.validate_json(path.read_bytes())
        except FileNotFoundError as exc:
            raise DatasetError(f"{path.name} is missing from {directory}") from exc
        except ValidationError as exc:
            raise DatasetError(f"{path.name} failed contract validation:\n{exc}") from exc
    dataset = ContractDataset(**loaded)
    validate_integrity(dataset)
    return dataset
