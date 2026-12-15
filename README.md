# ModernizeAI

Enterprise Application Modernization and Intelligence Platform.

ModernizeAI is a portfolio project that demonstrates how enterprise application
architecture, legacy-system discovery, static code analysis, cybersecurity
assessment, Databricks data engineering, business intelligence and generative AI
fit together. It will analyze **simulated** legacy applications, identify security
and architectural risks, transform the results into analytical datasets, and
generate evidence-grounded modernization recommendations for human review.

This is an educational and professional demonstration project, not a production
enterprise system.

## Project status

**Version 0.1.0 — application foundation (Day 1).**

| Area | Status |
|---|---|
| FastAPI backend: `/`, `/health`, `/version`, OpenAPI docs | Implemented |
| Environment-based configuration, structured JSON logging, error envelope | Implemented |
| Snapshot analytics repository with synthetic demo data (`/api/v1/analytics/...`) | Implemented (provisional schema) |
| Streamlit frontend: overview, backend status, navigation | Implemented |
| Docker images and Docker Compose stack | Written; not yet validated locally (see [deployment](docs/deployment.md)) |
| GitHub Actions CI (Ruff, pytest, Compose build) | Written; runs once the branch is pushed |
| Application discovery (AST), security analysis (Bandit), risk assessment | Planned |
| Databricks medallion pipelines and gold-layer analytics | Planned (project owner workstream) |
| LLM-assisted, evidence-grounded recommendations | Planned |
| Public deployment behind Caddy with HTTPS | Planned |

## Technology stack

- **Application:** Python 3.12, FastAPI, Pydantic / pydantic-settings, Uvicorn, Streamlit, httpx
- **Data platform (planned):** Databricks, Apache Spark / PySpark, Delta Lake, Unity Catalog, Databricks SQL
- **Analysis (planned):** Python AST, Bandit, pip-audit, SQLAlchemy Inspector
- **Quality:** pytest, Ruff
- **Infrastructure:** Docker, Docker Compose, GitHub Actions; Caddy and HTTPS planned for deployment

## Repository layout

```text
app/                 FastAPI backend
  api/               routes, dependencies, middleware, error handlers
  data/snapshots/    bundled synthetic analytics snapshot
  models/            Pydantic models
  repositories/      data access (analytics repository)
  services/          service interfaces (implementations planned)
  config.py          environment-based settings
  main.py            application factory
frontend/            Streamlit frontend and backend API client
tests/               unit and integration tests
docker/              Dockerfiles for backend and frontend
docs/                architecture, security, deployment, ADRs
compose.yaml         local Docker Compose stack
constraints.txt      pinned dependency versions
```

## Local installation (Windows, PowerShell)

Requires Python 3.12 (`py -0p` lists installed versions).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install --constraint constraints.txt -e ".[dev,frontend]"
Copy-Item .env.example .env   # optional; every setting has a default
```

On macOS/Linux use `python3.12 -m venv .venv` and `source .venv/bin/activate`.

> Always use the project virtual environment. On some machines `python` on the PATH
> points at an unrelated interpreter.

## Running the application

Start the backend (terminal 1):

```powershell
uvicorn app.main:create_app --factory --reload
```

- API root: <http://localhost:8000/>
- Health: <http://localhost:8000/health>
- Version: <http://localhost:8000/version>
- OpenAPI docs: <http://localhost:8000/docs> (ReDoc at `/redoc`)

Start the frontend (terminal 2):

```powershell
streamlit run frontend/streamlit_app.py
```

Open <http://localhost:8501>. If the backend is not running, the overview page
reports it as unavailable instead of failing.

## Running with Docker

```powershell
docker compose up --build
```

The backend is available on <http://127.0.0.1:8000> and the frontend on
<http://127.0.0.1:8501>. The frontend reaches the backend through Compose service
discovery (`http://backend:8000`). See [docs/deployment.md](docs/deployment.md).

## Tests and linting

```powershell
pytest
ruff check .
ruff format --check .
```

Tests need no Databricks or LLM credentials and no running services.

## Configuration

All settings are environment variables prefixed with `MODERNIZE_`, optionally loaded
from an untracked `.env` file. See [.env.example](.env.example).

## Documentation

- [Architecture](docs/architecture.md)
- [Security](docs/security.md)
- [Deployment](docs/deployment.md)
- [Architectural decision records](docs/adr/)

## Current limitations

- No analysis, assessment or recommendation features yet; their pages are labelled *Planned*.
- Analytics data is a small synthetic snapshot with a **provisional** schema, pending
  approval of the shared data contract (`docs/data-contract.md`).
- No authentication; the stack is intended for local use only.
- Docker images have not yet been built or run on the development machine.
