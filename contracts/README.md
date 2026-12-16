# Data contract artifacts — version 1.0.0

This directory holds the machine-readable artifacts that implement the shared data
contract in [`docs/data-contract.md`](../docs/data-contract.md). That document is
authoritative for entity names, field names, nullability and controlled
vocabularies. This README documents how the application implements it, including
the constraints the contract leaves open (approved by the project owner on
2026-12-16).

| Path | Content | Source |
|---|---|---|
| `schemas/application.schema.json` | JSON Schema (draft 2020-12) | generated from `app/models/contract.py` |
| `schemas/assessment.schema.json` | JSON Schema (draft 2020-12) | generated |
| `schemas/finding.schema.json` | JSON Schema (draft 2020-12) | generated |
| `fixtures/applications.json` | 5 applications (JSON array) | generated, **synthetic** |
| `fixtures/assessments.json` | 10 assessments (JSON array) | generated, **synthetic** |
| `fixtures/findings.json` | 50 findings (JSON array) | generated, **synthetic** |

Do not edit these files by hand. The Pydantic models are the single source of truth.

## Commands

```powershell
python -m app.contracts generate            # regenerate schemas and fixtures
python -m app.contracts check               # fail if committed artifacts are stale or invalid
python -m app.contracts validate <dir>      # validate any dataset directory (e.g. an export)
```

`check` runs in CI. Exit codes: `0` success, `1` validation or drift failure,
`2` usage error.

## Entities and types

Timestamps are UTC and use Spark `TIMESTAMP`. JSON has no native timestamp type,
so they are ISO 8601 strings (see [Serialization](#serialization)).

### Application

| Field | Python | JSON Schema | Spark SQL | Null | Constraint |
|---|---|---|---|---|---|
| application_id | `str` | string | STRING | no | `^APP-[0-9]{3}$` |
| application_name | `str` | string | STRING | no | non-blank |
| department | `str` | string | STRING | no | non-blank |
| technology_stack | `list[str]` | array of string | ARRAY&lt;STRING&gt; | no | ≥ 1 item; items non-blank, never null |
| business_criticality | `BusinessCriticality` | string enum | STRING | no | CRITICAL, HIGH, MEDIUM, LOW |
| lifecycle_status | `LifecycleStatus` | string enum | STRING | no | ACTIVE, MAINTENANCE, DEPRECATED, RETIRED |

### Assessment

| Field | Python | JSON Schema | Spark SQL | Null | Constraint |
|---|---|---|---|---|---|
| assessment_id | `str` | string | STRING | no | `^ASM-[A-Z0-9]+(-[A-Z0-9]+)*$`, ≤ 64 chars |
| application_id | `str` | string | STRING | no | references Application |
| assessment_timestamp | `datetime` (UTC) | string, date-time | TIMESTAMP | no | UTC only |
| analyzer_version | `str` | string | STRING | no | non-blank |
| assessment_status | `AssessmentStatus` | string enum | STRING | no | PENDING, RUNNING, COMPLETED, FAILED |

### Finding

| Field | Python | JSON Schema | Spark SQL | Null | Constraint |
|---|---|---|---|---|---|
| finding_id | `str` | string | STRING | no | `^FND-[A-Z0-9]+(-[A-Z0-9]+)*$`, ≤ 64 chars |
| assessment_id | `str` | string | STRING | no | references Assessment |
| application_id | `str` | string | STRING | no | equals the assessment's application_id |
| category | `FindingCategory` | string enum | STRING | no | SECURITY, ARCHITECTURE, DEPENDENCY, DATABASE, MAINTAINABILITY |
| finding_type | `str` | string | STRING | no | non-blank |
| severity | `Severity` | string enum | STRING | no | CRITICAL, HIGH, MEDIUM, LOW, INFO |
| confidence | `Confidence` | string enum | STRING | no | HIGH, MEDIUM, LOW |
| source_file | `str \| None` | string or null | STRING | **yes** | non-blank when present; relative path |
| line_number | `int \| None` | integer or null | INT | **yes** | 1 to 2,147,483,647; requires source_file |
| description | `str` | string | STRING | no | non-blank |
| detection_method | `str` | string | STRING | no | non-blank |
| detected_at | `datetime` (UTC) | string, date-time | TIMESTAMP | no | UTC only |

### General rules

- **Every field is present in every record.** Nullable fields are written as an
  explicit `null`, never omitted.
- **Undeclared fields are rejected** (`additionalProperties: false`).
- **Vocabulary values are exact, case-sensitive uppercase strings.**
- **Integers are strict:** `"12"`, `12.0` and `true` are not valid line numbers.

## Serialization

- **Files:** UTF-8 JSON arrays with one object per record, LF line endings and
  two-space indentation. Spark needs `multiLine = true` to read them.
- **Timestamp output:** always `YYYY-MM-DDTHH:MM:SS.sssZ`, UTC with millisecond
  precision, e.g. `2026-12-02T09:00:15.000Z`. This matches Spark's default JSON
  timestamp pattern `yyyy-MM-dd'T'HH:mm:ss[.SSS][XXX]`. Set
  `spark.sql.session.timeZone = UTC` when reading.
- **Timestamp input:** accepts `Z` or `+00:00` with 0–6 fractional digits. Naive
  timestamps, other offsets, date-only values and epoch numbers are rejected.

## Identifiers

| Entity | Format | Synthetic fixtures | Real assessments |
|---|---|---|---|
| Application | `APP-NNN` | `APP-001`..`APP-005` (the Day 1 seed records) | the same registered IDs |
| Assessment | `ASM-…` | `ASM-SYN-0001`..`ASM-SYN-0010` | `ASM-<UTC yyyymmddThhmmssZ>-<8 hex>` |
| Finding | `FND-…` | `FND-SYN-0001`..`FND-SYN-0050` | `FND-<16 hex>`, a hash of assessment, rule and location |

- The `SYN` segment keeps synthetic identifiers from colliding with real ones.
- One application ID always means the same entity. The fixture applications are
  identical to the Day 1 Bronze seed rows in
  `databricks/notebooks/02_create_bronze_tables.py`.
- Real finding IDs are deterministic, so re-exporting the same assessment
  reproduces the same IDs. A new assessment gets new assessment and finding IDs.

## Referential integrity

`app.contracts.dataset.validate_integrity` enforces these rules before any dataset
is written. `load_dataset` enforces them again when a dataset is read.

1. Identifiers are unique within each entity.
2. Every `Assessment.application_id` references an Application in the dataset.
3. Every `Finding.assessment_id` references an Assessment in the dataset, and the
   finding's `application_id` equals that assessment's `application_id`.
4. Findings belong only to `COMPLETED` assessments. If any analyzer fails, the
   assessment is `FAILED` and has zero findings. A partial result is never
   reported as `COMPLETED`. A `COMPLETED` assessment with zero findings is valid.
5. A finding's `detected_at` is not earlier than its assessment's
   `assessment_timestamp`.

## Synthetic fixtures versus real analyzer output

The fixtures are **fictional** and generated deterministically, with no randomness.

| Assessment | Application | Status | Findings |
|---|---|---|---|
| ASM-SYN-0001 / 0002 | APP-001 | COMPLETED / COMPLETED | 8 / 6 |
| ASM-SYN-0003 / 0004 | APP-002 | COMPLETED / COMPLETED | 7 / 6 |
| ASM-SYN-0005 / 0006 | APP-003 | COMPLETED / COMPLETED | 6 / 5 |
| ASM-SYN-0007 / 0008 | APP-004 | COMPLETED / COMPLETED | 6 / **0** |
| ASM-SYN-0009 / 0010 | APP-005 | COMPLETED / **FAILED** | 6 / 0 |

- The findings cover every category, severity and confidence value.
- They include application-level findings (null `source_file` and `line_number`)
  and file-level findings (null `line_number`).

**How to tell synthetic records from real ones**, without any extra fields:

| | Synthetic fixtures | Real analyzer output |
|---|---|---|
| Location | `contracts/fixtures/` (committed) | `exports/<assessment-id>/contract/` (generated, not committed) |
| `analyzer_version` | `synthetic-fixture-1.0.0` | ModernizeAI and analyzer versions |
| `detection_method` | `SYNTHETIC` | `AST_RULE` or `BANDIT` |
| ID segment | `-SYN-` | none |

## Implementation decisions beyond the contract text

The contract defines fields and vocabularies but does not specify the points
below. The project owner approved them on 2026-12-16; they should be folded into
`docs/data-contract.md`.

- **Identifier formats:** as listed in [Identifiers](#identifiers).
- **Non-blank strings:** required strings must contain a non-whitespace character.
- **`technology_stack`:** at least one item, no null or blank items. The Day 1
  notebook declares `ArrayType(StringType())`, which allows nulls by default.
  Declare `ArrayType(StringType(), containsNull=False)` to match.
- **`line_number`:** must be ≥ 1, fit Spark `INT`, and appear only with a `source_file`.
- **Timestamps:** UTC only, serialized with millisecond precision and a `Z` suffix.
- **Partial failure:** reported as `FAILED` with zero findings (integrity rule 4).
- **Provenance:** identified by `analyzer_version`, `detection_method`, the ID
  segment and the storage location. No provenance fields are added.
