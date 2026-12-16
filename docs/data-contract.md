Establish the ModernizeAI shared data contract in `docs/data-contract.md`.

The contract must define three entities.

## Application

- application_id: string, required
- application_name: string, required
- department: string, required
- technology_stack: array of strings, required
- business_criticality: string, required
- lifecycle_status: string, required

## Assessment

- assessment_id: string, required
- application_id: string, required
- assessment_timestamp: UTC timestamp, required
- analyzer_version: string, required
- assessment_status: string, required

## Finding

- finding_id: string, required
- assessment_id: string, required
- application_id: string, required
- category: string, required
- finding_type: string, required
- severity: string, required
- confidence: string, required
- source_file: nullable string
- line_number: nullable integer
- description: string, required
- detection_method: string, required
- detected_at: UTC timestamp, required

## Controlled vocabularies

- Severity: CRITICAL, HIGH, MEDIUM, LOW, INFO
- Confidence: HIGH, MEDIUM, LOW
- Category: SECURITY, ARCHITECTURE, DEPENDENCY, DATABASE, MAINTAINABILITY
- Business criticality: CRITICAL, HIGH, MEDIUM, LOW
- Lifecycle status: ACTIVE, MAINTENANCE, DEPRECATED, RETIRED
- Assessment status: PENDING, RUNNING, COMPLETED, FAILED

## Requirements

1. Document field definitions, data types, nullability, identifiers, and entity relationships.
2. Document equivalent Python, JSON, and Spark SQL data types.
3. Create corresponding Pydantic models and enumerations.
4. Generate JSON schemas from the Pydantic models.
5. Create synthetic example records.
6. Implement data validation tests.
7. Specify ISO 8601 UTC timestamp serialization.
8. Document referential integrity requirements.
9. Assign the initial data contract version as 1.0.0.
10. Inspect existing models before making changes.
11. Report any conflicts with the existing application architecture.
12. Do not independently change field names or controlled vocabularies without approval.

The project owner will implement compatible Spark schemas and Delta tables in Databricks.

Do not modify the project owner's Databricks worktree.

Do not commit private Claude Code instructions or push or merge changes without approval.