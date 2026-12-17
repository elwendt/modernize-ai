"""Tests for the Bandit analyzer: normalization, redaction and failure handling."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from app.analyzers import bandit as bandit_module
from app.analyzers.bandit import BanditAnalyzer
from app.analyzers.base import AnalysisTarget
from app.analyzers.sources import discover_python_files
from app.models.contract import Confidence, FindingCategory, Severity

REPO_ROOT = Path(__file__).resolve().parents[2]
KNOWN_ISSUES_ROOT = REPO_ROOT / "tests" / "fixtures" / "bandit_known_issues"
SAMPLE_ROOT = REPO_ROOT / "samples" / "legacy_inventory"


def _issue(**overrides: Any) -> dict[str, Any]:
    issue = {
        "filename": ".\\pkg\\module.py",
        "line_number": 7,
        "test_id": "B608",
        "test_name": "hardcoded_sql_expressions",
        "issue_text": "Possible SQL injection vector.",
        "issue_severity": "MEDIUM",
        "issue_confidence": "LOW",
        "issue_cwe": {"id": 89, "link": "https://cwe.mitre.org/data/definitions/89.html"},
        "col_offset": 4,
    }
    return issue | overrides


def _report(results: list[dict[str, Any]] | None = None, errors: list | None = None) -> str:
    return json.dumps({"errors": errors or [], "results": results or [], "metrics": {}})


def _target(root: Path) -> AnalysisTarget:
    return AnalysisTarget(root=root.resolve(), files=discover_python_files(root).files)


# ----------------------------------------------------------------- report normalization
def test_issue_is_mapped_to_contract_fields(tmp_path: Path) -> None:
    result = BanditAnalyzer().parse_report(_report([_issue()]), tmp_path)

    assert result.succeeded
    (finding,) = result.findings
    assert finding.category is FindingCategory.SECURITY
    assert finding.finding_type == "BANDIT-B608"
    assert finding.severity is Severity.MEDIUM
    assert finding.confidence is Confidence.LOW
    assert finding.source_file == "pkg/module.py"
    assert finding.line_number == 7
    assert finding.detection_method == "BANDIT"
    assert finding.description == (
        "Possible SQL injection vector. (Bandit B608 hardcoded_sql_expressions, CWE-89)"
    )


@pytest.mark.parametrize(
    ("severity", "confidence", "expected_severity", "expected_confidence"),
    [
        ("HIGH", "HIGH", Severity.HIGH, Confidence.HIGH),
        ("LOW", "MEDIUM", Severity.LOW, Confidence.MEDIUM),
        ("UNDEFINED", "UNDEFINED", Severity.INFO, Confidence.LOW),
    ],
)
def test_severity_and_confidence_mapping(
    tmp_path: Path,
    severity: str,
    confidence: str,
    expected_severity: Severity,
    expected_confidence: Confidence,
) -> None:
    result = BanditAnalyzer().parse_report(
        _report([_issue(issue_severity=severity, issue_confidence=confidence)]), tmp_path
    )

    assert result.findings[0].severity is expected_severity
    assert result.findings[0].confidence is expected_confidence


@pytest.mark.parametrize("test_id", ["B105", "B106", "B107"])
def test_hardcoded_password_text_is_redacted(tmp_path: Path, test_id: str) -> None:
    issue = _issue(test_id=test_id, issue_text="Possible hardcoded password: 'hunter2'")

    result = BanditAnalyzer().parse_report(_report([issue]), tmp_path)

    assert "hunter2" not in result.findings[0].description
    assert "redacted" in result.findings[0].description


def test_absolute_filenames_inside_root_are_made_relative(tmp_path: Path) -> None:
    issue = _issue(filename=str(tmp_path / "a" / "b.py"))

    result = BanditAnalyzer().parse_report(_report([issue]), tmp_path)

    assert result.findings[0].source_file == "a/b.py"


def test_result_outside_root_is_an_error(tmp_path: Path) -> None:
    result = BanditAnalyzer().parse_report(_report([_issue(filename="../escape.py")]), tmp_path)

    assert not result.succeeded
    assert result.findings == ()


def test_bandit_file_errors_fail_the_analysis(tmp_path: Path) -> None:
    errors = [{"filename": ".\\broken.py", "reason": "syntax error while parsing AST from file"}]

    result = BanditAnalyzer().parse_report(_report(errors=errors), tmp_path)

    assert not result.succeeded
    assert result.errors[0].source_file == "broken.py"
    assert "syntax error" in result.errors[0].message


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("{not json", "malformed JSON"),
        ('{"results": []}', "unexpected structure"),
        (_report([_issue(test_id="X1")]), "unexpected structure"),
        (_report([_issue(line_number=0)]), "unexpected structure"),
    ],
)
def test_malformed_reports_fail_the_analysis(tmp_path: Path, raw: str, message: str) -> None:
    result = BanditAnalyzer().parse_report(raw, tmp_path)

    assert not result.succeeded
    assert message in result.errors[0].message


# ----------------------------------------------------------------- subprocess handling
def test_command_uses_argument_list_without_shell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    calls: list[dict[str, Any]] = []

    def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
        calls.append({"command": command, **kwargs})
        report = Path(command[command.index("--output") + 1])
        report.write_text(_report(), encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(bandit_module.subprocess, "run", fake_run)

    result = BanditAnalyzer(timeout_seconds=7).analyze(_target(tmp_path))

    assert result.succeeded
    (call,) = calls
    assert isinstance(call["command"], list)
    assert "shell" not in call
    assert call["timeout"] == 7
    assert call["cwd"] == tmp_path.resolve()
    assert call["command"][1:3] == ["-m", "bandit"]
    assert "--exit-zero" in call["command"]
    assert call["command"][-1] == "m.py"


def test_nonzero_exit_is_an_execution_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(
        bandit_module.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 2, "", "usage error"),
    )

    result = BanditAnalyzer().analyze(_target(tmp_path))

    assert not result.succeeded
    assert "exited with status 2: usage error" in result.errors[0].message


def test_timeout_is_an_execution_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")

    def timeout(command: list[str], **kwargs: Any) -> None:
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(bandit_module.subprocess, "run", timeout)

    result = BanditAnalyzer(timeout_seconds=5).analyze(_target(tmp_path))

    assert not result.succeeded
    assert "timed out after 5 seconds" in result.errors[0].message


def test_missing_report_is_an_execution_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(
        bandit_module.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 0, "", ""),
    )

    result = BanditAnalyzer().analyze(_target(tmp_path))

    assert "did not produce a JSON report" in result.errors[0].message


def test_empty_target_does_not_run_bandit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("bandit should not run")

    monkeypatch.setattr(bandit_module.subprocess, "run", fail)

    result = BanditAnalyzer().analyze(AnalysisTarget(root=tmp_path, files=()))

    assert result.succeeded
    assert result.findings == ()


# ----------------------------------------------------------------- real Bandit runs
def test_real_bandit_reports_known_issues_in_labeled_fixture() -> None:
    result = BanditAnalyzer().analyze(_target(KNOWN_ISSUES_ROOT))

    assert result.succeeded
    assert [(f.finding_type, f.line_number) for f in result.findings] == [
        ("BANDIT-B404", 10),
        ("BANDIT-B105", 13),
        ("BANDIT-B602", 18),
        ("BANDIT-B608", 23),
        ("BANDIT-B324", 29),
        ("BANDIT-B307", 34),
    ]
    assert all(f.source_file == "insecure_examples.py" for f in result.findings)
    assert not any("fictional-placeholder-password" in f.description for f in result.findings)


def test_real_bandit_finds_nothing_in_bundled_sample() -> None:
    result = BanditAnalyzer().analyze(_target(SAMPLE_ROOT))

    assert result.succeeded
    assert result.findings == ()


def test_real_bandit_reports_syntax_errors(tmp_path: Path) -> None:
    (tmp_path / "broken.py").write_text("def broken(:\n    pass\n", encoding="utf-8")

    result = BanditAnalyzer().analyze(_target(tmp_path))

    assert not result.succeeded
    assert result.errors[0].source_file == "broken.py"


def test_real_bandit_does_not_execute_code(tmp_path: Path) -> None:
    marker = tmp_path / "executed.txt"
    (tmp_path / "payload.py").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n", encoding="utf-8"
    )

    BanditAnalyzer().analyze(_target(tmp_path))

    assert not marker.exists()
