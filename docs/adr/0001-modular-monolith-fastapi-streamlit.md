# ADR-0001: Modular monolith with FastAPI backend and Streamlit frontend

- **Status:** Proposed
- **Date:** 2026-12-14

## Context

ModernizeAI needs a presentation layer, an API, business services, analysis, data
access and LLM integration. It has a seven-day MVP target and one implementation
engineer, and it must be deployable to a single host. The approved stack names
FastAPI and Streamlit and rules out microservices without approval.

## Decision

Build two deployable units:

1. A **FastAPI backend** (`app/`), organised internally as layers: API → services →
   analyzers → repositories. It is created through an application factory
   (`create_app(settings)`) with dependencies supplied via FastAPI `Depends`.
2. A **Streamlit frontend** (`frontend/`) that talks to the backend only through a
   documented HTTP API client.

Interfaces are `typing.Protocol` classes defined next to their consumers (for
example `AnalyticsRepository`). Concrete implementations are created once in the
factory and stored on `app.state`. Operational endpoints (`/`, `/health`,
`/version`) live at the root, and resource endpoints under `/api/v1`.

## Alternatives considered

- **Streamlit only (no API):** fastest to build, but puts business logic in the UI
  and gives no documented API surface. This violates the layering requirements.
- **Microservices (separate analysis, analytics and LLM services):** more
  operational complexity than the project needs, and explicitly excluded.
- **Abstract base classes instead of Protocols:** these would require inheritance.
  Protocols allow structural typing and simple test doubles.

## Consequences

- Clear separation of concerns while running as two containers on one host.
- The factory allows isolated tests with custom settings and no import-time side effects.
- Day 1 routes call the repository directly. A service layer is introduced once
  there is business logic to host, which avoids empty pass-through classes.
- Splitting a module into its own service later would need a new ADR.
