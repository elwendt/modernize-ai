"""Risk Assessment page (planned)."""

from frontend.components import render_planned_page

render_planned_page(
    "Risk Assessment",
    "Security and architectural risk findings established by deterministic analysis, "
    "each linked to its supporting evidence.",
    [
        "Security findings from Bandit with source locations",
        "Dependency vulnerability findings where applicable",
        "Architectural risk indicators and severity summaries",
    ],
)
