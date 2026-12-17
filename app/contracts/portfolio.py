"""The application portfolio: the canonical contract Application records.

These records are identical to the project owner's Day 1 Bronze seed rows in
``databricks/notebooks/02_create_bronze_tables.py`` (``modernizeai.bronze.applications``).
Synthetic fixtures and real assessment exports both use them, so a given
application ID always refers to the same entity.
"""

from app.models.contract import Application, BusinessCriticality, LifecycleStatus

PORTFOLIO_APPLICATIONS: tuple[Application, ...] = (
    Application(
        application_id="APP-001",
        application_name="Inventory Management System",
        department="Operations",
        technology_stack=["Python", "Tkinter", "SQLite"],
        business_criticality=BusinessCriticality.HIGH,
        lifecycle_status=LifecycleStatus.ACTIVE,
    ),
    Application(
        application_id="APP-002",
        application_name="Permit Management System",
        department="Planning",
        technology_stack=["ASP.NET", "SQL Server"],
        business_criticality=BusinessCriticality.CRITICAL,
        lifecycle_status=LifecycleStatus.MAINTENANCE,
    ),
    Application(
        application_id="APP-003",
        application_name="Transportation Reporting System",
        department="Transportation",
        technology_stack=["SQL Server", "SSRS"],
        business_criticality=BusinessCriticality.HIGH,
        lifecycle_status=LifecycleStatus.ACTIVE,
    ),
    Application(
        application_id="APP-004",
        application_name="Employee Directory",
        department="Human Resources",
        technology_stack=["PHP", "MySQL"],
        business_criticality=BusinessCriticality.MEDIUM,
        lifecycle_status=LifecycleStatus.DEPRECATED,
    ),
    Application(
        application_id="APP-005",
        application_name="Project Tracking System",
        department="Administration",
        technology_stack=["Microsoft Access", "VBA"],
        business_criticality=BusinessCriticality.HIGH,
        lifecycle_status=LifecycleStatus.DEPRECATED,
    ),
)

APPLICATIONS_BY_ID: dict[str, Application] = {
    application.application_id: application for application in PORTFOLIO_APPLICATIONS
}
