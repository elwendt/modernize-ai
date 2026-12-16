"""End-to-end CLI test: real analyzers on the bundled sample, exported and validated."""

from collections import Counter
from pathlib import Path

import pytest

from app.assessments.__main__ import main as assessments_cli
from app.config import Settings
from app.contracts.dataset import load_dataset
from app.models.contract import AssessmentStatus


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, environment="test")


def test_list_shows_approved_applications(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    assert assessments_cli(["list"], settings=settings) == 0
    assert capsys.readouterr().out.split() == ["APP-001"]


def test_run_assesses_bundled_sample_and_exports_valid_contract_files(
    settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = assessments_cli(
        ["run", "APP-001", "--output-dir", str(tmp_path)], settings=settings
    )

    assert exit_code == 0
    (export_dir,) = tmp_path.iterdir()
    dataset = load_dataset(export_dir / "contract")
    (assessment,) = dataset.assessments
    assert assessment.assessment_id == export_dir.name
    assert assessment.assessment_status is AssessmentStatus.COMPLETED
    assert [a.application_id for a in dataset.applications] == ["APP-001"]
    assert Counter(f.finding_type for f in dataset.findings) == {
        "AST-UI-DB-COUPLING": 6,
        "AST-UNUSED-IMPORT": 4,
        "AST-LONG-FUNCTION": 2,
        "AST-GLOBAL-STATEMENT": 1,
    }
    assert {f.source_file for f in dataset.findings} == {"inventory.py"}
    assert "status:           COMPLETED" in capsys.readouterr().out


def test_run_rejects_unapproved_application(
    settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        assessments_cli(["run", "APP-002", "--output-dir", str(tmp_path)], settings=settings) == 2
    )
    assert "not approved" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_run_reports_failed_assessment_with_exit_code_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    samples = tmp_path / "samples" / "legacy_inventory"
    samples.mkdir(parents=True)
    (samples / "broken.py").write_text("def broken(:\n", encoding="utf-8")
    settings = Settings(_env_file=None, samples_dir=tmp_path / "samples")
    output = tmp_path / "exports"

    exit_code = assessments_cli(["run", "APP-001", "--output-dir", str(output)], settings=settings)

    assert exit_code == 1
    (export_dir,) = output.iterdir()
    dataset = load_dataset(export_dir / "contract")
    assert dataset.assessments[0].assessment_status is AssessmentStatus.FAILED
    assert dataset.findings == []
    assert "syntax error" in capsys.readouterr().err
