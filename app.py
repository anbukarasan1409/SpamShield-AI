"""Main Streamlit entry point for SpamShield AI."""

from __future__ import annotations

import streamlit as st

from config import APP_NAME, APP_TAGLINE, APP_VERSION
from database.db_manager import get_active_model_info, get_dashboard_stats, init_db
from ml_engine.predict import load_model_bundle
from modules import (
    analytics,
    bulk_analysis,
    dashboard,
    detection,
    history,
    model_intelligence,
    settings,
)
from utils.helpers import inject_custom_css

st.set_page_config(
    page_title=f"{APP_NAME} | Threat Analytics Platform",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource(show_spinner="Initializing SpamShield AI engine and SQLite database...")
def _bootstrap_platform() -> None:
    """Initialize SQLite schema and ensure a trained Joblib model exists."""
    init_db()
    load_model_bundle(auto_train_if_missing=True)


def main() -> None:
    """Render sidebar navigation and route to the active platform module."""
    inject_custom_css()
    _bootstrap_platform()

    with st.sidebar:
        st.markdown(
            f"""
            <div style="padding:0.4rem 0 1rem 0;">
                <div style="font-size:1.35rem;font-weight:800;letter-spacing:-0.02em;
                            background:linear-gradient(90deg,#60a5fa,#a78bfa);
                            -webkit-background-clip:text;-webkit-text-fill-color:transparent;">
                    🛡️ {APP_NAME}
                </div>
                <div style="font-size:0.78rem;color:#94a3b8;margin-top:0.15rem;">
                    {APP_TAGLINE}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        page = st.radio(
            "Navigation",
            options=[
                "Overview Dashboard",
                "Smart Detection",
                "Bulk Scanner",
                "Threat Analytics",
                "Detection History",
                "Model Intelligence",
                "Settings",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")
        active_model = get_active_model_info()
        stats = get_dashboard_stats()
        model_label = active_model["model_name"] if active_model else "Pending"
        dataset_badge = "Demo Fallback" if (active_model and active_model.get("is_demo")) else "UCI SMS Dataset"

        st.markdown(
            f"""
            <div class="ss-card" style="padding:0.85rem 0.95rem;font-size:0.82rem;">
                <div style="color:#94a3b8;text-transform:uppercase;letter-spacing:0.06em;font-size:0.72rem;">
                    Engine Status
                </div>
                <div style="color:#34d399;font-weight:700;margin-top:0.25rem;">● Operational</div>
                <div style="color:#cbd5e1;margin-top:0.35rem;">Model: <strong>{model_label}</strong></div>
                <div style="color:#cbd5e1;">Data: <strong>{dataset_badge}</strong></div>
                <div style="color:#cbd5e1;">Total Scans: <strong>{stats['total_analyzed']:,}</strong></div>
                <div style="color:#64748b;margin-top:0.45rem;font-size:0.74rem;">v{APP_VERSION}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    routes = {
        "Overview Dashboard": dashboard.render,
        "Smart Detection": detection.render,
        "Bulk Scanner": bulk_analysis.render,
        "Threat Analytics": analytics.render,
        "Detection History": history.render,
        "Model Intelligence": model_intelligence.render,
        "Settings": settings.render,
    }
    routes[page]()


if __name__ == "__main__":
    main()
