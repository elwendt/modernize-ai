"""Domain exceptions raised by services and repositories.

These are deliberately independent of HTTP; the API layer maps them to
responses in :mod:`app.api.error_handlers`.
"""


class ModernizeError(Exception):
    """Base class for expected application errors."""


class NotFoundError(ModernizeError):
    """A requested resource does not exist."""


class DataSourceUnavailableError(ModernizeError):
    """A backing data source (snapshot file, database, external service) cannot be used."""
