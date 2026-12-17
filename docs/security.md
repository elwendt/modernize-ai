# Security

Status as of version 0.1.0. This document separates controls that are
**implemented** from those that are **planned**, and lists known limitations.

## Scope and threat model (current)

The application currently runs locally only. It processes no user uploads and no
real data, and holds no credentials. It statically analyzes **only bundled, sanitized
samples** registered by application ID. Analytics data and contract fixtures are
synthetic.

The main risks at this stage are:
- leaked secrets, including secrets that appear in analyzed code;
- path traversal or symlink escape from the samples directory;
- accidental execution of analyzed code;
- information disclosure through errors or logs;
- resource exhaustion from synchronous analysis requests.

## Implemented controls

### Secrets and configuration
- No credentials exist in code or configuration. All settings come from `MODERNIZE_*`
  environment variables; `.env.example` documents them with non-secret defaults.
- `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), `.databrickscfg`,
  `*.pem`, `*.key`, `.streamlit/secrets.toml` and private agent files (`CLAUDE.md`, `.claude/`).
- `.dockerignore` is an allow-list. Only `pyproject.toml`, `constraints.txt`,
  `README.md`, `app/`, `frontend/` and `samples/` enter the build context, and `.env`
  files are explicitly excluded.
- The frontend holds no secrets. It only knows the backend base URL.

### Input validation and error handling
- Path parameters are validated (e.g. metric names must match `^[a-z][a-z0-9_]{0,63}$`).
- Validation errors return only location, message and type. Raw input values are never echoed.
- Unexpected exceptions return a generic `internal_error` message. Tracebacks go to
  server logs only.
- Data-source errors return `data_source_unavailable` without file paths or internals.
- The analytics snapshot is schema-validated (`extra="forbid"`, unique metric names)
  and size-limited (5 MiB) before use.

### Static analysis
- **Analyzed code is never executed.** The AST analyzer uses `ast.parse`, and Bandit
  parses code into an AST. Tests confirm that a payload file is not executed by either.
- **No caller-supplied paths or uploads.** The API and CLI accept only an approved
  application ID (`^APP-[0-9]{3}$`, registered in `app/services/registry.py`), which
  maps to a fixed subdirectory of `MODERNIZE_SAMPLES_DIR`.
- **Path restrictions:** the sample directory must not be a symlink and must resolve
  inside the samples root. Discovery rejects symlinked files and directories,
  requires every file to resolve inside the root, and bounds the work (200 files,
  1 MiB each). Rejections fail the assessment.
- **Bandit subprocess:**
  - It runs as `python -m bandit` with an argument list and no shell.
  - Its inputs are fixed options plus vetted relative file paths, and its working
    directory is the sample root.
  - It has a timeout (default 60 s) and writes JSON to a private temporary file.
  - At most 500 characters of its stderr are retained.
- **Secret redaction:** Bandit's hardcoded-password findings (B105–B107) quote the
  suspected secret. Their text is replaced, so values never reach exports, logs or
  Databricks.
- **Relative paths only:** exported `source_file` values are relative to the sample
  root, so no local machine paths are disclosed.
- **Failures are explicit:** analysis errors produce a FAILED assessment and are never
  reported as "no findings".
- **Container access:** in the backend image, samples are owned by root and read-only
  to the application user.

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

- pip-audit dependency vulnerability scanning (deferred from Day 2), and Bandit scans
  of ModernizeAI's own code in CI.
- LLM integration: API keys held only by the backend, prompts limited to verified
  findings, structured output validation, no proprietary or employer data sent to
  external AI services.
- Public deployment: Caddy reverse proxy with automatic HTTPS/TLS, security headers,
  request size and rate limits. Disable `/docs` in production if appropriate.
- Pinned base-image digests and image vulnerability scanning.

## Known limitations

- **No authentication or authorization.** Do not expose the stack beyond localhost.
- No rate limiting. `POST /api/v1/assessments` runs analysis synchronously, taking
  about a second for the bundled sample and bounded by the Bandit timeout. Repeated
  calls could tie up worker threads if the API were exposed.
- The assessment request body is small and strictly validated, but no global
  request-size limit is configured yet.
- Bandit reads its own configuration from the analyzed directory if one is present.
  Approved samples are trusted and bundled, so this is acceptable for the MVP.
- The UI/database coupling rule is a heuristic, and Bandit results are *possible*
  issues. Neither is a proven vulnerability (see [analyzers.md](analyzers.md)).
- No security headers (CSP, HSTS, etc.) yet. These are planned at the Caddy layer.
- OpenAPI documentation is enabled by default (`MODERNIZE_DOCS_ENABLED=true`).
- `constraints.txt` was generated on Windows. Linux-only transitive dependencies are
  not pinned by it.
- Docker images are built in CI, but they and the Compose hardening have not been run
  locally because Docker is not installed on the development machine.

## Reporting

This is a personal portfolio project. Report security concerns to the project owner directly.
