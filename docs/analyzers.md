# Analyzers

Status as of Day 2. ModernizeAI's deterministic analysis establishes the facts that
later stages, including Databricks analytics and future LLM explanations, build on.
Analyzers **never import or execute** the code they analyze.

## Pipeline

```text
application_id ─▶ TargetRegistry ─▶ source discovery ─▶ PythonAstAnalyzer ─┐
 (approved only)   (fixed sample dir)  (vetted .py files)  BanditAnalyzer ────┴▶ AssessmentService ─▶ contract records ─▶ export / API
```

1. **Target registry** (`app/services/registry.py`) maps approved application IDs to
   fixed sample subdirectories. Only `APP-001` → `samples/legacy_inventory/` is
   approved. Callers never supply paths.
2. **Source discovery** (`app/analyzers/sources.py`) lists `*.py` files under that
   root, with these restrictions:
   - Symlinked directories and files are rejected.
   - Every file must resolve inside the root.
   - Hidden and `__pycache__`/virtualenv directories are skipped.
   - Limits: at most 200 files, each at most 1 MiB.
   - A rejected entry is an error, so the assessment fails.
3. **Analyzers** receive the vetted file list (`AnalysisTarget`) and return findings
   and errors (`AnalyzerResult`).
4. **Assessment service** (`app/services/assessment.py`) assigns IDs and timestamps,
   applies the outcome rules and validates integrity.

## Outcome rules

| Situation | `assessment_status` | Findings exported |
|---|---|---|
| All analyzers succeeded, with findings | `COMPLETED` | all |
| All analyzers succeeded, no findings | `COMPLETED` | none (valid result) |
| Any discovery error, analyzer error or analyzer exception | `FAILED` | **none** |

A partial result is never reported as `COMPLETED`. The contract has no "partial"
status, so the approved rule is to fail the whole assessment. The errors are kept in
`observations/run_summary.json` and the logs. They are not contract fields.

## Python AST analyzer

`app/analyzers/python_ast.py`, detection method `AST_RULE`, version `ast-rules-1.0.0`.

**Inventory (observations, not findings):** module line counts, imports (module,
imported name, bound name, line), classes (name, lines, bases, methods), and
functions (qualified name, lines, length, parameters, method/async flags). The
inventory is exported to `observations/inventory.json` and is not a contract record.

### Rules

| `finding_type` | Category | Severity | Confidence | Rule |
|---|---|---|---|---|
| `AST-LONG-FUNCTION` | MAINTAINABILITY | LOW (51–100 lines), MEDIUM (> 100) | HIGH | A function's span (`def` line to last line) exceeds 50 lines |
| `AST-UNUSED-IMPORT` | MAINTAINABILITY | INFO | MEDIUM | A module-level import binding is never read in the module (scope-aware) |
| `AST-GLOBAL-STATEMENT` | ARCHITECTURE | LOW | HIGH | A function rebinds module variables through `global` |
| `AST-UI-DB-COUPLING` | ARCHITECTURE | MEDIUM | MEDIUM | One function reads names imported from a UI toolkit **and** from a database API |

UI toolkits: `tkinter`, `PyQt5/6`, `PySide2/6`, `wx`, `kivy`. Database APIs:
`sqlite3`, `pyodbc`, `psycopg`/`psycopg2`, `pymysql`, `mysql`, `pymssql`,
`sqlalchemy`, `cx_Oracle`, `oracledb`.

### Limitations and false positives

- **Long function:** physical span counts blank lines, comments and docstrings.
  Length alone does not prove poor design.
- **Unused import:**
  - Python scoping is modelled for functions, lambdas, classes and comprehensions,
    so a local variable with the same name does not count as a use.
  - Not detected as uses: names used only in string annotations, in
    `eval`/`exec`/`getattr` strings, or re-exported implicitly. Hence MEDIUM confidence.
  - `__init__.py` files, `__all__` entries and `__future__` imports are exempt.
- **UI/DB coupling:** this is a **heuristic indicator**, not proof of a defect. It
  reports usage of the imported modules only: database access through objects
  passed in as parameters is not seen, and wrapper modules hide the coupling.
- No type inference, data-flow or cross-module analysis.

## Bandit analyzer

`app/analyzers/bandit.py`, detection method `BANDIT`, version `bandit-<version>`
(Bandit 1.9.4 pinned).

### Invocation

```text
<python> -m bandit --format json --output <temp file> --quiet --exit-zero <vetted relative files…>
```

- Arguments are passed as a list and no shell is used.
- The working directory is the sample root, and the default timeout is 60 s
  (`MODERNIZE_BANDIT_TIMEOUT_SECONDS`).
- Bandit parses the code into an AST and does not execute it. A test checks this.

### Failure handling

- **Exit status:** `--exit-zero` makes Bandit exit 0 even when it finds issues, so
  any non-zero exit means it failed to run.
- **Timeout, missing report or startup error:** each is a failure.
- **Report validation:** the JSON report is checked with Pydantic. Malformed or
  unexpectedly structured JSON is a failure.
- **Bandit's own `errors` array** (for example a file it could not parse) is a failure.

### Mapping to the contract

| Bandit | Contract |
|---|---|
| (all) | `category = SECURITY`, `detection_method = BANDIT` |
| `test_id` (e.g. `B608`) | `finding_type = BANDIT-B608` |
| `issue_severity` HIGH/MEDIUM/LOW/UNDEFINED | `severity` HIGH/MEDIUM/LOW/INFO |
| `issue_confidence` HIGH/MEDIUM/LOW/UNDEFINED | `confidence` HIGH/MEDIUM/LOW/LOW |
| `filename`, `line_number` | `source_file` (relative POSIX path), `line_number` |
| `issue_text`, `test_name`, `issue_cwe.id` | `description`, e.g. `… (Bandit B608 hardcoded_sql_expressions, CWE-89)` |

For the hardcoded-password checks (B105–B107), Bandit quotes the suspected secret,
so ModernizeAI **replaces the issue text** to keep credentials out of exports, logs
and Databricks.

Bandit findings indicate *possible* vulnerabilities. Bandit's confidence is
preserved and nothing is labelled a proven vulnerability.

## Evidence and provenance

Each finding is traceable through contract fields only:

- `source_file` and `line_number` give the location, relative to the sample root.
- `finding_type` gives the rule.
- `detection_method` gives the analyzer.
- The assessment's `analyzer_version` gives the exact versions, e.g.
  `modernize-ai-0.1.0;ast-rules-1.0.0;bandit-1.9.4`.
- `detected_at` is when the analyzer finished.

Finding IDs are deterministic hashes of the assessment ID, detection method, finding
type, location and rule fingerprint. Synthetic fixtures use
`detection_method = SYNTHETIC` and are never mixed with analyzer output.

## Results on the bundled sample (APP-001)

Run on 2026-12-16: `python -m app.assessments run APP-001` produced status
`COMPLETED` with 13 findings (AST 13, Bandit 0).

| Finding type | Count | Details |
|---|---|---|
| AST-UI-DB-COUPLING | 6 | `search_product`, `insert_data`, `update_product`, `delete_product`, `display_products`, `display_inventory_value` |
| AST-UNUSED-IMPORT | 4 | `Delete` (ast), `product` (itertools), `name` (os), `M` (re) |
| AST-LONG-FUNCTION | 2 | `create_widget` (106 lines, MEDIUM), `update_product` (61 lines, LOW) |
| AST-GLOBAL-STATEMENT | 1 | `create_widget` rebinds `main_window` |

Bandit reports no issues because the sample uses parameterized SQL and no dangerous
calls. This is a genuine zero-finding result. Known Bandit findings are covered by
the labeled test fixture `tests/fixtures/bandit_known_issues/`, which reports B404,
B105, B602, B608, B324 and B307. The original sample is never weakened.
