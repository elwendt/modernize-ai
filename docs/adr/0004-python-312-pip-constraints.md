# ADR-0004: Python 3.12 baseline with pip and a constraints file

- **Status:** Proposed
- **Date:** 2026-12-14

## Context

The approved stack specifies Python 3.12. The development machine originally had
only Python 3.14 (python.org) and an unrelated ArcGIS Pro Python 3.13 on the PATH.
Builds must be reproducible across Windows development, Linux CI and Linux containers.

## Decision

- Install Python 3.12 for the current user (via `winget`, 3.12.10) and develop in a
  project virtual environment (`.venv`, untracked).
- Declare `requires-python = ">=3.12,<3.13"`. CI and both Docker images use 3.12.
- Declare dependencies in `pyproject.toml` (setuptools build backend) with optional
  extras `frontend` and `dev`. The version is declared once, as
  `project.version` in `pyproject.toml`. `app.__version__` reads it from the installed
  package metadata, so the frontend image can build the project without the backend source.
- Pin resolved versions in `constraints.txt` (from `pip freeze`) and apply them in CI
  and Docker with `pip install --constraint constraints.txt`.

## Alternatives considered

- **Develop on Python 3.14:** available immediately, but differs from CI and
  production and deviates from the approved stack.
- **Poetry / uv / pip-tools lock files:** stronger cross-platform locking, but they
  add a new tool to the approved stack. This can be revisited with owner approval.
- **requirements.txt only:** duplicates the dependency declaration and does not
  support extras cleanly.

## Consequences

- Same interpreter minor version everywhere, and installs are pinned for reproducibility.
- `constraints.txt` is generated on Windows, so Linux-only transitive packages are
  not pinned. It must be regenerated whenever dependencies change.
- Developers must use the virtual environment explicitly, because `python` on the
  PATH may be an unrelated interpreter.
