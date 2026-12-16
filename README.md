# ModernizeAI

Enterprise Application Modernization and Intelligence Platform.

ModernizeAI is a portfolio project that demonstrates how enterprise application
architecture, legacy-system discovery, static code analysis, cybersecurity
assessment, Databricks data engineering, business intelligence and generative AI
fit together. It analyzes **simulated** legacy applications, identifies security
and architectural risks, exports the results as contract-compliant datasets for
Databricks, and will generate evidence-grounded modernization recommendations for
human review.

This is an educational and professional demonstration project, not a production
enterprise system.

## Project status

**Day 2: data contract 1.0.0 and deterministic static analysis.**

| Area | Status |
|---|---|
| FastAPI backend: `/`, `/health`, `/version`, OpenAPI docs | Implemented |
| Configuration, structured JSON logging, error envelope | Implemented |
| Data contract 1.0.0: Pydantic models, JSON Schemas, synthetic fixtures ([contracts/](contracts/README.md)) | Implemented |
| Python AST analyzer (inventory and 4 rules) and Bandit security analyzer ([docs/analyzers.md](docs/analyzers.md)) | Implemented |
| Assessment of the bundled sample `APP-001`, contract JSON export (CLI) | Implemented |
| Assessment API: `POST /api/v1/assessments` for approved samples | Implemented (results not stored) |
| Snapshot analytics repository with synthetic demo data (`/api/v1/analytics/...`) | Implemented (provisional schema) |
| Streamlit frontend: overview, backend status, navigation | Implemented; analysis pages planned |
| Docker images and Compose stack | Built in CI; not run on the development machine |
| GitHub Actions CI (Ruff, pytest, contract check, Compose build) | Implemented |
| Databricks Bronze ingestion, Silver/Gold models | In progress (project owner workstream) |
| Operational storage, pip-audit, LLM recommendations, public deployment | Planned |

## Technology stack

- **Application:** Python 3.12, FastAPI, Pydantic / pydantic-settings, Uvicorn, Streamlit, httpx
- **Analysis:** Python `ast`, Bandit (pip-audit and SQLAlchemy Inspector planned)
- **Data platform:** Databricks, Apache Spark / PySpark, Delta Lake, Unity Catalog
- **Quality:** pytest, Ruff, jsonschema (test-only)
- **Infrastructure:** Docker, Docker Compose, GitHub Actions; Caddy and HTTPS planned

## Repository layout

```text
app/                    FastAPI backend
  analyzers/            source discovery, Python AST analyzer, Bandit analyzer
  api/                  routes, dependencies, middleware, error handlers
  assessments/          assessment CLI (python -m app.assessments)
  contracts/            contract tooling: schemas, fixtures, dataset validation (CLI)
  models/contract.py    data contract 1.0.0 Pydantic models
  repositories/         data access (analytics snapshot repository)
  services/             assessment orchestration, registry, export
contracts/              generated JSON Schemas and synthetic fixtures
samples/legacy_inventory/  bundled legacy sample analyzed as APP-001 (never executed)
frontend/               Streamlit frontend and backend API client
databricks/             Databricks notebooks (project owner)
tests/                  unit and integration tests; tests/fixtures holds labeled test inputs
docker/, compose.yaml   container images and local stack
docs/                   architecture, contract, analyzers, security, deployment, ADRs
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

## Assessing the bundled sample

```powershell
python -m app.assessments list                         # approved application IDs
python -m app.assessments run APP-001                  # assess and export to .\exports
python -m app.contracts validate exports\<assessment-id>\contract
```

The export directory `exports/<assessment-id>/` contains:

- `contract/applications.json`, `assessments.json` and `findings.json`: contract
  1.0.0 records for Databricks ingestion.
- `observations/`: non-contract inventory and run summary. Do not ingest these.

Exit codes: `0` COMPLETED, `1` FAILED (still exported), `2` not approved or
unavailable, `3` export conflict. `exports/` is ignored by Git.

## Contract artifacts

```powershell
python -m app.contracts generate   # regenerate contracts/schemas and contracts/fixtures
python -m app.contracts check      # verify committed artifacts are current (runs in CI)
```

See [contracts/README.md](contracts/README.md) for type mappings, serialization,
identifiers, integrity rules and synthetic-versus-real data.

## Running the application

Start the backend (terminal 1):

```powershell
uvicorn app.main:create_app --factory --reload
```

- API root: <http://localhost:8000/>, health `/health`, version `/version`
- OpenAPI docs: <http://localhost:8000/docs> (ReDoc at `/redoc`)
- Run an assessment: `POST /api/v1/assessments` with `{"application_id": "APP-001"}`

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
<http://127.0.0.1:8501>. See [docs/deployment.md](docs/deployment.md).

## Tests and linting

```powershell
pytest
ruff check .
ruff format --check .
python -m app.contracts check
```

Tests need no Databricks or LLM credentials and no running services. Bandit tests
run the real Bandit on the bundled sample and on a labeled insecure test fixture.

## Configuration

All settings are environment variables prefixed with `MODERNIZE_`, optionally loaded
from an untracked `.env` file. See [.env.example](.env.example).

## Documentation

- [Architecture](docs/architecture.md)
- [Data contract](docs/data-contract.md) and [contract artifacts](contracts/README.md)
- [Analyzers](docs/analyzers.md)
- [Security](docs/security.md)
- [Deployment](docs/deployment.md)
- [Architectural decision records](docs/adr/)

## Current limitations

- Only one application (`APP-001`) has real source code to analyze. `APP-002` to
  `APP-005` exist only in the synthetic fixtures.
- Analyzer rules are deliberately few. The UI/database coupling rule is a
  heuristic. Bandit reports **no** findings on the bundled sample.
- Assessments are not stored. The API returns results, and the CLI exports them to files.
- Frontend analysis pages are still placeholders.
- No authentication or rate limiting. The stack is intended for local use only.
