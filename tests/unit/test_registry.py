"""Tests for approved-target resolution."""

import os
from pathlib import Path

import pytest

from app.errors import DataSourceUnavailableError, NotFoundError
from app.services.registry import TargetRegistry

SAMPLES_ROOT = Path(__file__).resolve().parents[2] / "samples"


def test_resolves_approved_application_to_sample_directory() -> None:
    target = TargetRegistry(SAMPLES_ROOT).resolve("APP-001")

    assert target.application.application_name == "Inventory Management System"
    assert target.root == (SAMPLES_ROOT / "legacy_inventory").resolve()


def test_lists_approved_application_ids() -> None:
    assert TargetRegistry(SAMPLES_ROOT).approved_application_ids() == ["APP-001"]


@pytest.mark.parametrize("application_id", ["APP-002", "APP-999", "../samples", ""])
def test_unapproved_applications_are_not_found(application_id: str) -> None:
    with pytest.raises(NotFoundError, match="not approved"):
        TargetRegistry(SAMPLES_ROOT).resolve(application_id)


def test_missing_sample_directory_is_unavailable(tmp_path: Path) -> None:
    with pytest.raises(DataSourceUnavailableError):
        TargetRegistry(tmp_path).resolve("APP-001")


def test_missing_samples_root_is_unavailable(tmp_path: Path) -> None:
    with pytest.raises(DataSourceUnavailableError, match="Samples root"):
        TargetRegistry(tmp_path / "missing").resolve("APP-001")


@pytest.mark.parametrize("directory", ["../outside", "legacy/inventory", "Legacy"])
def test_unsafe_registered_directory_names_are_rejected(tmp_path: Path, directory: str) -> None:
    registry = TargetRegistry(tmp_path, approved={"APP-001": directory})

    with pytest.raises(DataSourceUnavailableError, match="invalid"):
        registry.resolve("APP-001")


def test_symlinked_sample_directory_is_rejected(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "samples"
    root.mkdir()
    try:
        os.symlink(outside, root / "legacy_inventory", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not permitted on this platform/account")

    with pytest.raises(DataSourceUnavailableError, match="symlink"):
        TargetRegistry(root).resolve("APP-001")
