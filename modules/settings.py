"""Settings and System Administration page for SpamShield AI."""

from __future__ import annotations

import streamlit as st

from config import APP_NAME, APP_TAGLINE, APP_VERSION, MODEL_PATH
from database.db_manager import (
    clear_detection_history,
    get_active_model_info,
    get_database_info,
)
from utils.helpers import render_page_header


def render() -> None:
    """Render the Settings page."""
    render_page_header(
        title="Platform Settings & Diagnostics",
        subtitle="Inspect SQLite storage health, active Joblib model artifacts, REST API documentation, and data retention controls.",
        badge_text="System Administration",
    )

    db_info = get_database_info()
    active_model = get_active_model_info()
    model_size_kb = round(MODEL_PATH.stat().st_size / 1024.0, 2) if MODEL_PATH.exists() else 0.0

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            f"""
            <div class="ss-card">
                <h4 style="margin-top:0;color:#60a5fa;">SQLite Database Status</h4>
                <p><strong>Database File:</strong> <code>{db_info['db_path']}</code></p>
                <p><strong>Storage Size:</strong> {db_info['size_kb']} KB</p>
                <p><strong>Detection History Rows:</strong> {db_info['detection_history_rows']:,}</p>
                <p><strong>Model Registry Runs:</strong> {db_info['model_registry_rows']:,}</p>
                <p><strong>Daily Stat Buckets:</strong> {db_info['analysis_stats_rows']:,}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        model_name = active_model["model_name"] if active_model else "Not Trained"
        dataset_name = active_model["dataset_name"] if active_model else "N/A"
        trained_at = active_model["trained_at"] if active_model else "N/A"
        st.markdown(
            f"""
            <div class="ss-card">
                <h4 style="margin-top:0;color:#a78bfa;">Active ML Artifact</h4>
                <p><strong>Artifact Path:</strong> <code>{MODEL_PATH}</code></p>
                <p><strong>Artifact Size:</strong> {model_size_kb} KB</p>
                <p><strong>Selected Model:</strong> {model_name}</p>
                <p><strong>Training Dataset:</strong> {dataset_name}</p>
                <p><strong>Last Trained (UTC):</strong> {trained_at}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="ss-card">
            <h4 style="margin-top:0;color:#34d399;">Application & FastAPI REST Service</h4>
            <p><strong>Platform:</strong> {APP_NAME} v{APP_VERSION} — {APP_TAGLINE}</p>
            <p><strong>REST Endpoints:</strong>
                <code>POST /predict</code> · <code>POST /predict/batch</code> ·
                <code>GET /health</code> · <code>GET /stats</code>
            </p>
            <p><strong>Run API Server:</strong> <code>uvicorn api.main:app --host 0.0.0.0 --port 8000</code> (Swagger UI at <code>/docs</code>)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### Data Retention & Maintenance")
    st.markdown('<div class="ss-card">', unsafe_allow_html=True)
    st.warning("Clearing detection history removes all stored scan records and resets daily dashboard statistics.")
    confirm_clear = st.checkbox(
        "I understand this permanently deletes all detection history and analytics counters.",
        key="confirm_clear_history_checkbox",
    )
    if st.button("Clear Detection History", type="primary", disabled=not confirm_clear):
        removed = clear_detection_history()
        st.session_state.pop("last_detection_result", None)
        st.session_state.pop("bulk_scan_results", None)
        st.success(f"Cleared {removed:,} detection history record(s) and reset analytics counters.")
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
