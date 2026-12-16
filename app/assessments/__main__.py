"""Run an assessment of an approved bundled sample and export the results.

    python -m app.assessments list
    python -m app.assessments run APP-001 [--output-dir exports]

Exit codes: 0 COMPLETED, 1 FAILED (the FAILED assessment is still exported),
2 usage error or application not approved/available, 3 export conflict.
"""

import argparse
import sys
from pathlib import Path

from app.config import Settings, get_settings
from app.errors import DataSourceUnavailableError, NotFoundError
from app.logging_config import configure_logging
from app.models.contract import AssessmentStatus
from app.services.assessment import build_assessment_service
from app.services.export import ExportConflictError, export_assessment

DEFAULT_OUTPUT_DIR = Path("exports")


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.assessments", description="Assess approved bundled samples."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List application IDs approved for assessment.")
    run_parser = commands.add_parser("run", help="Assess one application and export results.")
    run_parser.add_argument("application_id", help="Approved application ID, e.g. APP-001.")
    run_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Export root (default: ./exports, ignored by Git).",
    )
    args = parser.parse_args(argv)

    settings = settings or get_settings()
    configure_logging("WARNING", "text")
    service = build_assessment_service(settings)

    if args.command == "list":
        for application_id in service.approved_application_ids():
            print(application_id)
        return 0

    try:
        run = service.assess(args.application_id)
    except (NotFoundError, DataSourceUnavailableError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        exported = export_assessment(run, args.output_dir)
    except ExportConflictError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3

    assessment = run.assessment
    print(f"assessment_id:    {assessment.assessment_id}")
    print(f"application_id:   {assessment.application_id}")
    print(f"status:           {assessment.assessment_status.value}")
    print(f"analyzer_version: {assessment.analyzer_version}")
    print(f"findings:         {len(run.findings)}")
    for result in run.analyzer_results:
        state = "ok" if result.succeeded else "FAILED"
        print(f"  {result.analyzer:<8} {state:<6} {len(result.findings)} finding(s)")
    for error in run.errors:
        location = f" [{error.source_file}]" if error.source_file else ""
        print(f"  error: {error.analyzer}: {error.message}{location}", file=sys.stderr)
    print(f"contract export:  {exported.contract_dir}")
    print(f"observations:     {exported.observations_dir}")
    return 0 if assessment.assessment_status is AssessmentStatus.COMPLETED else 1


if __name__ == "__main__":
    raise SystemExit(main())
