"""Registry of applications that may be assessed, and their approved sample roots.

Callers identify a target only by application ID. Paths are never accepted from
callers: each registered application maps to a fixed subdirectory of the
configured samples root, and resolution rejects anything that escapes that root.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from app.contracts.portfolio import APPLICATIONS_BY_ID
from app.errors import DataSourceUnavailableError, NotFoundError
from app.models.contract import Application

# application_id -> subdirectory of the samples root. Only bundled, sanitized samples.
APPROVED_SAMPLE_DIRECTORIES: dict[str, str] = {
    "APP-001": "legacy_inventory",
}

_SAFE_DIRECTORY_NAME = re.compile(r"^[a-z0-9_]+$")


@dataclass(frozen=True)
class AssessmentTarget:
    application: Application
    root: Path  # resolved sample directory


class TargetRegistry:
    """Resolves approved application IDs to sample directories."""

    def __init__(
        self,
        samples_root: Path,
        approved: dict[str, str] | None = None,
        applications: dict[str, Application] | None = None,
    ) -> None:
        self._samples_root = samples_root
        self._approved = APPROVED_SAMPLE_DIRECTORIES if approved is None else approved
        self._applications = APPLICATIONS_BY_ID if applications is None else applications

    def approved_application_ids(self) -> list[str]:
        return sorted(self._approved)

    def resolve(self, application_id: str) -> AssessmentTarget:
        """Return the target for ``application_id``.

        Raises NotFoundError if the application is not approved for assessment, or
        DataSourceUnavailableError if its sample directory is missing or unsafe.
        """
        directory = self._approved.get(application_id)
        application = self._applications.get(application_id)
        if directory is None or application is None:
            raise NotFoundError(f"Application '{application_id}' is not approved for assessment.")
        if not _SAFE_DIRECTORY_NAME.fullmatch(directory):
            raise DataSourceUnavailableError("Registered sample directory name is invalid.")

        try:
            root = self._samples_root.resolve(strict=True)
        except OSError as exc:
            raise DataSourceUnavailableError("Samples root is not available.") from exc
        candidate = root / directory
        if candidate.is_symlink():
            raise DataSourceUnavailableError("Sample directory must not be a symlink.")
        try:
            resolved = candidate.resolve(strict=True)
        except OSError as exc:
            raise DataSourceUnavailableError("Sample directory is not available.") from exc
        if not resolved.is_dir() or not resolved.is_relative_to(root):
            raise DataSourceUnavailableError("Sample directory is outside the samples root.")
        return AssessmentTarget(application=application, root=resolved)
