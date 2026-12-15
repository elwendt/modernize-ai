"""Overview page: project summary and live backend status."""

import streamlit as st

from frontend.components import get_api_client
from frontend.config import get_frontend_settings

st.title("ModernizeAI")
st.caption("Enterprise Application Modernization and Intelligence Platform")

st.markdown(
    """
ModernizeAI analyzes simulated legacy software systems, identifies security and
architectural risks, turns assessment data into analytical datasets, and produces
evidence-grounded modernization recommendations for human review.

**Current status:** application foundation (v0.1). Discovery, risk assessment,
analytics and roadmap features are planned and listed in the sidebar.
"""
)

st.subheader("Backend status")
status = get_api_client().get_status()

health_col, version_col, service_col = st.columns(3)
if status.reachable:
    health_col.metric("Health", "Healthy" if status.healthy else "Unhealthy")
    version_col.metric("API version", status.version or "unknown")
    service_col.metric("Service", status.service or "unknown")
    if not status.healthy:
        st.warning("The backend responded but did not report a healthy status.")
else:
    health_col.metric("Health", "Unavailable")
    version_col.metric("API version", "—")
    service_col.metric("Service", "—")
    st.error(
        f"The backend API at `{get_frontend_settings().api_base_url}` is unavailable. "
        "Start the backend and refresh this page."
    )
    st.caption(f"Details: {status.error}")

if st.button("Refresh status"):
    st.rerun()
