"""Service interfaces.

The API layer depends on these protocols (dependency inversion), not on concrete
classes. Analyzer-level interfaces live in :mod:`app.analyzers.base`
(``Analyzer``); the concrete assessment service is
:class:`app.services.assessment.AssessmentService`.
"""

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from app.models.contract import Finding
from app.services.assessment import AssessmentRun


class AssessmentRunner(Protocol):
    """Runs deterministic analysis for an approved application."""

    def approved_application_ids(self) -> list[str]:
        """Return the application IDs that may be assessed."""
        ...

    def assess(self, application_id: str) -> AssessmentRun:
        """Assess an approved application; analysis failures yield a FAILED run."""
        ...


class RecommendationService(Protocol):
    """Explains verified findings using an LLM (planned; no implementation yet).

    Implementations must ground every recommendation in the supplied findings, must
    not invent findings, and must degrade gracefully when the LLM is unavailable.
    The output type is provisional until recommendations are added to the contract.
    """

    def is_available(self) -> bool:
        """Return whether the underlying LLM provider can currently be used."""
        ...

    def recommend(self, findings: Sequence[Finding]) -> Sequence[Mapping[str, Any]]:
        """Return evidence-referenced recommendations for human review."""
        ...
