# ADR-0003: Environment configuration with pydantic-settings and stdlib JSON logging

- **Status:** Proposed
- **Date:** 2026-12-14

## Context

Configuration must be externalised, never contain committed secrets, and work the
same locally, in Docker and in CI. Logs must be structured and suitable for
container log collection without capturing sensitive data.

## Decision

- **Configuration:** `pydantic-settings` classes (`app/config.py`,
  `frontend/config.py`) read variables prefixed `MODERNIZE_` and optionally an
  untracked `.env` file. Settings are typed, validated (`Literal` enums, URL and
  range checks) and immutable. `.env.example` documents every variable.
- **Logging:** the standard `logging` module with a small JSON formatter
  (`app/logging_config.py`). Structured fields are passed via
  `extra={"context": {...}}`. A request-ID context variable is attached to every record.
  Uvicorn loggers are routed through the root handler, and `uvicorn.access` is
  replaced by a single structured log line per request from the middleware.
- Tests build settings with `_env_file=None` and clear `MODERNIZE_*` variables, so a
  developer's local configuration cannot affect results.

## Alternatives considered

- **`structlog` / `loguru`:** richer APIs, but extra dependencies that Day 1 does
  not need.
- **`os.environ` lookups:** no validation or typing, and configuration access is
  scattered across the codebase.
- **YAML/TOML configuration files:** another place for secrets to leak, and less
  idiomatic for containers.

## Consequences

- One consistent configuration mechanism across backend, frontend, Compose and CI.
- JSON logs work with any log collector. `MODERNIZE_LOG_FORMAT=text` gives readable
  local output.
- Adding a secret later (for example an LLM API key) means adding a `SecretStr` field,
  so it is never logged or echoed.
