# ADR-0002: Snapshot-based analytics repository behind a repository interface

- **Status:** Proposed
- **Date:** 2026-12-14

## Context

Analytics are produced in Databricks (medallion architecture, gold layer). The
public application must keep working when Databricks Free Edition is unavailable,
and Day 1 must not implement live Databricks authentication. The shared data
contract (`docs/data-contract.md`) has not been approved yet.

## Decision

- Define an `AnalyticsRepository` Protocol (`get_snapshot()`, `get_metric(name)`).
- Implement `SnapshotAnalyticsRepository`, which reads a JSON snapshot file and
  validates it with Pydantic (`extra="forbid"`, unique metric names, 5 MiB size
  limit). The file is loaded lazily, cached, and retried after a failure.
- Bundle a **synthetic** demo snapshot as package data. The file path is
  configurable via `MODERNIZE_SNAPSHOT_PATH`.
- Map a missing or invalid snapshot to HTTP 503 `data_source_unavailable`. `/health`
  stays independent of the snapshot.
- Mark the snapshot schema **provisional** (`contract_status`). Define no
  application, assessment or finding models until the contract is approved.

## Alternatives considered

- **Query Databricks SQL live:** couples availability to Free Edition and requires
  credentials in the public deployment. Out of scope for Day 1.
- **Load snapshots into SQLite:** possible later, but unnecessary for a small,
  read-only summary file.
- **Fail application startup when the snapshot is invalid:** rejected in favour of
  graceful degradation. The rest of the application should keep working.

## Consequences

- The application runs fully offline with deterministic demo data, and tests need no
  credentials.
- A future `DatabricksAnalyticsRepository`, or a snapshot exporter in the owner's
  pipeline, can replace the data source without changing routes.
- The snapshot schema will change when the data contract is approved. Consumers
  should treat it as unstable until then.
