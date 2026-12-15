"""Application Discovery page (planned)."""

from frontend.components import render_planned_page

render_planned_page(
    "Application Discovery",
    "Inventory and structural analysis of the bundled synthetic legacy applications "
    "using deterministic static analysis. Analyzed code is never executed.",
    [
        "Module, class and function inventory via the Python AST",
        "Dependency and import graph",
        "Database schema discovery via SQLAlchemy Inspector",
    ],
)
