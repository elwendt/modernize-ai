"""Tests for safe source discovery inside approved sample roots."""

import os
from pathlib import Path

import pytest

from app.analyzers import sources
from app.analyzers.sources import discover_python_files


def _write(path: Path, text: str = "x = 1\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _symlink_or_skip(link: Path, target: Path, *, directory: bool = False) -> None:
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not permitted on this platform/account")


def test_lists_python_files_sorted_with_relative_posix_paths(tmp_path: Path) -> None:
    _write(tmp_path / "b.py")
    _write(tmp_path / "pkg" / "a.py")
    _write(tmp_path / "notes.txt")

    result = discover_python_files(tmp_path)

    assert [f.relative_path for f in result.files] == ["b.py", "pkg/a.py"]
    assert result.errors == ()
    assert all(f.path.is_absolute() for f in result.files)


def test_skips_hidden_cache_and_virtualenv_directories(tmp_path: Path) -> None:
    _write(tmp_path / "main.py")
    for skipped in (".git", "__pycache__", ".venv", "venv", "node_modules"):
        _write(tmp_path / skipped / "ignored.py")

    result = discover_python_files(tmp_path)

    assert [f.relative_path for f in result.files] == ["main.py"]


def test_rejects_symlinked_file(tmp_path: Path) -> None:
    outside = _write(tmp_path / "outside" / "secret.py")
    root = tmp_path / "root"
    _write(root / "main.py")
    _symlink_or_skip(root / "link.py", outside)

    result = discover_python_files(root)

    assert [f.relative_path for f in result.files] == ["main.py"]
    assert [(e.message, e.source_file) for e in result.errors] == [
        ("symlinked file rejected", "link.py")
    ]


def test_rejects_symlinked_directory(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    _write(outside / "secret.py")
    root = tmp_path / "root"
    _write(root / "main.py")
    _symlink_or_skip(root / "linked", outside, directory=True)

    result = discover_python_files(root)

    assert [f.relative_path for f in result.files] == ["main.py"]
    assert result.errors[0].message == "symlinked directory rejected"


def test_rejects_oversized_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources, "MAX_FILE_BYTES", 10)
    _write(tmp_path / "big.py", "x = 1\n" * 10)

    result = discover_python_files(tmp_path)

    assert result.files == ()
    assert "exceeds" in result.errors[0].message


def test_limits_number_of_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources, "MAX_FILES", 2)
    for index in range(3):
        _write(tmp_path / f"m{index}.py")

    result = discover_python_files(tmp_path)

    assert len(result.files) == 2
    assert "more than 2" in result.errors[0].message


def test_missing_root_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        discover_python_files(tmp_path / "missing")
