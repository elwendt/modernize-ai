"""Assessment orchestration: resolve target, run analyzers, build contract records.

Outcome rules (approved 2026-12-16):
- Any discovery or analyzer error marks the assessment FAILED, and it carries
  **zero** findings. A partial result is never reported as COMPLETED.
- A run with no errors is COMPLETED, even with zero findings.

Identifiers:
- ``assessment_id = ASM-<UTC start yyyymmddThhmmssZ>-<8 random hex>``: unique per run.
- ``finding_id = FND-<16 hex>`` is a SHA-256 of the assessment ID, detection method,
  finding type, location and rule fingerprint. Re-exporting the same assessment
  reproduces the same IDs; a new assessment gets new ones.
"""

import hashlib
import logging
import secrets
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from app import __version__
from app.analyzers.bandit import BanditAnalyzer
from app.analyzers.base import (
    AnalysisTarget,
    Analyzer,
    AnalyzerError,
    AnalyzerFinding,
    AnalyzerResult,
)
from app.analyzers.python_ast import AstAnalyzerResult, ModuleInventory, PythonAstAnalyzer
from app.analyzers.sources import discover_python_files
from app.config import Settings
from app.contracts.dataset import ContractDataset, validate_integrity
from app.models.contract import Application, Assessment, AssessmentStatus, Finding
from app.services.registry import TargetRegistry

logger = logging.getLogger(__name__)

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def _random_token() -> str:
    return secrets.token_hex(4).upper()


@dataclass(frozen=True)
class AssessmentRun:
    """Everything produced by one assessment."""

    application: Application
    assessment: Assessment
    findings: tuple[Finding, ...]
    analyzer_results: tuple[AnalyzerResult, ...]
    errors: tuple[AnalyzerError, ...]
    inventory: tuple[ModuleInventory, ...]

    def to_dataset(self) -> ContractDataset:
        return ContractDataset(
            applications=[self.application],
            assessments=[self.assessment],
            findings=list(self.findings),
        )


def finding_id_for(assessment_id: str, finding: AnalyzerFinding, occurrence: int = 0) -> str:
    """Deterministic finding ID for a finding within an assessment."""
    key = "|".join(
        (
            assessment_id,
            finding.detection_method,
            finding.finding_type,
            finding.source_file or "",
            str(finding.line_number or ""),
            finding.fingerprint,
            str(occurrence),
        )
    )
    return "FND-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16].upper()


class AssessmentService:
    """Runs deterministic analyzers against an approved application sample."""

    def __init__(
        self,
        registry: TargetRegistry,
        analyzers: Sequence[Analyzer],
        clock: Clock = utc_now,
        token_factory: Callable[[], str] = _random_token,
    ) -> None:
        self._registry = registry
        self._analyzers = tuple(analyzers)
        self._clock = clock
        self._token_factory = token_factory

    def approved_application_ids(self) -> list[str]:
        return self._registry.approved_application_ids()

    def analyzer_version(self) -> str:
        """e.g. ``modernize-ai-0.1.0;ast-rules-1.0.0;bandit-1.9.4``."""
        return ";".join(
            [f"modernize-ai-{__version__}", *(analyzer.version() for analyzer in self._analyzers)]
        )

    def assess(self, application_id: str) -> AssessmentRun:
        """Assess an approved application.

        Raises NotFoundError for unapproved applications and DataSourceUnavailableError
        if the sample directory cannot be used. Analysis problems never raise; they
        produce a FAILED assessment.
        """
        target = self._registry.resolve(application_id)
        started = self._clock()
        assessment_id = f"ASM-{started:%Y%m%dT%H%M%SZ}-{self._token_factory()}"
        logger.info(
            "Assessment started",
            extra={"context": {"assessment_id": assessment_id, "application_id": application_id}},
        )

        discovery = discover_python_files(target.root)
        errors: list[AnalyzerError] = list(discovery.errors)
        results: list[AnalyzerResult] = []
        timed_findings: list[tuple[AnalyzerFinding, datetime]] = []
        if not discovery.errors:
            analysis_target = AnalysisTarget(root=target.root, files=discovery.files)
            for analyzer in self._analyzers:
                result = self._run_analyzer(analyzer, analysis_target)
                finished = self._clock()
                results.append(result)
                errors.extend(result.errors)
                timed_findings.extend((finding, finished) for finding in result.findings)

        status = AssessmentStatus.FAILED if errors else AssessmentStatus.COMPLETED
        assessment = Assessment(
            assessment_id=assessment_id,
            application_id=target.application.application_id,
            assessment_timestamp=started,
            analyzer_version=self.analyzer_version(),
            assessment_status=status,
        )
        findings = () if errors else self._contract_findings(assessment, timed_findings)
        run = AssessmentRun(
            application=target.application,
            assessment=assessment,
            findings=findings,
            analyzer_results=tuple(results),
            errors=tuple(errors),
            inventory=tuple(
                module
                for result in results
                if isinstance(result, AstAnalyzerResult)
                for module in result.inventory
            ),
        )
        validate_integrity(run.to_dataset())

        for error in errors:
            logger.warning(
                "Analysis error",
                extra={
                    "context": {
                        "assessment_id": assessment_id,
                        "analyzer": error.analyzer,
                        "source_file": error.source_file,
                        "error": error.message,
                    }
                },
            )
        logger.info(
            "Assessment finished",
            extra={
                "context": {
                    "assessment_id": assessment_id,
                    "status": status.value,
                    "findings": len(findings),
                    "errors": len(errors),
                    "files": len(discovery.files),
                }
            },
        )
        return run

    @staticmethod
    def _run_analyzer(analyzer: Analyzer, target: AnalysisTarget) -> AnalyzerResult:
        try:
            return analyzer.analyze(target)
        except Exception:  # an analyzer bug must fail the assessment, not crash it
            logger.exception("Analyzer raised", extra={"context": {"analyzer": analyzer.name}})
            return AnalyzerResult(
                analyzer=analyzer.name,
                version=analyzer.version(),
                errors=(AnalyzerError(analyzer.name, "analyzer raised an unexpected error"),),
            )

    @staticmethod
    def _contract_findings(
        assessment: Assessment, timed_findings: list[tuple[AnalyzerFinding, datetime]]
    ) -> tuple[Finding, ...]:
        seen: Counter[str] = Counter()
        findings = []
        for finding, detected_at in timed_findings:
            base_id = finding_id_for(assessment.assessment_id, finding)
            occurrence = seen[base_id]
            seen[base_id] += 1
            findings.append(
                Finding(
                    finding_id=(
                        base_id
                        if occurrence == 0
                        else finding_id_for(assessment.assessment_id, finding, occurrence)
                    ),
                    assessment_id=assessment.assessment_id,
                    application_id=assessment.application_id,
                    category=finding.category,
                    finding_type=finding.finding_type,
                    severity=finding.severity,
                    confidence=finding.confidence,
                    source_file=finding.source_file,
                    line_number=finding.line_number,
                    description=finding.description,
                    detection_method=finding.detection_method,
                    detected_at=detected_at,
                )
            )
        return tuple(findings)


def build_assessment_service(settings: Settings) -> AssessmentService:
    """Wire the production analyzers to the approved-sample registry."""
    return AssessmentService(
        registry=TargetRegistry(settings.samples_dir),
        analyzers=[PythonAstAnalyzer(), BanditAnalyzer(settings.bandit_timeout_seconds)],
    )
