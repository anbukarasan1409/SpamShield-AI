"""Model Intelligence page: evaluation metrics, comparison, confusion matrix, and CSV retraining."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db_manager import get_active_model_info, get_model_history
from ml_engine.predict import invalidate_model_cache
from ml_engine.preprocessing import normalize_dataset_columns
from ml_engine.train import train_and_select_model, train_default_model
from utils.charts import make_confusion_matrix_heatmap, make_model_comparison_chart
from utils.helpers import render_metric_card, render_page_header


def render() -> None:
    """Render the Model Intelligence page."""
    render_page_header(
        title="Model Intelligence & Retraining",
        subtitle="Compare Logistic Regression vs Multinomial Naive Bayes, inspect held-out test metrics, and retrain on custom CSV datasets.",
        badge_text="MLOps & Evaluation",
    )

    active_model = get_active_model_info()
    if not active_model:
        st.warning("No trained model metadata found in SQLite yet. Click below to train the initial model.")
        if st.button("Train Initial Model Now", type="primary"):
            with st.spinner("Acquiring dataset and training candidate models..."):
                train_default_model(allow_download=True)
                invalidate_model_cache()
            st.rerun()
        return

    if active_model.get("is_demo"):
        st.warning(
            "Currently running on the **Demo Fallback Dataset** because the public UCI SMS Spam Collection "
            "dataset was not downloaded. You can download the real dataset or upload a custom labeled CSV below."
        )

    st.markdown(
        f"""
        <div class="ss-card">
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:1rem;">
                <div>
                    <div style="font-size:0.78rem;color:#94a3b8;text-transform:uppercase;letter-spacing:0.08em;">Selected Production Classifier</div>
                    <div style="font-size:1.35rem;font-weight:800;color:#f8fafc;">{active_model['model_name']}</div>
                    <div style="font-size:0.86rem;color:#94a3b8;margin-top:0.2rem;">
                        Dataset: <strong style="color:#e2e8f0;">{active_model['dataset_name']}</strong> ·
                        Samples: {active_model['sample_count']:,} (Train {active_model['train_count']:,} / Held-out Test {active_model['test_count']:,})
                    </div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:0.78rem;color:#94a3b8;">TRAINED AT (UTC)</div>
                    <div style="font-size:0.95rem;font-weight:600;color:#60a5fa;">{active_model['trained_at']}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_metric_card("Held-Out Accuracy", f"{active_model['accuracy']*100:.2f}%", "Test split performance", "default")
    with m2:
        render_metric_card("Precision (Spam)", f"{active_model['precision_score']*100:.2f}%", "Low false-positive rate", "success")
    with m3:
        render_metric_card("Recall (Spam)", f"{active_model['recall_score']*100:.2f}%", "Threat capture coverage", "danger")
    with m4:
        render_metric_card("F1-Score", f"{active_model['f1_score']*100:.2f}%", "Model selection criterion", "violet")

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    viz1, viz2 = st.columns([1.3, 1.0])
    with viz1:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        st.plotly_chart(
            make_model_comparison_chart(active_model.get("comparison_metrics", {})),
            use_container_width=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)
    with viz2:
        st.markdown('<div class="ss-card">', unsafe_allow_html=True)
        cm = active_model.get("confusion_matrix", [[0, 0], [0, 0]])
        st.plotly_chart(make_confusion_matrix_heatmap(cm), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Classification Report Table
    report = active_model.get("classification_report", {})
    report_rows = []
    for key in ("Legitimate", "Spam", "macro avg", "weighted avg"):
        if key in report and isinstance(report[key], dict):
            vals = report[key]
            report_rows.append(
                {
                    "Class / Average": key,
                    "Precision": round(float(vals.get("precision", 0.0)), 4),
                    "Recall": round(float(vals.get("recall", 0.0)), 4),
                    "F1-Score": round(float(vals.get("f1-score", 0.0)), 4),
                    "Support": int(vals.get("support", 0)),
                }
            )
    if report_rows:
        st.markdown("### Held-Out Classification Report")
        st.dataframe(pd.DataFrame(report_rows), use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("### Retrain Pipeline with Custom CSV Dataset")
    st.caption(
        "Upload a labeled CSV with common message columns (`message`, `text`, `sms`, `v2`) "
        "and label columns (`label`, `category`, `class`, `v1`). Train/test split is performed before TF-IDF fitting to prevent data leakage."
    )

    up_col, rst_col = st.columns([2.2, 1.0])
    with up_col:
        train_csv = st.file_uploader("Upload Labeled Training CSV", type=["csv"], key="retrain_csv_uploader")
    with rst_col:
        st.markdown("<div style='height:1.65rem'></div>", unsafe_allow_html=True)
        if st.button("Train / Sync Default UCI Dataset", use_container_width=True):
            with st.spinner("Loading UCI SMS Spam Collection (or fallback) and retraining..."):
                meta = train_default_model(allow_download=True)
                invalidate_model_cache()
            st.success(f"Model trained: {meta['model_name']} on {meta['dataset_name']} ({meta['sample_count']} rows).")
            st.rerun()

    if train_csv is not None:
        try:
            raw_df = pd.read_csv(train_csv)
            normalized_preview = normalize_dataset_columns(raw_df)
            st.success(
                f"Detected {len(normalized_preview):,} valid labeled rows "
                f"({int((normalized_preview['target']==1).sum()):,} spam, "
                f"{int((normalized_preview['target']==0).sum()):,} legitimate)."
            )
            st.dataframe(normalized_preview[["label", "message"]].head(5), use_container_width=True, hide_index=True)

            if st.button("Retrain & Select Best Model", type="primary"):
                with st.spinner("Running leak-free stratified split, 5-fold CV comparison, and evaluation..."):
                    meta = train_and_select_model(
                        df=raw_df,
                        dataset_name=train_csv.name,
                        dataset_source=f"Uploaded CSV ({train_csv.name})",
                        is_demo=False,
                    )
                    invalidate_model_cache()
                st.success(
                    f"Retraining complete! Best model: {meta['model_name']} "
                    f"(Test F1: {meta['metrics']['f1_score']*100:.2f}%, Accuracy: {meta['metrics']['accuracy']*100:.2f}%)."
                )
                st.rerun()
        except Exception as exc:
            st.error(f"Dataset validation or training failed: {exc}")

    # Training audit history
    history = get_model_history(limit=10)
    if history:
        st.markdown("### Model Training Run History")
        hist_df = pd.DataFrame(
            [
                {
                    "Run ID": h["id"],
                    "Trained At (UTC)": h["trained_at"],
                    "Winner Model": h["model_name"],
                    "Dataset": h["dataset_name"],
                    "Samples": h["sample_count"],
                    "Accuracy": f"{h['accuracy']*100:.2f}%",
                    "F1-Score": f"{h['f1_score']*100:.2f}%",
                    "Active": "Yes" if h["is_active"] else "No",
                }
                for h in history
            ]
        )
        st.dataframe(hist_df, use_container_width=True, hide_index=True)
