"""ModernizeAI backend application package."""

from importlib.metadata import PackageNotFoundError, version

# The version is declared once, in pyproject.toml, and read from the installed
# package metadata. This lets the frontend image build the project without the
# backend source tree.
try:
    __version__ = version("modernize-ai")
except PackageNotFoundError:  # running from a source tree without installing
    __version__ = "0.0.0+unknown"
