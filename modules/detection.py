"""Smart Detection page for single SMS/Email inspection with Explainable AI."""

from __future__ import annotations

import streamlit as st

from ml_engine.predict import predict_message
from utils.charts import make_spam_gauge, make_xai_contribution_chart
from utils.helpers import SAMPLE_MESSAGES, render_page_header


def render() -> None:
    """Render the Smart Detection page."""
    render_page_header(
        title="Smart Threat Detection",
        subtitle="Inspect SMS or Email messages using TF-IDF + ML classification, Explainable AI term attribution, and distinct heuristic security checks.",
        badge_text="Live Inference Engine",
    )

    if "detect_message_input" not in st.session_state:
        st.session_state["detect_message_input"] = ""
    if "detect_channel_input" not in st.session_state:
        st.session_state["detect_channel_input"] = "SMS"

    ctrl_col1, ctrl_col2 = st.columns([1.0, 2.2])
    with ctrl_col1:
        channel = st.selectbox(
            "Message Channel",
            options=["SMS", "Email"],
            index=0 if st.session_state["detect_channel_input"] == "SMS" else 1,
            key="detect_channel_select",
        )
    with ctrl_col2:
        preset_choice = st.selectbox(
            "Load Sample Threat / Legitimate Scenario",
            options=["-- Select an example to test --"] + list(SAMPLE_MESSAGES.keys()),
            key="detect_preset_select",
        )
        if preset_choice != "-- Select an example to test --":
            sample_channel, sample_text = SAMPLE_MESSAGES[preset_choice]
            if st.button("Populate Sample Into Editor", use_container_width=False):
                st.session_state["detect_message_input"] = sample_text
                st.session_state["detect_channel_input"] = sample_channel
                st.rerun()

    message_text = st.text_area(
        "Message Content (SMS or Email Body)",
        height=170,
        key="detect_message_input",
        placeholder="Paste an SMS or Email message here to analyze spam probability, suspicious URLs, urgency cues, and XAI term weights...",
    )

    btn_col1, btn_col2, _ = st.columns([1.1, 0.8, 3.0])
    with btn_col1:
        analyze_clicked = st.button("Analyze Message", type="primary", use_container_width=True)
    with btn_col2:
        if st.button("Clear Input", use_container_width=True):
            st.session_state["detect_message_input"] = ""
            st.session_state.pop("last_detection_result", None)
            st.rerun()

    if analyze_clicked:
        try:
            with st.spinner("Running ML classification and security heuristics..."):
                result = predict_message(
                    text=message_text,
                    channel=channel,
                    source="single",
                    save_to_db=True,
                )
            st.session_state["last_detection_result"] = result
        except ValueError as exc:
            st.error(f"Invalid input: {exc}")
            return
        except Exception as exc:
            st.error(f"Detection failed: {exc}")
            return

    result = st.session_state.get("last_detection_result")
    if not result:
        st.markdown(
            """
            <div class="ss-empty-state" style="margin-top:1rem;">
                <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">Ready for Threat Inspection</h4>
                <p>Enter a message above or populate a sample scenario, then click <strong>Analyze Message</strong>.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    st.markdown("---")
    is_spam = result["is_spam"]
    badge_cls = "ss-badge-spam" if is_spam else "ss-badge-legit"
    status_label = "SPAM THREAT DETECTED" if is_spam else "LEGITIMATE MESSAGE"

    # Top verdict banner
    st.markdown(
        f"""
        <div class="ss-card">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;">
                <div>
                    <span class="ss-badge {badge_cls}">{status_label}</span>
                    <span class="ss-badge ss-badge-info" style="margin-left:0.4rem;">Risk Tier: {result['risk_level']}</span>
                    <span class="ss-badge ss-badge-info" style="margin-left:0.4rem;">Channel: {result['channel']}</span>
                    <div style="margin-top:0.65rem;font-size:0.95rem;color:#cbd5e1;">
                        <strong>Model Used:</strong> {result['model_name']} &nbsp;|&nbsp;
                        <strong>Confidence:</strong> {result['confidence_score']*100:.2f}% &nbsp;|&nbsp;
                        <strong>Heuristic Score:</strong> {result['security_indicators']['heuristic_score']*100:.0f}/100
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Row 1: Gauge + XAI Highlighted Message
    col_gauge, col_xai = st.columns([1.0, 1.55])
    with col_gauge:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(make_spam_gauge(result["spam_probability"]), use_container_width=True)
        st.markdown(
            f"""
            <div style="display:flex;justify-content:space-around;text-align:center;margin-top:-0.5rem;">
                <div>
                    <div style="font-size:0.76rem;color:#94a3b8;">SPAM PROBABILITY</div>
                    <div style="font-size:1.15rem;font-weight:700;color:#f87171;">{result['spam_probability']*100:.2f}%</div>
                </div>
                <div>
                    <div style="font-size:0.76rem;color:#94a3b8;">LEGITIMATE PROBABILITY</div>
                    <div style="font-size:1.15rem;font-weight:700;color:#34d399;">{result['legitimate_probability']*100:.2f}%</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with col_xai:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.markdown("#### Explainable AI (XAI) Inspection")
        st.info(result["explanation"]["summary"])
        st.markdown(
            f'<div class="ss-highlight-box">{result["highlighted_html"]}</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div style="margin-top:0.65rem;font-size:0.8rem;color:#94a3b8;display:flex;gap:1rem;flex-wrap:wrap;">
                <span><span class="hl-ml">Purple</span> = ML Spam-Contributing Term</span>
                <span><span class="hl-sec">Red</span> = Heuristic Security Keyword</span>
                <span><span class="hl-url">Cyan</span> = Detected URL</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    # Row 2: XAI Term Chart + Distinct Heuristic Security Indicators
    col_terms, col_heuristics = st.columns([1.1, 1.25])
    with col_terms:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(
            make_xai_contribution_chart(
                result["explanation"]["top_spam_terms"],
                result["explanation"]["top_legit_terms"],
            ),
            use_container_width=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with col_heuristics:
        sec = result["security_indicators"]
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.markdown("#### Heuristic Security Indicators *(Separate from ML Prediction)*")
        st.caption(
            "URLs and keywords are inspected independently for cybersecurity context. "
            "Presence of a URL alone does not mark a message as spam."
        )

        st.markdown(f"**URL Assessment:** {sec['url_assessment']}")
        if sec["suspicious_url_findings"]:
            for item in sec["suspicious_url_findings"]:
                st.warning(f"Suspicious URL `{item['url']}` — {item['reasons']}")
        elif sec["informational_urls"]:
            st.success("Informational URLs detected (no suspicious domain pattern): " + ", ".join(sec["informational_urls"]))

        k1, k2 = st.columns(2)
        with k1:
            urgency_txt = ", ".join(sec["urgency_keywords"]) if sec["urgency_keywords"] else "None detected"
            st.markdown(f"**Urgency Cues:** `{urgency_txt}`")
            action_txt = ", ".join(sec["action_keywords"]) if sec["action_keywords"] else "None detected"
            st.markdown(f"**Action Triggers:** `{action_txt}`")
        with k2:
            fin_txt = ", ".join(sec["financial_keywords"]) if sec["financial_keywords"] else "None detected"
            st.markdown(f"**Financial Scam Cues:** `{fin_txt}`")
            brand_txt = ", ".join(sec["brand_mentions"]) if sec["brand_mentions"] else "None detected"
            st.markdown(f"**Brand Mentions:** `{brand_txt}`")

        lex = sec["lexical_signals"]
        st.markdown(
            f"<div style='margin-top:0.5rem;font-size:0.84rem;color:#94a3b8;'>"
            f"Lexical Signals: {lex['word_count']} words · {lex['char_count']} chars · "
            f"{lex['exclamation_count']} '!' · {lex['uppercase_ratio']*100:.1f}% uppercase · "
            f"{lex['currency_symbol_count']} currency symbols</div>",
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)
