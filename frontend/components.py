"""Shared Streamlit building blocks."""

import streamlit as st

from frontend.api_client import ModernizeApiClient
from frontend.config import get_frontend_settings


@st.cache_resource
def get_api_client() -> ModernizeApiClient:
    """Return one API client (and connection pool) per Streamlit server process."""
    settings = get_frontend_settings()
    return ModernizeApiClient.from_base_url(
        str(settings.api_base_url).rstrip("/"), settings.api_timeout_seconds
    )


def render_planned_page(title: str, purpose: str, planned_capabilities: list[str]) -> None:
    """Render a page for functionality that is planned but not yet implemented."""
    st.title(title)
    st.info("**Planned functionality** — this page is not implemented yet.", icon="🚧")
    st.write(purpose)
    st.subheader("Planned capabilities")
    st.markdown("\n".join(f"- {item}" for item in planned_capabilities))
