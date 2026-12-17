"""Assessment endpoints: run deterministic analysis on approved bundled samples.

Only registered application IDs are accepted. There are no paths, uploads or
repository URLs. Each request runs the analyzers synchronously (Bandit is
time-limited) and returns contract records. Results are not stored; use the CLI
(``python -m app.assessments run``) to export files for Databricks.
"""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import AssessmentRunnerDep
from app.models.contract import Application, ApplicationId, Assessment, Finding
from app.models.errors import ErrorResponse

router = APIRouter(prefix="/assessments", tags=["assessments"])


class AssessmentRequest(BaseModel):
    """Request body for running an assessment."""

    model_config = ConfigDict(extra="forbid")

    application_id: ApplicationId = Field(description="Approved application ID, e.g. APP-001.")


class AssessmentResponse(BaseModel):
    """Contract 1.0.0 records produced by one assessment."""

    application: Application
    assessment: Assessment
    findings: list[Finding]


class ApprovedTargets(BaseModel):
    application_ids: list[str]


@router.get(
    "/targets", response_model=ApprovedTargets, summary="Applications approved for assessment"
)
def list_targets(runner: AssessmentRunnerDep) -> ApprovedTargets:
    return ApprovedTargets(application_ids=runner.approved_application_ids())


@router.post(
    "",
    response_model=AssessmentResponse,
    summary="Run an assessment of an approved sample",
    description=(
        "Runs AST and Bandit analysis on the bundled sample registered for the application. "
        "Returns HTTP 200 with assessment_status COMPLETED (possibly with zero findings) or "
        "FAILED (analysis error; zero findings)."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Application not approved for assessment"},
        422: {"model": ErrorResponse, "description": "Invalid request body"},
        503: {"model": ErrorResponse, "description": "Sample directory unavailable"},
    },
)
def run_assessment(request: AssessmentRequest, runner: AssessmentRunnerDep) -> AssessmentResponse:
    run = runner.assess(request.application_id)
    return AssessmentResponse(
        application=run.application, assessment=run.assessment, findings=list(run.findings)
    )
