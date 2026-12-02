"""Overview Dashboard page for SpamShield AI."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db_manager import (
    get_active_model_info,
    get_analytics_data,
    get_dashboard_stats,
    get_detection_history,
)
from utils.charts import make_daily_trend_chart, make_distribution_donut
from utils.helpers import render_metric_card, render_page_header


def render() -> None:
    """Render the Overview Dashboard page."""
    render_page_header(
        title="Security Operations Overview",
        subtitle="Real-time SMS & Email threat telemetry, classification metrics, and active ML engine status.",
        badge_text="SOC Telemetry",
    )

    stats = get_dashboard_stats()
    analytics = get_analytics_data()
    active_model = get_active_model_info()
    recent_rows = get_detection_history(limit=10)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card(
            "Total Messages Analyzed",
            f"{stats['total_analyzed']:,}",
            f"Avg confidence: {stats['avg_confidence']:.1f}%",
            variant="default",
        )
    with c2:
        render_metric_card(
            "Spam Threats Detected",
            f"{stats['spam_detected']:,}",
            f"Avg spam prob: {stats['avg_spam_probability']:.1f}%",
            variant="danger",
        )
    with c3:
        render_metric_card(
            "Legitimate Messages",
            f"{stats['legitimate_messages']:,}",
            "Cleared by ML + telemetry",
            variant="success",
        )
    with c4:
        render_metric_card(
            "Spam Detection Rate",
            f"{stats['spam_percentage']:.1f}%",
            "Share of scanned traffic flagged",
            variant="violet",
        )

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    # Model performance strip
    if active_model:
        source_badge = (
            '<span class="ss-badge ss-badge-warn">Demo Fallback Dataset</span>'
            if active_model.get("is_demo")
            else '<span class="ss-badge ss-badge-legit">Production Public Dataset</span>'
        )
        st.markdown(
            f"""
            <div class="ss-card">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
                    <div>
                        <div style="font-size:0.78rem;color:#94a3b8;text-transform:uppercase;letter-spacing:0.08em;">
                            Active Threat Model
                        </div>
                        <div style="font-size:1.15rem;font-weight:700;color:#f8fafc;margin-top:0.15rem;">
                            {active_model['model_name']} &nbsp;·&nbsp;
                            <span style="color:#60a5fa;font-weight:600;">{active_model['dataset_name']}</span>
                        </div>
                    </div>
                    <div style="display:flex;gap:0.6rem;flex-wrap:wrap;align-items:center;">
                        {source_badge}
                        <span class="ss-badge ss-badge-info">Accuracy {active_model['accuracy']*100:.1f}%</span>
                        <span class="ss-badge ss-badge-info">Precision {active_model['precision_score']*100:.1f}%</span>
                        <span class="ss-badge ss-badge-info">Recall {active_model['recall_score']*100:.1f}%</span>
                        <span class="ss-badge ss-badge-info">F1 {active_model['f1_score']*100:.1f}%</span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    chart_col1, chart_col2 = st.columns([1.45, 1.0])
    with chart_col1:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        if analytics["daily_stats"]:
            st.plotly_chart(
                make_daily_trend_chart(analytics["daily_stats"]),
                use_container_width=True,
            )
        else:
            st.markdown(
                """
                <div class="ss-empty-state">
                    <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">No Scan Activity Yet</h4>
                    <p>Analyze a message in <strong>Smart Detection</strong> or upload a CSV in <strong>Bulk Scanner</strong> to populate live threat trends.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

    with chart_col2:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        if stats["total_analyzed"] > 0:
            st.plotly_chart(
                make_distribution_donut(stats["spam_detected"], stats["legitimate_messages"]),
                use_container_width=True,
            )
        else:
            st.markdown(
                """
                <div class="ss-empty-state">
                    <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">Distribution Awaiting Data</h4>
                    <p>Classification split between Spam and Legitimate messages will appear after your first scan.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

    # Recent Threat Activity
    st.markdown("### Recent Threat Activity")
    if recent_rows:
        df_recent = pd.DataFrame(recent_rows)[
            [
                "created_at",
                "channel",
                "prediction",
                "risk_level",
                "spam_probability",
                "confidence_score",
                "message_text",
            ]
        ].copy()
        df_recent["spam_probability"] = (df_recent["spam_probability"] * 100).round(1).astype(str) + "%"
        df_recent["confidence_score"] = (df_recent["confidence_score"] * 100).round(1).astype(str) + "%"
        df_recent["message_text"] = df_recent["message_text"].str.slice(0, 95)
        df_recent.columns = [
            "Timestamp (UTC)",
            "Channel",
            "Classification",
            "Risk Tier",
            "Spam Prob.",
            "Confidence",
            "Message Preview",
        ]
        st.dataframe(df_recent, use_container_width=True, hide_index=True)
    else:
        st.markdown(
            """
            <div class="ss-empty-state">
                <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">No Detection Records Stored</h4>
                <p>All single, bulk, and API scans are persisted automatically in SQLite and appear here in real time.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
