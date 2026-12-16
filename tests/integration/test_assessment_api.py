"""Assessment API tests."""

from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from app.analyzers.base import AnalyzerError
from app.api.dependencies import get_assessment_runner
from app.config import Settings
from app.contracts.portfolio import APPLICATIONS_BY_ID
from app.main import create_app
from app.models.contract import Assessment, AssessmentStatus, Finding
from app.services.assessment import AssessmentRun

SettingsFactory = Callable[..., Settings]


def test_targets_lists_approved_applications(client: TestClient) -> None:
    response = client.get("/api/v1/assessments/targets")

    assert response.status_code == 200
    assert response.json() == {"application_ids": ["APP-001"]}


def test_run_assessment_returns_contract_records(client: TestClient) -> None:
    response = client.post("/api/v1/assessments", json={"application_id": "APP-001"})

    assert response.status_code == 200
    body = response.json()
    assert body["application"]["application_id"] == "APP-001"
    assert body["assessment"]["assessment_status"] == "COMPLETED"
    assert body["assessment"]["assessment_timestamp"].endswith("Z")
    assert len(body["findings"]) == 13
    for record in body["findings"]:
        Finding.model_validate(record)
    Assessment.model_validate(body["assessment"])


def test_unapproved_application_returns_404(client: TestClient) -> None:
    response = client.post("/api/v1/assessments", json={"application_id": "APP-002"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_invalid_requests_return_422(client: TestClient) -> None:
    for body in (
        {"application_id": "../samples"},
        {"application_id": "app-001"},
        {"application_id": "APP-001", "path": "C:/Windows"},
        {},
    ):
        response = client.post("/api/v1/assessments", json=body)
        assert response.status_code == 422, body
        assert response.json()["error"]["code"] == "validation_error"


def test_missing_samples_directory_returns_503(
    make_settings: SettingsFactory, tmp_path: Path
) -> None:
    app = create_app(make_settings(samples_dir=tmp_path / "missing"))

    with TestClient(app) as client:
        response = client.post("/api/v1/assessments", json={"application_id": "APP-001"})

    assert response.status_code == 503
    assert str(tmp_path) not in response.text


def test_failed_assessment_returns_200_with_failed_status(client: TestClient) -> None:
    class FailingRunner:
        def approved_application_ids(self) -> list[str]:
            return ["APP-001"]

        def assess(self, application_id: str) -> AssessmentRun:
            from datetime import UTC, datetime

            error = AnalyzerError("bandit", "timed out")
            return AssessmentRun(
                application=APPLICATIONS_BY_ID[application_id],
                assessment=Assessment(
                    assessment_id="ASM-20261216T143000Z-ABCD1234",
                    application_id=application_id,
                    assessment_timestamp=datetime(2026, 12, 16, 14, 30, tzinfo=UTC),
                    analyzer_version="modernize-ai-0.1.0",
                    assessment_status=AssessmentStatus.FAILED,
                ),
                findings=(),
                analyzer_results=(),
                errors=(error,),
                inventory=(),
            )

    client.app.dependency_overrides[get_assessment_runner] = FailingRunner

    response = client.post("/api/v1/assessments", json={"application_id": "APP-001"})

    assert response.status_code == 200
    assert response.json()["assessment"]["assessment_status"] == "FAILED"
    assert response.json()["findings"] == []


def test_openapi_documents_assessment_endpoint(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert set(paths["/api/v1/assessments"]["post"]["responses"]) >= {"200", "404", "422", "503"}
    assert "/api/v1/assessments/targets" in paths
