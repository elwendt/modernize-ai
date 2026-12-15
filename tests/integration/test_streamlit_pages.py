"""Streamlit page smoke tests using Streamlit's AppTest harness.

The backend is intentionally unreachable so these tests verify graceful
degradation without any running services.
"""

import socket
from collections.abc import Iterator
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from frontend.components import get_api_client
from frontend.config import get_frontend_settings

PAGES_DIR = Path(__file__).resolve().parents[2] / "frontend" / "pages"


def _unused_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(autouse=True)
def _unreachable_backend(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("MODERNIZE_API_BASE_URL", f"http://127.0.0.1:{_unused_local_port()}")
    monkeypatch.setenv("MODERNIZE_API_TIMEOUT_SECONDS", "1")
    get_frontend_settings.cache_clear()
    get_api_client.clear()
    yield
    get_frontend_settings.cache_clear()
    get_api_client.clear()


def test_overview_reports_unavailable_backend_without_crashing() -> None:
    page = AppTest.from_file(str(PAGES_DIR / "overview.py"), default_timeout=30).run()

    assert not page.exception
    assert page.title[0].value == "ModernizeAI"
    assert any("unavailable" in error.value for error in page.error)


def test_analytics_page_degrades_gracefully() -> None:
    page = AppTest.from_file(str(PAGES_DIR / "analytics.py"), default_timeout=30).run()

    assert not page.exception
    assert any("Planned functionality" in info.value for info in page.info)
    assert any("Snapshot unavailable" in warning.value for warning in page.warning)


@pytest.mark.parametrize(
    "page_file",
    ["application_discovery.py", "risk_assessment.py", "modernization_roadmap.py"],
)
def test_planned_pages_are_labelled_as_planned(page_file: str) -> None:
    page = AppTest.from_file(str(PAGES_DIR / page_file), default_timeout=30).run()

    assert not page.exception
    assert any("Planned functionality" in info.value for info in page.info)
