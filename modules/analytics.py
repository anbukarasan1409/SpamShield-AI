"""Threat Analytics page with interactive Plotly charts."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db_manager import get_analytics_data, get_dashboard_stats
from utils.charts import (
    make_channel_breakdown_chart,
    make_daily_trend_chart,
    make_keyword_bar_chart,
    make_probability_histogram,
)
from utils.helpers import render_metric_card, render_page_header


def render() -> None:
    """Render the Threat Analytics page."""
    render_page_header(
        title="Threat Analytics & Intelligence",
        subtitle="Visual breakdown of spam trends, channel distribution, heuristic keyword frequencies, and score separation.",
        badge_text="Threat Intelligence",
    )

    stats = get_dashboard_stats()
    analytics = get_analytics_data()

    if stats["total_analyzed"] == 0:
        st.markdown(
            """
            <div class="ss-empty-state">
                <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">Analytics Engine Awaiting Scan Telemetry</h4>
                <p>Analyze messages via <strong>Smart Detection</strong>, <strong>Bulk Scanner</strong>, or the <strong>FastAPI REST API</strong> to unlock interactive threat charts.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("Analyzed Traffic", f"{stats['total_analyzed']:,}", "Total stored detections", "default")
    with c2:
        render_metric_card("Threat Ratio", f"{stats['spam_percentage']:.1f}%", f"{stats['spam_detected']:,} spam messages", "danger")
    with c3:
        render_metric_card("Mean Confidence", f"{stats['avg_confidence']:.1f}%", "Across all classifications", "success")
    with c4:
        unique_kw = len(analytics["top_keywords"])
        render_metric_card("Unique Threat Cues", f"{unique_kw}", "Distinct flagged keywords", "violet")

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(make_daily_trend_chart(analytics["daily_stats"]), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with r1_c2:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(make_channel_breakdown_chart(analytics["channel_breakdown"]), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(make_keyword_bar_chart(analytics["top_keywords"]), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with r2_c2:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(make_probability_histogram(analytics["probability_samples"]), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if analytics["risk_breakdown"]:
        st.markdown("### Risk Tier Distribution")
        risk_df = pd.DataFrame(analytics["risk_breakdown"])
        risk_df.columns = ["Risk Tier", "Message Count"]
        st.dataframe(risk_df, use_container_width=True, hide_index=True)
