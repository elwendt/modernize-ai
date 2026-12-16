# ADR-0007: Deterministic static analysis of approved samples

- **Status:** Proposed
- **Date:** 2026-12-16

## Context

ModernizeAI must establish factual findings about legacy applications without
executing their code. It must not accept arbitrary uploads during the MVP. Results
must map to contract 1.0.0, and analyzer failures must be distinguishable from
"no findings".

## Decision

- **Targets:** a registry maps approved application IDs to fixed subdirectories of
  `samples/`. Callers pass only an application ID. Discovery rejects symlinks and
  escapes and bounds the file count and size.
- **Python AST analyzer** (`ast.parse` only):
  - It records inventory observations that are not exported as findings.
  - It applies four documented rules: long function, scope-aware unused import,
    `global` statement, and the heuristic UI/database coupling.
- **Bandit** runs as a subprocess:
  - `python -m bandit` with an argument list, no shell, the vetted file list,
    `--exit-zero` and a timeout.
  - JSON output is validated with Pydantic. Bandit's file errors and malformed output
    are failures.
  - Hardcoded-password issue text is redacted.
- **Analyzer interface:** each analyzer returns findings and errors through a common
  `Analyzer` protocol. The `AssessmentService` treats any error or exception as a
  FAILED assessment.
- **Interfaces:** a CLI exports files (`python -m app.assessments run`), and a
  synchronous API endpoint returns contract records. Nothing is persisted yet.

## Alternatives considered

- **Bandit as a library** (`bandit.core.manager`): this avoids a subprocess but
  relies on Bandit's internal API, shares process state, and makes timeouts harder.
- **Running the sample or importing it for introspection:** this violates the
  no-execution requirement.
- **Third-party linters** (pylint, radon) for the rules: these would be new
  dependencies needing approval. Four focused rules suffice for the MVP.
- **Background job queue for the API:** unnecessary at the current scale. Synchronous
  execution with a bounded timeout is enough locally.

## Consequences

- Findings are reproducible, traceable to rule, location and analyzer version, and
  safe to ingest.
- Heuristic rules carry MEDIUM confidence and documented false-positive limitations.
- The bundled sample yields 13 AST findings and 0 Bandit findings. Bandit's mapping is
  tested against a separate labeled insecure fixture.
- Adding a sample means adding a registry entry and a sanitized directory, with no
  code changes to the analyzers.
- An exposed API would need authentication and rate limiting before analysis can be
  triggered remotely.
