"""Export an assessment run to disk.

Layout (one directory per assessment)::

    <output_root>/<assessment_id>/
        contract/applications.json    } contract 1.0.0 records: the only files
        contract/assessments.json     } to ingest into Databricks
        contract/findings.json        }
        observations/inventory.json      non-contract AST inventory (do not ingest)
        observations/run_summary.json    non-contract analyzer outcome and errors

Contract files are integrity-checked before writing. Re-exporting the same run
writes identical content. An existing export with *different* content is never
overwritten.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from app.contracts.dataset import DATASET_FILES, dump_records, validate_integrity, write_dataset
from app.models.contract import CONTRACT_VERSION
from app.services.assessment import AssessmentRun


class ExportConflictError(Exception):
    """An export for this assessment already exists with different content."""


@dataclass(frozen=True)
class ExportResult:
    directory: Path
    contract_dir: Path
    observations_dir: Path


def _run_summary(run: AssessmentRun) -> dict:
    return {
        "note": "Non-contract run summary. Do not ingest.",
        "contract_version": CONTRACT_VERSION,
        "assessment_id": run.assessment.assessment_id,
        "application_id": run.application.application_id,
        "assessment_status": run.assessment.assessment_status.value,
        "analyzer_version": run.assessment.analyzer_version,
        "finding_count": len(run.findings),
        "analyzers": [
            {
                "analyzer": result.analyzer,
                "version": result.version,
                "succeeded": result.succeeded,
                "finding_count": len(result.findings),
            }
            for result in run.analyzer_results
        ],
        "errors": [asdict(error) for error in run.errors],
    }


def _json(payload: object) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def export_assessment(run: AssessmentRun, output_root: Path) -> ExportResult:
    """Write the run's contract dataset and observations under ``output_root``."""
    dataset = run.to_dataset()
    validate_integrity(dataset)

    directory = output_root / run.assessment.assessment_id
    contract_dir = directory / "contract"
    observations_dir = directory / "observations"

    expected = {
        DATASET_FILES["applications"]: dump_records(dataset.applications),
        DATASET_FILES["assessments"]: dump_records(dataset.assessments),
        DATASET_FILES["findings"]: dump_records(dataset.findings),
    }
    if contract_dir.exists():
        for name, text in expected.items():
            path = contract_dir / name
            existing = path.read_text(encoding="utf-8") if path.is_file() else None
            if existing is not None and existing.replace("\r\n", "\n") != text:
                raise ExportConflictError(
                    f"{path} already exists with different content; refusing to overwrite."
                )

    write_dataset(dataset, contract_dir)
    observations_dir.mkdir(parents=True, exist_ok=True)
    (observations_dir / "inventory.json").write_text(
        _json(
            {
                "note": "Non-contract AST inventory observations. Do not ingest.",
                "assessment_id": run.assessment.assessment_id,
                "modules": [asdict(module) for module in run.inventory],
            }
        ),
        encoding="utf-8",
        newline="\n",
    )
    (observations_dir / "run_summary.json").write_text(
        _json(_run_summary(run)), encoding="utf-8", newline="\n"
    )
    return ExportResult(
        directory=directory, contract_dir=contract_dir, observations_dir=observations_dir
    )
