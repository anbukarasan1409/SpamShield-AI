"""Interactive Plotly visualizations styled for SpamShield AI."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

_DARK_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(15,23,42,0.45)",
    font=dict(family="Inter, sans-serif", color="#e2e8f0", size=12),
    margin=dict(l=20, r=20, t=42, b=20),
    legend=dict(
        bgcolor="rgba(15,23,42,0.65)",
        bordercolor="rgba(59,130,246,0.2)",
        borderwidth=1,
    ),
)


def make_spam_gauge(spam_probability: float) -> go.Figure:
    """Create a dark-themed probability gauge for Smart Detection."""
    pct = round(spam_probability * 100.0, 2)
    bar_color = "#ef4444" if pct >= 70 else "#f59e0b" if pct >= 50 else "#10b981"

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=pct,
            number={"suffix": "%", "font": {"size": 34, "color": "#f8fafc"}},
            title={"text": "ML Spam Probability", "font": {"size": 14, "color": "#94a3b8"}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#64748b", "tickfont": {"color": "#94a3b8"}},
                "bar": {"color": bar_color, "thickness": 0.72},
                "bgcolor": "rgba(15,23,42,0.8)",
                "borderwidth": 1,
                "bordercolor": "rgba(59,130,246,0.3)",
                "steps": [
                    {"range": [0, 45], "color": "rgba(16,185,129,0.16)"},
                    {"range": [45, 70], "color": "rgba(245,158,11,0.16)"},
                    {"range": [70, 100], "color": "rgba(239,68,68,0.18)"},
                ],
                "threshold": {
                    "line": {"color": "#8b5cf6", "width": 3},
                    "thickness": 0.8,
                    "value": 50,
                },
            },
        )
    )
    fig.update_layout(height=270, **_DARK_LAYOUT)
    return fig


def make_distribution_donut(spam_count: int, legit_count: int) -> go.Figure:
    """Donut chart showing Spam vs Legitimate message ratio."""
    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Spam / Threat", "Legitimate"],
                values=[spam_count, legit_count],
                hole=0.62,
                marker=dict(
                    colors=["#ef4444", "#10b981"],
                    line=dict(color="#0b1224", width=2),
                ),
                textinfo="percent+label",
                hovertemplate="%{label}: %{value} messages (%{percent})<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title="Classification Distribution",
        height=310,
        showlegend=True,
        **_DARK_LAYOUT,
    )
    return fig


def make_daily_trend_chart(daily_stats: list[dict[str, Any]]) -> go.Figure:
    """Stacked bar/line trend chart for daily spam vs legitimate detections."""
    df = pd.DataFrame(daily_stats)
    fig = go.Figure()
    if df.empty:
        fig.update_layout(title="Daily Threat Trend", height=310, **_DARK_LAYOUT)
        return fig

    fig.add_trace(
        go.Bar(
            x=df["stat_date"],
            y=df["legit_count"],
            name="Legitimate",
            marker_color="#10b981",
        )
    )
    fig.add_trace(
        go.Bar(
            x=df["stat_date"],
            y=df["spam_count"],
            name="Spam",
            marker_color="#ef4444",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["stat_date"],
            y=df["total_scans"],
            name="Total Scans",
            mode="lines+markers",
            line=dict(color="#60a5fa", width=2.5),
        )
    )
    fig.update_layout(
        title="Daily Scan & Threat Trend",
        barmode="stack",
        height=320,
        xaxis_title="Date (UTC)",
        yaxis_title="Messages",
        xaxis=dict(gridcolor="rgba(148,163,184,0.1)"),
        yaxis=dict(gridcolor="rgba(148,163,184,0.1)"),
        **_DARK_LAYOUT,
    )
    return fig


def make_keyword_bar_chart(top_keywords: list[dict[str, Any]]) -> go.Figure:
    """Horizontal bar chart of top suspicious heuristic keywords."""
    df = pd.DataFrame(top_keywords)
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="Suspicious Keyword Frequency", height=320, **_DARK_LAYOUT)
        return fig

    df = df.sort_values("count", ascending=True)
    fig = px.bar(
        df,
        x="count",
        y="keyword",
        orientation="h",
        color="count",
        color_continuous_scale=["#3b82f6", "#8b5cf6", "#ef4444"],
        title="Top Flagged Security Keywords",
    )
    fig.update_layout(
        height=340,
        coloraxis_showscale=False,
        xaxis_title="Detections",
        yaxis_title="",
        xaxis=dict(gridcolor="rgba(148,163,184,0.1)"),
        **_DARK_LAYOUT,
    )
    return fig


def make_channel_breakdown_chart(channel_rows: list[dict[str, Any]]) -> go.Figure:
    """Grouped bar chart comparing SMS vs Email predictions."""
    df = pd.DataFrame(channel_rows)
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="Channel Breakdown (SMS vs Email)", height=320, **_DARK_LAYOUT)
        return fig

    fig = px.bar(
        df,
        x="channel",
        y="count",
        color="prediction",
        barmode="group",
        color_discrete_map={"Spam": "#ef4444", "Legitimate": "#10b981"},
        title="Detections by Channel",
    )
    fig.update_layout(
        height=320,
        xaxis_title="Channel",
        yaxis_title="Count",
        yaxis=dict(gridcolor="rgba(148,163,184,0.1)"),
        **_DARK_LAYOUT,
    )
    return fig


def make_probability_histogram(prob_rows: list[dict[str, Any]]) -> go.Figure:
    """Histogram showing ML spam probability separation across scanned messages."""
    df = pd.DataFrame(prob_rows)
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="Spam Probability Distribution", height=320, **_DARK_LAYOUT)
        return fig

    df["spam_pct"] = df["spam_probability"] * 100.0
    fig = px.histogram(
        df,
        x="spam_pct",
        color="prediction",
        nbins=20,
        color_discrete_map={"Spam": "#ef4444", "Legitimate": "#10b981"},
        title="Spam Probability Score Distribution (%)",
        barmode="overlay",
        opacity=0.78,
    )
    fig.update_layout(
        height=320,
        xaxis_title="Spam Probability (%)",
        yaxis_title="Frequency",
        yaxis=dict(gridcolor="rgba(148,163,184,0.1)"),
        **_DARK_LAYOUT,
    )
    return fig


def make_confusion_matrix_heatmap(cm: list[list[int]]) -> go.Figure:
    """Interactive heatmap for 2x2 binary confusion matrix."""
    labels = ["Legitimate", "Spam"]
    fig = go.Figure(
        data=go.Heatmap(
            z=cm,
            x=[f"Pred: {l}" for l in labels],
            y=[f"Actual: {l}" for l in labels],
            text=cm,
            texttemplate="%{text}",
            textfont={"size": 18, "color": "#f8fafc"},
            colorscale=[[0, "#0f172a"], [0.5, "#2563eb"], [1, "#8b5cf6"]],
            showscale=False,
        )
    )
    fig.update_layout(
        title="Held-Out Test Confusion Matrix",
        height=320,
        yaxis=dict(autorange="reversed"),
        **_DARK_LAYOUT,
    )
    return fig


def make_model_comparison_chart(comparison: dict[str, Any]) -> go.Figure:
    """Grouped bar chart comparing candidate ML models across held-out test metrics."""
    rows: list[dict[str, Any]] = []
    for model_name, sections in comparison.items():
        test_m = sections.get("test", {})
        for metric_key, metric_label in (
            ("accuracy", "Accuracy"),
            ("precision", "Precision"),
            ("recall", "Recall"),
            ("f1_score", "F1-Score"),
        ):
            rows.append(
                {
                    "Model": model_name,
                    "Metric": metric_label,
                    "Score": round(float(test_m.get(metric_key, 0.0)) * 100.0, 2),
                }
            )

    df = pd.DataFrame(rows)
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="Model Comparison", height=320, **_DARK_LAYOUT)
        return fig

    fig = px.bar(
        df,
        x="Metric",
        y="Score",
        color="Model",
        barmode="group",
        text="Score",
        color_discrete_sequence=["#3b82f6", "#8b5cf6"],
        title="Candidate Model Performance Comparison (%)",
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_layout(
        height=340,
        yaxis=dict(range=[0, 109], gridcolor="rgba(148,163,184,0.1)"),
        **_DARK_LAYOUT,
    )
    return fig


def make_xai_contribution_chart(top_spam_terms: list[dict[str, Any]], top_legit_terms: list[dict[str, Any]]) -> go.Figure:
    """Diverging bar chart of top positive (spam) and negative (legitimate) term contributions."""
    combined = top_spam_terms[:5] + top_legit_terms[:5]
    if not combined:
        fig = go.Figure()
        fig.update_layout(title="Term Contribution Breakdown", height=270, **_DARK_LAYOUT)
        return fig

    df = pd.DataFrame(combined).sort_values("contribution", ascending=True)
    colors = ["#ef4444" if val > 0 else "#10b981" for val in df["contribution"]]

    fig = go.Figure(
        go.Bar(
            x=df["contribution"],
            y=df["term"],
            orientation="h",
            marker_color=colors,
            hovertemplate="Term: %{y}<br>Contribution: %{x:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        title="Explainable AI: Term Weight Contributions",
        height=270,
        xaxis_title="Log-Odds / Linear Contribution (+ Spam / - Legitimate)",
        yaxis_title="",
        xaxis=dict(gridcolor="rgba(148,163,184,0.1)", zerolinecolor="#64748b"),
        **_DARK_LAYOUT,
    )
    return fig
