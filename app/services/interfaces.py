"""Service interfaces for upcoming functionality.

These protocols fix the *responsibilities* and boundaries of each service so that
the API layer can depend on abstractions (dependency inversion). Their payload
types are PROVISIONAL: they use plain mappings until the application, assessment
and finding models are defined from the approved ``docs/data-contract.md``.

No implementations exist yet; they arrive with the static-analysis (Day 2+) and
LLM-integration work.
"""

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

# Placeholder alias until the data contract defines concrete models.
Record = Mapping[str, Any]


class ApplicationAnalysisService(Protocol):
    """Deterministic static analysis of a registered sample application.

    Must never execute analyzed source code.
    """

    def analyze(self, application_id: str) -> Record:
        """Run deterministic analysis and return factual findings with evidence."""
        ...


class AssessmentService(Protocol):
    """Builds risk assessments from deterministic analysis results."""

    def assess(self, application_id: str) -> Record:
        """Return an assessment for a previously analyzed application."""
        ...


class RecommendationService(Protocol):
    """Explains verified findings using an LLM.

    Implementations must ground every recommendation in supplied evidence, must not
    invent findings, and must degrade gracefully when the LLM is unavailable.
    """

    def is_available(self) -> bool:
        """Return whether the underlying LLM provider can currently be used."""
        ...

    def recommend(self, findings: Sequence[Record]) -> Sequence[Record]:
        """Return evidence-referenced recommendations for human review."""
        ...
