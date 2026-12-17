# ADR-0006: Data contract implementation, identifiers and provenance

- **Status:** Accepted. The project owner approved the implementation defaults on 2026-12-16.
- **Date:** 2026-12-16

## Context

`docs/data-contract.md` defines the Application, Assessment and Finding entities,
their nullability and their controlled vocabularies. The Databricks Bronze pipeline
(owner workstream) and the application must agree on exact JSON. The contract does
not specify identifier formats, string rules, timestamp serialization, partial
failure or provenance, and new contract fields require approval.

## Decision

- **Single source of truth.** Pydantic v2 models in `app/models/contract.py` define
  the contract in code. JSON Schemas (draft 2020-12) and the synthetic fixtures in
  `contracts/` are generated from them (`python -m app.contracts generate`), and CI
  checks them for drift (`check`).
- **Strict validation:**
  - Undeclared fields are rejected.
  - Required strings must not be blank.
  - Vocabulary values are exact and case-sensitive.
  - `line_number` is a strict integer from 1 to 2³¹−1 and needs a `source_file`.
  - `technology_stack` has at least one item and no nulls.
  - Timestamps must be UTC and are serialized as `YYYY-MM-DDTHH:MM:SS.sssZ`.
- **Identifiers:**
  - Applications: `APP-NNN`, using the Day 1 seed IDs.
  - Synthetic records: `ASM-SYN-NNNN` and `FND-SYN-NNNN`.
  - Real assessments: `ASM-<UTC start>-<8 random hex>`.
  - Real findings: `FND-<16 hex of SHA-256>` over assessment, detection method,
    finding type, location and rule fingerprint.
- **Integrity rules** are checked before every write and read: unique IDs, valid
  references, matching application IDs, findings only on COMPLETED assessments, and
  no finding detected before its assessment started.
- **Provenance without new fields.** Synthetic and real data are told apart by:
  - `analyzer_version` (`synthetic-fixture-1.0.0` versus real analyzer versions);
  - `detection_method` (`SYNTHETIC`, `AST_RULE`, `BANDIT`);
  - the `SYN` segment in IDs;
  - the storage location (`contracts/fixtures/` versus `exports/`).
- **Partial failure:** an assessment is FAILED with zero findings if any analyzer fails.

## Alternatives considered

- **Hand-written JSON Schemas:** these would drift from the code. Generating them
  keeps one source.
- **Random UUIDs for findings:** re-exporting the same assessment would produce new
  IDs and break Delta MERGE idempotency.
- **Add `source_type`/`provenance` fields:** clearer, but they change the contract.
  This is deferred to a contract revision proposal (Day 3).
- **Export partial results as COMPLETED or with a new status:** the first misrepresents
  the analysis, and the second requires a contract change.

## Consequences

- Databricks can validate files with the same schemas, and the fixture applications
  match the Bronze seed rows exactly.
- Re-exporting the same assessment is idempotent, while new assessments never collide.
- When analysis fails, its partial evidence is dropped from the contract output and
  kept only in the non-contract run summary.
- Contract changes require updating the models, regenerating artifacts and getting
  owner approval.
