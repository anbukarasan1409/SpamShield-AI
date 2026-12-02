"""Detection History page backed by SQLite search and CSV export."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db_manager import get_detection_history
from utils.helpers import render_page_header


def render() -> None:
    """Render the Detection History page."""
    render_page_header(
        title="Detection Audit History",
        subtitle="Search, filter, inspect, and export historical SMS and Email threat classifications stored in SQLite.",
        badge_text="SQLite Audit Log",
    )

    f1, f2, f3, f4 = st.columns([1.8, 1.0, 1.0, 1.0])
    with f1:
        search_query = st.text_input("Search Message or Keyword", placeholder="e.g. lottery, urgent, github...")
    with f2:
        pred_filter = st.selectbox("Classification", options=["All", "Spam", "Legitimate"])
    with f3:
        chan_filter = st.selectbox("Channel", options=["All", "SMS", "Email"])
    with f4:
        limit = st.selectbox("Max Records", options=[50, 100, 250, 500, 1000], index=1)

    min_conf_pct = st.slider("Minimum Confidence (%)", min_value=0, max_value=100, value=0)

    records = get_detection_history(
        limit=limit,
        prediction=pred_filter,
        channel=chan_filter,
        search_query=search_query,
        min_confidence=min_conf_pct / 100.0,
    )

    if not records:
        st.markdown(
            """
            <div class="ss-empty-state">
                <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">No Matching Detection Records</h4>
                <p>Try clearing search filters or analyze messages in <strong>Smart Detection</strong> or <strong>Bulk Scanner</strong>.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    df_display = pd.DataFrame(
        [
            {
                "ID": r["id"],
                "Timestamp (UTC)": r["created_at"],
                "Source": r["source"],
                "Channel": r["channel"],
                "Classification": r["prediction"],
                "Risk Tier": r["risk_level"],
                "Spam Prob (%)": round(float(r["spam_probability"]) * 100.0, 2),
                "Confidence (%)": round(float(r["confidence_score"]) * 100.0, 2),
                "Model": r["model_name"],
                "URLs": ", ".join(r["urls_found"]) if r["urls_found"] else "-",
                "Flagged Keywords": ", ".join(r["suspicious_keywords"]) if r["suspicious_keywords"] else "-",
                "Message": r["message_text"],
            }
            for r in records
        ]
    )

    st.caption(f"Showing {len(df_display)} persisted record(s).")
    st.dataframe(df_display, use_container_width=True, hide_index=True)

    col_exp, col_dl = st.columns([2.2, 1.0])
    with col_dl:
        st.download_button(
            label="Export Filtered History (CSV)",
            data=df_display.to_csv(index=False).encode("utf-8"),
            file_name="spamshield_detection_history.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True,
        )

    with col_exp:
        selected_id = st.selectbox(
            "Inspect Full Record Details by ID",
            options=[r["id"] for r in records],
            format_func=lambda rid: f"Record #{rid}",
        )
        selected_record = next((r for r in records if r["id"] == selected_id), None)
        if selected_record:
            with st.expander(f"Full Payload & Explanation for Record #{selected_record['id']}", expanded=False):
                st.markdown(f"**Classification:** {selected_record['prediction']} ({selected_record['risk_level']} Risk)")
                st.markdown(f"**Model:** {selected_record['model_name']} | **Source:** {selected_record['source']}")
                st.markdown(f"**Explanation:** {selected_record['explanation_summary']}")
                st.text_area("Raw Message", value=selected_record["message_text"], height=110, disabled=True)
