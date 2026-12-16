"""Safe discovery of Python source files inside an approved sample root.

Security properties:
- Only the given root is traversed; directory symlinks are never followed.
- Symlinked files are rejected, and every file must resolve inside the root,
  which blocks path traversal and symlink escapes.
- File count and file size are bounded.
- Files are only listed here; they are never imported or executed.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from app.analyzers.base import AnalyzerError, SourceFile

MAX_FILES = 200
MAX_FILE_BYTES = 1024 * 1024
_SKIPPED_DIRECTORIES = {"__pycache__", "node_modules", "venv", ".venv", "env"}


@dataclass(frozen=True)
class DiscoveryResult:
    files: tuple[SourceFile, ...]
    errors: tuple[AnalyzerError, ...]


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def discover_python_files(root: Path) -> DiscoveryResult:
    """List ``*.py`` files under ``root`` (sorted), with any rejected entries as errors."""
    root = root.resolve(strict=True)
    files: list[SourceFile] = []
    errors: list[AnalyzerError] = []

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        # Prune hidden, generated and symlinked directories in place (sorted for determinism).
        kept = []
        for name in sorted(dirnames):
            candidate = current / name
            if candidate.is_symlink():
                errors.append(
                    AnalyzerError(
                        "discovery",
                        "symlinked directory rejected",
                        _relative(candidate, root),
                    )
                )
            elif not name.startswith(".") and name not in _SKIPPED_DIRECTORIES:
                kept.append(name)
        dirnames[:] = kept

        for name in sorted(filenames):
            if not name.endswith(".py"):
                continue
            candidate = current / name
            relative = _relative(candidate, root)
            if candidate.is_symlink():
                errors.append(AnalyzerError("discovery", "symlinked file rejected", relative))
                continue
            resolved = candidate.resolve(strict=True)
            if not resolved.is_relative_to(root):
                errors.append(AnalyzerError("discovery", "file outside sample root", relative))
                continue
            if resolved.stat().st_size > MAX_FILE_BYTES:
                errors.append(
                    AnalyzerError("discovery", f"file exceeds {MAX_FILE_BYTES} bytes", relative)
                )
                continue
            files.append(SourceFile(path=resolved, relative_path=relative))

    if len(files) > MAX_FILES:
        errors.append(AnalyzerError("discovery", f"more than {MAX_FILES} Python files"))
        files = files[:MAX_FILES]
    files.sort(key=lambda source: source.relative_path)
    return DiscoveryResult(files=tuple(files), errors=tuple(errors))
