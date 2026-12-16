# Security

Status as of version 0.1.0. This document separates controls that are
**implemented** from those that are **planned**, and lists known limitations.

## Scope and threat model (current)

The application currently runs locally only. It processes no user uploads and no
real data, and holds no credentials. The bundled analytics snapshot is synthetic.
The main risks at this stage are leaked secrets, information disclosure through
error responses or logs, and an unnecessarily broad container or network footprint.

## Implemented controls

### Secrets and configuration
- No credentials exist in code or configuration. All settings come from `MODERNIZE_*`
  environment variables; `.env.example` documents them with non-secret defaults.
- `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), `.databrickscfg`,
  `*.pem`, `*.key`, `.streamlit/secrets.toml` and private agent files (`CLAUDE.md`, `.claude/`).
- `.dockerignore` is an allow-list. Only `pyproject.toml`, `constraints.txt`,
  `README.md`, `app/` and `frontend/` enter the build context, and `.env` files are
  explicitly excluded.
- The frontend holds no secrets. It only knows the backend base URL.

### Input validation and error handling
- Path parameters are validated (e.g. metric names must match `^[a-z][a-z0-9_]{0,63}$`).
- Validation errors return only location, message and type. Raw input values are never echoed.
- Unexpected exceptions return a generic `internal_error` message. Tracebacks go to
  server logs only.
- Data-source errors return `data_source_unavailable` without file paths or internals.
- The analytics snapshot is schema-validated (`extra="forbid"`, unique metric names)
  and size-limited (5 MiB) before use.

### Logging
- Structured JSON logs record method, path, status and duration. They do not record
  request bodies, query strings, headers or credentials.
- Caller-supplied `X-Request-ID` values are accepted only if they match
  `^[A-Za-z0-9._-]{1,64}$`, which prevents log injection. Other values are replaced.

### Containers and network (written, not yet validated locally)
- Both images run as a dedicated non-root user (UID 10001) on `python:3.12-slim`.
- Multi-stage builds: the runtime images contain no build tooling or pip cache, and
  the backend image contains no source tree.
- Compose hardening: `read_only` root filesystem, `tmpfs` for `/tmp`, `cap_drop: [ALL]`,
  `no-new-privileges`.
- Published ports bind to `127.0.0.1` only. The services share a private bridge network.
- The Uvicorn `Server` header is disabled. Streamlit usage telemetry is disabled.
- No CORS is configured. The Streamlit frontend calls the API server-side, so browsers
  never call the API cross-origin.

### Supply chain and CI
- Dependency versions are pinned in `constraints.txt` and used by CI and Docker builds.
- The GitHub Actions workflow uses `permissions: contents: read` and
  `persist-credentials: false`, and needs no secrets.
- Ruff runs the `flake8-bandit` (`S`) rule set on every check.

## Planned controls

- Bandit and pip-audit scans in CI (dependency vulnerability scanning).
- Static analysis of *bundled synthetic samples only*. No arbitrary uploads during the
  MVP, and analyzed code is never executed.
- LLM integration: API keys held only by the backend, prompts limited to verified
  findings, structured output validation, no proprietary or employer data sent to
  external AI services.
- Public deployment: Caddy reverse proxy with automatic HTTPS/TLS, security headers,
  request size and rate limits. Disable `/docs` in production if appropriate.
- Pinned base-image digests and image vulnerability scanning.

## Known limitations

- **No authentication or authorization.** Do not expose the stack beyond localhost.
- No rate limiting or request-size limits yet. There are currently no endpoints that
  accept request bodies.
- No security headers (CSP, HSTS, etc.) yet. These are planned at the Caddy layer.
- OpenAPI documentation is enabled by default (`MODERNIZE_DOCS_ENABLED=true`).
- `constraints.txt` was generated on Windows. Linux-only transitive dependencies are
  not pinned by it.
- Docker images and Compose hardening have not been exercised locally because Docker
  is not installed on the development machine.

## Reporting

This is a personal portfolio project. Report security concerns to the project owner directly.
