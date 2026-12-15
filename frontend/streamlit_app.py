"""ModernizeAI Streamlit entry point.

Run locally from the project root with::

    streamlit run frontend/streamlit_app.py
"""

from pathlib import Path

import streamlit as st

PAGES_DIR = Path(__file__).parent / "pages"

st.set_page_config(page_title="ModernizeAI", page_icon="🧭", layout="wide")

navigation = st.navigation(
    {
        "ModernizeAI": [
            st.Page(PAGES_DIR / "overview.py", title="Overview", icon="🏠", default=True),
        ],
        "Planned": [
            st.Page(
                PAGES_DIR / "application_discovery.py", title="Application Discovery", icon="🔎"
            ),
            st.Page(PAGES_DIR / "risk_assessment.py", title="Risk Assessment", icon="🛡️"),
            st.Page(PAGES_DIR / "analytics.py", title="Analytics", icon="📊"),
            st.Page(
                PAGES_DIR / "modernization_roadmap.py", title="Modernization Roadmap", icon="🗺️"
            ),
        ],
    }
)
navigation.run()
