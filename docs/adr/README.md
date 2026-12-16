# Architectural Decision Records

Each ADR records one significant decision: title, status, context, decision,
alternatives considered and consequences. Status is *Proposed* until the project
owner approves it, then *Accepted* (or *Superseded by ADR-NNNN*).

| ADR | Title | Status |
|---|---|---|
| [0001](0001-modular-monolith-fastapi-streamlit.md) | Modular monolith with FastAPI backend and Streamlit frontend | Proposed |
| [0002](0002-snapshot-analytics-repository.md) | Snapshot-based analytics repository behind a repository interface | Proposed |
| [0003](0003-configuration-and-logging.md) | Environment configuration with pydantic-settings and stdlib JSON logging | Proposed |
| [0004](0004-python-312-pip-constraints.md) | Python 3.12 baseline with pip and a constraints file | Proposed |
| [0005](0005-container-layout.md) | Two hardened, multi-stage container images orchestrated by Compose | Proposed |
| [0006](0006-contract-implementation-and-identifiers.md) | Data contract implementation, identifiers and provenance | Accepted |
| [0007](0007-deterministic-static-analysis.md) | Deterministic static analysis of approved samples | Proposed |
