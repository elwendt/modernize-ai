# ADR-0005: Two hardened, multi-stage container images orchestrated by Compose

- **Status:** Proposed
- **Date:** 2026-12-14

## Context

Backend and frontend have different dependencies (Streamlit and its data stack are
large) and different runtime needs. Containers should run as non-root with minimal
exposure, and be deployable on a single Linux host behind Caddy later.

## Decision

- Separate Dockerfiles in `docker/`, both using the repository root as build context
  and sharing one allow-list `.dockerignore`.
- Multi-stage builds: a builder creates `/opt/venv` and installs the project with
  `constraints.txt`. The runtime stage copies only the virtual environment (plus
  the frontend page sources, which Streamlit executes from disk).
- Runtime: `python:3.12-slim`, dedicated non-root user (UID 10001), `HEALTHCHECK`
  using the Python standard library (no curl in the image).
- `compose.yaml`: private bridge network, frontend → `http://backend:8000` via service
  discovery, `depends_on: service_healthy`, ports bound to `127.0.0.1`, `read_only`,
  `tmpfs /tmp`, `cap_drop: ALL`, `no-new-privileges`.

## Alternatives considered

- **Single image running both processes:** needs a process supervisor and couples
  scaling and failures together.
- **Per-directory build contexts:** cannot reach the shared `pyproject.toml` and
  `constraints.txt`.
- **Distroless images:** smaller, but harder to debug and less familiar.
  Reconsider for production.

## Consequences

- The backend image stays free of Streamlit, pandas and pyarrow.
- Localhost-only ports are safe for development. Public exposure will go through Caddy.
- Not yet validated locally because Docker is unavailable on the development machine.
  The CI `docker-build` job validates and builds the images on push.
