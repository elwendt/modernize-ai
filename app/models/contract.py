"""Pydantic models for the ModernizeAI shared data contract, version 1.0.0.

``docs/data-contract.md`` is authoritative: field names, nullability and controlled
vocabularies here must match it exactly. Constraints that the contract leaves
open (identifier formats, non-blank strings, UTC serialization, line-number
bounds) follow the implementation decisions documented in ``contracts/README.md``.

These models are the first validation boundary for every record the application
produces or exports: synthetic fixtures, analyzer findings and API responses.
"""

import re
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    WithJsonSchema,
    model_validator,
)

CONTRACT_VERSION = "1.0.0"


# --------------------------------------------------------------------------- vocabularies
class Severity(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class Confidence(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class FindingCategory(StrEnum):
    SECURITY = "SECURITY"
    ARCHITECTURE = "ARCHITECTURE"
    DEPENDENCY = "DEPENDENCY"
    DATABASE = "DATABASE"
    MAINTAINABILITY = "MAINTAINABILITY"


class BusinessCriticality(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class LifecycleStatus(StrEnum):
    ACTIVE = "ACTIVE"
    MAINTENANCE = "MAINTENANCE"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


class AssessmentStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# --------------------------------------------------------------------------- field types
# A required string must contain at least one non-whitespace character.
NonBlankStr = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]

APPLICATION_ID_PATTERN = r"^APP-[0-9]{3}$"
ASSESSMENT_ID_PATTERN = r"^ASM-[A-Z0-9]+(-[A-Z0-9]+)*$"
FINDING_ID_PATTERN = r"^FND-[A-Z0-9]+(-[A-Z0-9]+)*$"
IDENTIFIER_MAX_LENGTH = 64

ApplicationId = Annotated[
    str, StringConstraints(pattern=APPLICATION_ID_PATTERN, max_length=IDENTIFIER_MAX_LENGTH)
]
AssessmentId = Annotated[
    str, StringConstraints(pattern=ASSESSMENT_ID_PATTERN, max_length=IDENTIFIER_MAX_LENGTH)
]
FindingId = Annotated[
    str, StringConstraints(pattern=FINDING_ID_PATTERN, max_length=IDENTIFIER_MAX_LENGTH)
]

# Spark SQL INT is a signed 32-bit integer.
SPARK_INT_MAX = 2_147_483_647

# ISO 8601 / RFC 3339 timestamp with an explicit UTC designator. "+00:00" is accepted
# on input; output always uses "Z".
_UTC_TIMESTAMP_PATTERN = (
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?(Z|\+00:00)$"
)
_UTC_TIMESTAMP_RE = re.compile(_UTC_TIMESTAMP_PATTERN)


def _parse_utc_timestamp(value: Any) -> datetime:
    """Accept only timezone-aware UTC datetimes or UTC ISO 8601 strings."""
    if isinstance(value, datetime):
        offset = value.utcoffset()
        if offset is None:
            raise ValueError("timestamp must be timezone-aware UTC")
        if offset.total_seconds() != 0:
            raise ValueError("timestamp must be in UTC (offset +00:00)")
        return value.astimezone(UTC)
    if isinstance(value, str):
        if not _UTC_TIMESTAMP_RE.fullmatch(value):
            raise ValueError(
                "timestamp must be ISO 8601 UTC, e.g. 2026-12-16T14:30:00.000Z "
                "('Z' or '+00:00' designator required)"
            )
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
    raise ValueError("timestamp must be an ISO 8601 UTC string")


def format_utc_timestamp(value: datetime) -> str:
    """Serialize as ``YYYY-MM-DDTHH:MM:SS.sssZ`` (millisecond precision, UTC)."""
    value = value.astimezone(UTC)
    return value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond // 1000:03d}Z"


UtcTimestamp = Annotated[
    datetime,
    BeforeValidator(_parse_utc_timestamp),
    PlainSerializer(format_utc_timestamp, return_type=str, when_used="json"),
    WithJsonSchema(
        {
            "type": "string",
            "format": "date-time",
            "pattern": _UTC_TIMESTAMP_PATTERN,
            "description": "ISO 8601 UTC timestamp, serialized as YYYY-MM-DDTHH:MM:SS.sssZ.",
        }
    ),
]


class _ContractModel(BaseModel):
    """Shared configuration: immutable records that reject undeclared fields."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_enum_values=False)


# --------------------------------------------------------------------------- entities
class Application(_ContractModel):
    """A legacy application in the modernization portfolio."""

    model_config = ConfigDict(title="Application")

    application_id: ApplicationId = Field(description="Unique application identifier.")
    application_name: NonBlankStr = Field(description="Human-readable application name.")
    department: NonBlankStr = Field(description="Owning department.")
    technology_stack: list[NonBlankStr] = Field(
        min_length=1, description="Technologies used by the application; no null items."
    )
    business_criticality: BusinessCriticality
    lifecycle_status: LifecycleStatus


class Assessment(_ContractModel):
    """One analysis run against an application."""

    model_config = ConfigDict(title="Assessment")

    assessment_id: AssessmentId = Field(description="Unique assessment identifier.")
    application_id: ApplicationId = Field(description="References Application.application_id.")
    assessment_timestamp: UtcTimestamp = Field(description="When the assessment started (UTC).")
    analyzer_version: NonBlankStr = Field(description="Version of the analyzers that ran.")
    assessment_status: AssessmentStatus


class Finding(_ContractModel):
    """A single fact established by deterministic analysis."""

    model_config = ConfigDict(
        title="Finding",
        # Mirror the line_number-requires-source_file rule for non-Python consumers.
        json_schema_extra={
            "if": {"properties": {"line_number": {"type": "integer"}}},
            "then": {"properties": {"source_file": {"type": "string"}}},
        },
    )

    finding_id: FindingId = Field(description="Unique finding identifier.")
    assessment_id: AssessmentId = Field(description="References Assessment.assessment_id.")
    application_id: ApplicationId = Field(
        description="Must equal the referenced assessment's application_id."
    )
    category: FindingCategory
    finding_type: NonBlankStr = Field(description="Rule or finding type identifier.")
    severity: Severity
    confidence: Confidence
    source_file: NonBlankStr | None = Field(
        description="Relative source path, or null for application-level findings."
    )
    line_number: Annotated[int, Field(strict=True, ge=1, le=SPARK_INT_MAX)] | None = Field(
        description="1-based line number; requires source_file."
    )
    description: NonBlankStr = Field(description="Explanation of the finding.")
    detection_method: NonBlankStr = Field(description="How the finding was detected.")
    detected_at: UtcTimestamp = Field(description="When the finding was detected (UTC).")

    @model_validator(mode="after")
    def _line_requires_file(self) -> "Finding":
        if self.line_number is not None and self.source_file is None:
            raise ValueError("line_number requires source_file")
        return self


CONTRACT_MODELS: dict[str, type[_ContractModel]] = {
    "application": Application,
    "assessment": Assessment,
    "finding": Finding,
}
