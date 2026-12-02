"""Bulk CSV Scanner page for batch spam/threat analysis."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ml_engine.predict import predict_batch
from utils.helpers import detect_text_column, render_metric_card, render_page_header

_SAMPLE_BULK_CSV = (
    "channel,message\n"
    "SMS,\"Hey, are we still meeting at 6pm near the library?\"\n"
    "SMS,\"URGENT! Your bank account is suspended. Verify now at http://bank-verify.xyz/login\"\n"
    "Email,\"Here are the FastAPI docs we discussed: https://fastapi.tiangolo.com/\"\n"
    "SMS,\"CONGRATULATIONS! You won a $5000 lottery prize! Claim via bit.ly/win-5000\"\n"
    "Email,\"Reminder: Design architecture review starts at 10 AM in Room 3B.\"\n"
)


def render() -> None:
    """Render the Bulk Scanner page."""
    render_page_header(
        title="Bulk Threat Scanner",
        subtitle="Upload CSV message batches, run ML + heuristic analysis at scale, filter threats, and export enriched reports.",
        badge_text="Batch Processing",
    )

    top_col1, top_col2 = st.columns([2.0, 1.0])
    with top_col1:
        uploaded_file = st.file_uploader(
            "Upload CSV File Containing Messages",
            type=["csv"],
            help="CSV must contain at least one text/message column.",
        )
    with top_col2:
        st.markdown("<div style='height:1.65rem'></div>", unsafe_allow_html=True)
        st.download_button(
            label="Download Sample Bulk CSV",
            data=_SAMPLE_BULK_CSV,
            file_name="spamshield_sample_batch.csv",
            mime="text/csv",
            use_container_width=True,
        )

    if uploaded_file is not None:
        try:
            raw_df = pd.read_csv(uploaded_file)
        except Exception as exc:
            st.error(f"Failed to read CSV file: {exc}")
            return

        if raw_df.empty:
            st.warning("The uploaded CSV contains zero rows.")
            return

        st.markdown("#### Batch Configuration")
        cfg_col1, cfg_col2, cfg_col3 = st.columns([1.4, 1.0, 1.2])
        suggested_col = detect_text_column(raw_df)
        cols_list = list(raw_df.columns)
        default_idx = cols_list.index(suggested_col) if suggested_col in cols_list else 0

        with cfg_col1:
            text_col = st.selectbox("Message Text Column", options=cols_list, index=default_idx)
        with cfg_col2:
            default_channel = st.selectbox("Default Channel", options=["SMS", "Email"], index=0)
        with cfg_col3:
            save_history = st.checkbox("Save scan results to SQLite history", value=True)

        st.caption(f"Loaded {len(raw_df):,} rows. Previewing first 5 rows:")
        st.dataframe(raw_df.head(5), use_container_width=True, hide_index=True)

        if st.button("Run Bulk Threat Scan", type="primary"):
            messages_series = raw_df[text_col].fillna("").astype(str).str.strip()
            valid_mask = messages_series != ""
            valid_messages = messages_series[valid_mask].tolist()

            if not valid_messages:
                st.error(f"Column '{text_col}' contains no non-empty messages.")
                return

            with st.spinner(f"Scanning {len(valid_messages):,} messages..."):
                results = predict_batch(
                    messages=valid_messages,
                    channel=default_channel,
                    source="bulk",
                    save_to_db=save_history,
                )

            out_rows = []
            for idx, res in enumerate(results, start=1):
                sec = res["security_indicators"]
                out_rows.append(
                    {
                        "Row": idx,
                        "Message": res["raw_text"],
                        "Classification": res["prediction"],
                        "Risk Tier": res["risk_level"],
                        "Spam Probability (%)": round(res["spam_probability"] * 100.0, 2),
                        "Confidence (%)": round(res["confidence_score"] * 100.0, 2),
                        "URLs Found": ", ".join(sec["urls_found"]) if sec["urls_found"] else "-",
                        "Flagged Keywords": ", ".join(sec["all_flagged_keywords"]) if sec["all_flagged_keywords"] else "-",
                        "Explanation": res["explanation"]["summary"],
                    }
                )
            st.session_state["bulk_scan_results"] = pd.DataFrame(out_rows)
            st.success(f"Completed scan of {len(out_rows):,} messages.")

    results_df = st.session_state.get("bulk_scan_results")
    if results_df is None or results_df.empty:
        if uploaded_file is None:
            st.markdown(
                """
                <div class="ss-empty-state" style="margin-top:1rem;">
                    <h4 style="color:#e2e8f0;margin-bottom:0.4rem;">No Batch Uploaded Yet</h4>
                    <p>Upload any CSV file with SMS or Email messages, or download our sample CSV above to test bulk scanning.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        return

    st.markdown("---")
    total = len(results_df)
    spam_cnt = int((results_df["Classification"] == "Spam").sum())
    legit_cnt = total - spam_cnt
    avg_prob = float(results_df["Spam Probability (%)"].mean())

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_metric_card("Total Scanned", f"{total:,}", "Processed messages", "default")
    with m2:
        render_metric_card("Spam Flagged", f"{spam_cnt:,}", f"{(spam_cnt/total*100):.1f}% of batch", "danger")
    with m3:
        render_metric_card("Legitimate", f"{legit_cnt:,}", f"{(legit_cnt/total*100):.1f}% of batch", "success")
    with m4:
        render_metric_card("Avg Spam Prob.", f"{avg_prob:.1f}%", "Mean ML threat score", "violet")

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    f1, f2, f3 = st.columns([1.0, 1.2, 1.2])
    with f1:
        class_filter = st.selectbox("Filter Results", options=["All", "Spam", "Legitimate"])
    with f2:
        min_prob = st.slider("Min Spam Probability (%)", min_value=0, max_value=100, value=0)
    with f3:
        search_txt = st.text_input("Search Message Text", placeholder="Filter rows...")

    filtered = results_df.copy()
    if class_filter != "All":
        filtered = filtered[filtered["Classification"] == class_filter]
    if min_prob > 0:
        filtered = filtered[filtered["Spam Probability (%)"] >= min_prob]
    if search_txt.strip():
        filtered = filtered[filtered["Message"].str.contains(search_txt.strip(), case=False, na=False)]

    st.dataframe(filtered, use_container_width=True, hide_index=True)

    st.download_button(
        label="Download Analyzed CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="spamshield_bulk_results.csv",
        mime="text/csv",
        type="primary",
    )
