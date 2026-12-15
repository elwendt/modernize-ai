"""Analytics page: planned dashboards plus the synthetic demonstration snapshot."""

import streamlit as st

from frontend.api_client import BackendError
from frontend.components import get_api_client, render_planned_page

render_planned_page(
    "Analytics",
    "Portfolio-level risk and modernization analytics sourced from the Databricks gold "
    "layer, or from a published snapshot when Databricks is unavailable.",
    [
        "Portfolio risk metrics from the gold analytical models",
        "Trends across assessment runs",
        "Drill-down from portfolio to application to finding",
    ],
)

st.subheader("Demonstration snapshot")
st.caption("Synthetic data served by the snapshot analytics repository. Not real assessments.")
try:
    snapshot = get_api_client().get_analytics_snapshot()
except BackendError as exc:
    st.warning(f"Snapshot unavailable: {exc}")
else:
    st.write(
        f"Snapshot `{snapshot.get('snapshot_id')}` · source: **{snapshot.get('source')}** · "
        f"contract: **{snapshot.get('contract_status')}**"
    )
    rows = [
        {
            "Metric": metric.get("label"),
            "Value": metric.get("value"),
            "Unit": metric.get("unit"),
            "Description": metric.get("description"),
        }
        for metric in snapshot.get("metrics", [])
    ]
    st.dataframe(rows, hide_index=True, width="stretch")
