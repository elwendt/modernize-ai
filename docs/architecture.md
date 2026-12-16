# Architecture

Status as of Day 2 (data contract 1.0.0 and static analysis). Sections are marked **Implemented** or
**Planned**; planned items describe intent, not existing code.

## Overview

ModernizeAI is a modular monolith: one FastAPI backend and one Streamlit frontend,
deployed as two containers. Analytical processing happens in Databricks, and the
application consumes its results as snapshots (see [ADR-0001](adr/0001-modular-monolith-fastapi-streamlit.md)).

```text
 ┌──────────────────────┐   HTTP/JSON    ┌──────────────────────────────────────────┐
 │ Streamlit frontend   │ ─────────────▶ │ FastAPI backend                          │
 │  pages, API client   │                │  API layer (routes, errors, middleware)  │
 └──────────────────────┘                │  Services: assessment, registry, export  │
                                         │  Analyzers: discovery, AST, Bandit       │
                                         │  Contract models + dataset validation    │
                                         │  Repository layer                        │
                                         └──────┬──────────────┬───────────────┬────┘
                                                │              │               │
                                                ▼              ▼               ▼
          samples/ (approved, read-only)   exports/<id>/contract/*.json   Analytics snapshot (JSON)
          parsed, never executed           ──▶ Databricks Bronze (owner)  ◀── Databricks gold (planned)
```

Operational storage (SQLite) and the LLM provider are planned.

## Layers

| # | Layer | Location | Status |
|---|---|---|---|
| 1 | Presentation | `frontend/` | Implemented: overview, backend status, navigation; other pages planned |
| 2 | API | `app/api/` | Implemented: system and analytics routes, error mapping, request middleware |
| 3 | Application services | `app/services/` | Implemented: assessment orchestration, target registry, export |
| 4 | Deterministic analysis | `app/analyzers/` | Implemented: source discovery, Python AST, Bandit ([analyzers.md](analyzers.md)) |
| 5 | Repository / data access | `app/repositories/` | Implemented: `SnapshotAnalyticsRepository` |
| 6 | Operational storage | SQLite | Planned |
| 7 | Analytical platform | `databricks/` (owner) | Bronze tables and ingestion in progress; Silver/Gold planned |
| 8 | LLM recommendations | `app/services/` | Planned (interface defined) |
| 9 | Infrastructure | `docker/`, `compose.yaml`, `.github/` | Implemented for local use; deployment planned |

### Dependency rules

- The frontend talks to the backend **only** through `frontend/api_client.py` over
  HTTP. It holds no business logic, credentials or database access.
- Routes depend on interfaces (`AnalyticsRepository` Protocol), resolved through
  FastAPI dependencies in `app/api/dependencies.py`. Concrete implementations are
  created once in the application factory and stored on `app.state`.
- Domain errors (`app/errors.py`) are HTTP-agnostic; `app/api/error_handlers.py`
  maps them to responses.
- Analytics routes call the repository directly because there is no business logic
  to host there yet. Assessment routes go through the `AssessmentRunner` service
  interface (`app/services/interfaces.py`).
- All records that leave the application (exports, assessment API responses and
  fixtures) are contract 1.0.0 Pydantic models (`app/models/contract.py`) and pass
  cross-record integrity validation (`app/contracts/dataset.py`).

## Backend (implemented)

- **Application factory:** `app.main:create_app` builds the app from a `Settings`
  object, so tests and alternative configurations need no global state. Run with
  `uvicorn app.main:create_app --factory`.
- **Configuration:** `app/config.py`, pydantic-settings, `MODERNIZE_` prefix,
  optional `.env` file, immutable settings ([ADR-0003](adr/0003-configuration-and-logging.md)).
- **Logging:** standard-library logging with a JSON formatter. Each request is
  logged once with method, path, status, duration and request ID.
- **Request IDs:** `X-Request-ID` is accepted if it is short and log-safe; otherwise a
  UUID is generated. It is returned in the response header and in error bodies.
- **Error envelope:** every error has the shape:

  ```json
  {"error": {"code": "not_found", "message": "...", "request_id": "...", "details": [...]}}
  ```

  | Situation | Status | `code` |
  |---|---|---|
  | Unknown route / resource | 404 | `not_found` |
  | Wrong HTTP method | 405 | `method_not_allowed` |
  | Invalid input | 422 | `validation_error` (location/message/type only, no echoed input) |
  | Snapshot or sample directory missing or invalid | 503 | `data_source_unavailable` |
  | Unexpected exception | 500 | `internal_error` (generic message, traceback logged) |

### Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Service identification |
| GET | `/health` | Liveness (independent of optional data sources) |
| GET | `/version` | Application version (declared in `pyproject.toml`, exposed as `app.__version__`) |
| GET | `/api/v1/analytics/snapshot` | Current analytics snapshot |
| GET | `/api/v1/analytics/metrics/{metric_name}` | One snapshot metric |
| GET | `/api/v1/assessments/targets` | Application IDs approved for assessment |
| POST | `/api/v1/assessments` | Run an assessment of an approved sample. 200 (COMPLETED or FAILED), 404 unapproved, 422 invalid, 503 sample unavailable |
| GET | `/docs`, `/redoc`, `/openapi.json` | API documentation (toggle with `MODERNIZE_DOCS_ENABLED`) |

Operational endpoints stay at the root so health checks use stable paths.
Resource endpoints are versioned under `/api/v1`.

## Analytics snapshot (implemented, provisional)

The public application must run when Databricks Free Edition is unavailable, so
analytics are read from a validated JSON snapshot
([ADR-0002](adr/0002-snapshot-analytics-repository.md)). The bundled file
`app/data/snapshots/demo_analytics_snapshot.json` is **synthetic** and marked
`"contract_status": "provisional"`. Its schema (`app/models/analytics.py`) is
separate from the data contract and remains provisional until the owner defines
Gold-layer analytics.

## Data contract and assessments (implemented)

- **Contract 1.0.0:** Pydantic models in `app/models/contract.py`, generated JSON
  Schemas and deterministic synthetic fixtures in `contracts/`, and a CLI
  (`python -m app.contracts`). See [contracts/README.md](../contracts/README.md) and
  [ADR-0006](adr/0006-contract-implementation-and-identifiers.md).
- **Assessments:** `AssessmentService` resolves an approved application, runs the
  analyzers on vetted files, and builds contract records with deterministic finding
  IDs. Any error gives a FAILED assessment with zero findings. See
  [analyzers.md](analyzers.md) and [ADR-0007](adr/0007-deterministic-static-analysis.md).
- **Export:** `python -m app.assessments run APP-001` writes
  `exports/<assessment-id>/contract/*.json` for Databricks, plus non-contract
  observations. Results are not persisted in the application yet.

## Frontend (implemented)

- `frontend/streamlit_app.py` uses `st.navigation` with an *Overview* page and four
  pages grouped under *Planned*: Application Discovery, Risk Assessment, Analytics
  and Modernization Roadmap.
- The Analytics page also displays the synthetic demo snapshot, clearly labelled.
- `ModernizeApiClient` turns network, HTTP and JSON failures into `BackendError`,
  and `get_status()` never raises, so pages degrade gracefully.

## Planned architecture

- **Further analysis:** pip-audit dependency findings and SQLAlchemy Inspector
  database findings. More bundled samples.
- **Operational storage:** SQLite via SQLAlchemy behind repository interfaces.
- **Analytical platform:** owner-built Databricks medallion pipelines that ingest the
  exported contract records into Bronze. The application consumes Gold-layer snapshots.
- **LLM recommendations:** a configurable provider behind `RecommendationService`.
  Outputs are structured and Pydantic-validated, must cite deterministic evidence,
  and need human review. The system stays functional without the LLM.
