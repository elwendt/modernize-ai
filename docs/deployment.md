# Deployment

Status as of version 0.1.0. Only **local** execution is supported. Public deployment
is planned and requires explicit project-owner approval.

## Local (without Docker)

See the [README](../README.md#local-installation-windows-powershell) for virtual
environment setup. Then:

```powershell
uvicorn app.main:create_app --factory --reload     # backend on :8000
streamlit run frontend/streamlit_app.py            # frontend on :8501
```

## Local with Docker Compose

Prerequisites: Docker Engine with Compose v2 (Docker Desktop on Windows/macOS).

```powershell
docker compose config --quiet     # validate the configuration
docker compose up --build         # build images and start both services
docker compose ps                 # backend should report "healthy"
docker compose down               # stop and remove containers
```

| Service | Image | Port (host) | Health check |
|---|---|---|---|
| `backend` | `modernize-ai-backend:0.1.0` (`docker/backend.Dockerfile`) | `127.0.0.1:8000` | `GET /health` |
| `frontend` | `modernize-ai-frontend:0.1.0` (`docker/frontend.Dockerfile`) | `127.0.0.1:8501` | `GET /_stcore/health` |

- The frontend waits for the backend to be healthy (`depends_on: service_healthy`).
- The frontend reaches the backend at `http://backend:8000` through Compose service
  discovery on the private `modernize-net` bridge network.
- Configuration comes from `MODERNIZE_*` variables. Compose substitutes values from
  the shell or a local `.env` file, falling back to the defaults in `compose.yaml`.
- Both containers run as non-root with a read-only root filesystem (see
  [security.md](security.md)).
- The backend image includes the approved samples at `/srv/samples`
  (`MODERNIZE_SAMPLES_DIR`) and Bandit, so `POST /api/v1/assessments` works in the
  container. Bandit writes its report to the `/tmp` tmpfs.

### Validation status

Docker is **not installed** on the primary development machine, so the images have
not been run locally. The CI `docker-build` job builds both images. What has been
verified:

- The Docker-equivalent install (`pip install --constraint constraints.txt .` into a
  clean Python 3.12 virtual environment) bundles the snapshot data, and
  `uvicorn app.main:create_app --factory` serves `/health` and the analytics
  endpoints from the installed package.
- `compose.yaml` and the CI workflow parse as valid YAML.
- The CI `docker-build` job runs `docker compose config` and `docker compose build`
  on GitHub-hosted runners once the branch is pushed.

## Continuous integration

`.github/workflows/ci.yml` runs on pushes to `main` and `feature/**` and on pull
requests to `main`:

1. **lint-and-test:** checkout → Python 3.12 → install with `constraints.txt` →
   `ruff check` → `ruff format --check` → `python -m app.contracts check` → `pytest`.
2. **docker-build:** `docker compose config --quiet` → `docker compose build`.

No external credentials are required.

## Updating pinned dependencies

After changing dependencies in `pyproject.toml`:

```powershell
python -m pip install -e ".[dev,frontend]"
python -m pip freeze --exclude-editable > constraints.txt
```

Then restore the explanatory header at the top of `constraints.txt`, run the tests,
and commit both files together.

## Planned: public deployment

Not implemented. Intended direction, subject to project-owner decisions on hosting
and DNS:

- A single Linux host running Docker Compose.
- Caddy as reverse proxy with automatic HTTPS/TLS for the personal domain.
- Only Caddy publishes ports (80/443). Backend and frontend are reachable only on
  the internal network.
- Production settings: `MODERNIZE_ENVIRONMENT=production`, JSON logs, docs exposure
  reviewed.
- The snapshot analytics repository keeps the site working independently of
  Databricks Free Edition availability.
