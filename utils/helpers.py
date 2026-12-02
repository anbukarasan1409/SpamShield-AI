"""Shared UI helper functions, sample messages, and CSV/export formatters."""

from __future__ import annotations

import pandas as pd
import streamlit as st

SAMPLE_MESSAGES: dict[str, tuple[str, str]] = {
    "Phishing Bank Alert (Spam)": (
        "Email",
        "URGENT Security Alert: Unauthorized login detected on your Chase bank account. "
        "Your account has been suspended. Verify your identity and OTP immediately at "
        "http://chase-security-verify.xyz/login within 24 hours.",
    ),
    "Lottery & Prize Scam (Spam)": (
        "SMS",
        "CONGRATULATIONS! Your mobile number WON $1,000,000 in the International Prize Draw! "
        "Claim your free cash reward now via http://bit.ly/claim-prize-2026 or send your bank details.",
    ),
    "Benign Technical Link (Legitimate)": (
        "Email",
        "Hi team, I pushed the FastAPI schema updates and added unit tests. "
        "Please review the official docs at https://fastapi.tiangolo.com/ before tomorrow's 10am sync.",
    ),
    "Normal SMS Reminder (Legitimate)": (
        "SMS",
        "Hey, are we still on for coffee at 5:30 PM near Central Station? Let me know if you're running late.",
    ),
}


def detect_text_column(df: pd.DataFrame) -> str | None:
    """Identify the most likely message column in an uploaded bulk-scan CSV."""
    preferred = ("message", "text", "sms", "email", "content", "body", "v2", "msg")
    lower_map = {str(col).strip().lower(): col for col in df.columns}
    for alias in preferred:
        if alias in lower_map:
            return lower_map[alias]
    # Otherwise pick the first object/string column
    for col in df.columns:
        if df[col].dtype == object:
            return col
    return df.columns[0] if len(df.columns) > 0 else None


def inject_custom_css() -> None:
    """Apply the premium dark-navy cybersecurity SaaS theme and glassmorphism styling."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --bg-primary: #060b18;
            --bg-secondary: #0b1224;
            --card-bg: rgba(15, 23, 42, 0.72);
            --card-border: rgba(59, 130, 246, 0.22);
            --accent-blue: #3b82f6;
            --accent-cyan: #06b6d4;
            --accent-violet: #8b5cf6;
            --danger: #ef4444;
            --warning: #f59e0b;
            --success: #10b981;
            --text-primary: #f1f5f9;
            --text-muted: #94a3b8;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            color: var(--text-primary);
        }

        .stApp {
            background:
                radial-gradient(circle at 12% 10%, rgba(59, 130, 246, 0.14), transparent 35%),
                radial-gradient(circle at 88% 18%, rgba(139, 92, 246, 0.14), transparent 35%),
                linear-gradient(180deg, #050a16 0%, #091124 55%, #060b18 100%);
        }

        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #070d1d 0%, #0b1429 100%);
            border-right: 1px solid rgba(59, 130, 246, 0.18);
        }

        [data-testid="stSidebar"] .stRadio > div {
            gap: 0.35rem;
        }

        [data-testid="stSidebar"] .stRadio label {
            background: rgba(15, 23, 42, 0.45);
            border: 1px solid rgba(148, 163, 184, 0.12);
            border-radius: 10px;
            padding: 0.55rem 0.85rem;
            transition: all 0.2s ease;
        }

        [data-testid="stSidebar"] .stRadio label:hover {
            border-color: rgba(59, 130, 246, 0.5);
            background: rgba(59, 130, 246, 0.12);
        }

        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }

        .ss-header {
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.86), rgba(30, 41, 59, 0.65));
            border: 1px solid rgba(59, 130, 246, 0.26);
            border-radius: 16px;
            padding: 1.35rem 1.6rem;
            margin-bottom: 1.35rem;
            backdrop-filter: blur(14px);
            box-shadow: 0 12px 32px rgba(2, 6, 23, 0.45);
        }

        .ss-header-title {
            font-size: 1.75rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            background: linear-gradient(90deg, #e2e8f0 0%, #60a5fa 55%, #a78bfa 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0;
        }

        .ss-header-subtitle {
            color: #94a3b8;
            font-size: 0.94rem;
            margin-top: 0.35rem;
        }

        .ss-card {
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(59, 130, 246, 0.2);
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            backdrop-filter: blur(12px);
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.38);
            margin-bottom: 1rem;
        }

        .ss-metric-card {
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.88), rgba(17, 24, 39, 0.72));
            border: 1px solid rgba(59, 130, 246, 0.22);
            border-radius: 14px;
            padding: 1.05rem 1.2rem;
            backdrop-filter: blur(10px);
            box-shadow: 0 8px 20px rgba(2, 6, 23, 0.35);
            position: relative;
            overflow: hidden;
        }

        .ss-metric-card::before {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 3px;
            background: linear-gradient(90deg, #3b82f6, #8b5cf6);
        }

        .ss-metric-card.danger::before {
            background: linear-gradient(90deg, #ef4444, #f97316);
        }

        .ss-metric-card.success::before {
            background: linear-gradient(90deg, #10b981, #06b6d4);
        }

        .ss-metric-card.violet::before {
            background: linear-gradient(90deg, #8b5cf6, #ec4899);
        }

        .ss-metric-label {
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #94a3b8;
            font-weight: 600;
        }

        .ss-metric-value {
            font-size: 1.85rem;
            font-weight: 800;
            color: #f8fafc;
            margin-top: 0.3rem;
            line-height: 1.15;
        }

        .ss-metric-foot {
            font-size: 0.8rem;
            color: #cbd5e1;
            margin-top: 0.35rem;
        }

        .ss-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }

        .ss-badge-spam {
            background: rgba(239, 68, 68, 0.16);
            color: #fca5a5;
            border: 1px solid rgba(239, 68, 68, 0.45);
        }

        .ss-badge-legit {
            background: rgba(16, 185, 129, 0.16);
            color: #6ee7b7;
            border: 1px solid rgba(16, 185, 129, 0.45);
        }

        .ss-badge-warn {
            background: rgba(245, 158, 11, 0.16);
            color: #fcd34d;
            border: 1px solid rgba(245, 158, 11, 0.45);
        }

        .ss-badge-info {
            background: rgba(59, 130, 246, 0.16);
            color: #93c5fd;
            border: 1px solid rgba(59, 130, 246, 0.45);
        }

        .ss-highlight-box {
            background: rgba(7, 12, 26, 0.88);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 12px;
            padding: 1rem 1.15rem;
            line-height: 1.75;
            font-size: 0.96rem;
            color: #e2e8f0;
        }

        .hl-ml {
            background: rgba(139, 92, 246, 0.28);
            border-bottom: 2px solid #a78bfa;
            padding: 0.08rem 0.3rem;
            border-radius: 5px;
            font-weight: 600;
        }

        .hl-sec {
            background: rgba(239, 68, 68, 0.25);
            border-bottom: 2px solid #f87171;
            padding: 0.08rem 0.3rem;
            border-radius: 5px;
            font-weight: 600;
        }

        .hl-url {
            background: rgba(6, 182, 212, 0.2);
            border-bottom: 2px solid #22d3ee;
            padding: 0.08rem 0.3rem;
            border-radius: 5px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.88em;
        }

        .ss-empty-state {
            text-align: center;
            padding: 2.5rem 1.5rem;
            border: 1px dashed rgba(59, 130, 246, 0.3);
            border-radius: 14px;
            background: rgba(15, 23, 42, 0.45);
            color: #94a3b8;
        }

        .stButton > button {
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid rgba(59, 130, 246, 0.35);
            transition: all 0.2s ease;
        }

        .stButton > button[kind="primary"] {
            background: linear-gradient(90deg, #2563eb 0%, #7c3aed 100%);
            border: none;
            color: #ffffff;
            box-shadow: 0 6px 18px rgba(59, 130, 246, 0.3);
        }

        .stButton > button[kind="primary"]:hover {
            box-shadow: 0 8px 24px rgba(124, 58, 237, 0.45);
            transform: translateY(-1px);
        }

        div[data-testid="stDataFrame"] {
            border: 1px solid rgba(59, 130, 246, 0.2);
            border-radius: 12px;
            overflow: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, badge_text: str | None = None) -> None:
    """Render a consistent glassmorphic SaaS page header."""
    badge_html = (
        f'<span class="ss-badge ss-badge-info" style="margin-bottom:0.5rem;">{badge_text}</span>'
        if badge_text
        else ""
    )
    st.markdown(
        f"""
        <div class="ss-header">
            {badge_html}
            <h1 class="ss-header-title">{title}</h1>
            <div class="ss-header-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(
    label: str,
    value: str,
    footnote: str = "",
    variant: str = "default",
) -> None:
    """Render a styled glassmorphic KPI metric card."""
    cls = f"ss-metric-card {variant}".strip()
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="ss-metric-label">{label}</div>
            <div class="ss-metric-value">{value}</div>
            <div class="ss-metric-foot">{footnote}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
