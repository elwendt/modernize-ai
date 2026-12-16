"""Modernization Roadmap page (planned)."""

from frontend.components import render_planned_page

render_planned_page(
    "Modernization Roadmap",
    "LLM-assisted modernization recommendations that explain verified findings, cite "
    "their evidence, state uncertainty and require human review.",
    [
        "Evidence-referenced recommendations with structured, validated output",
        "Clear separation of facts and recommendations",
        "Human-in-the-loop review status",
        "Deterministic results remain available when the LLM service is unavailable",
    ],
)
