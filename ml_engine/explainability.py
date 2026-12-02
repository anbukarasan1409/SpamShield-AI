"""Explainable AI (XAI) term attribution for SpamShield AI predictions."""

from __future__ import annotations

import html
import re
from typing import Any

import numpy as np
from sklearn.pipeline import Pipeline


def explain_prediction(
    pipeline: Pipeline,
    raw_text: str,
    cleaned_text: str,
    prediction_label: str,
    spam_probability: float,
    top_k: int = 8,
) -> dict[str, Any]:
    """Compute exact per-term TF-IDF model contributions for the input message."""
    vectorizer = pipeline.named_steps["tfidf"]
    classifier = pipeline.named_steps["clf"]

    if not cleaned_text.strip():
        return {
            "top_spam_terms": [],
            "top_legit_terms": [],
            "highlighted_terms": [],
            "summary": "Message contained insufficient normalized tokens for term-level attribution.",
        }

    tfidf_matrix = vectorizer.transform([cleaned_text])
    feature_names = vectorizer.get_feature_names_out()
    nonzero_indices = tfidf_matrix.nonzero()[1]

    if len(nonzero_indices) == 0:
        return {
            "top_spam_terms": [],
            "top_legit_terms": [],
            "highlighted_terms": [],
            "summary": (
                f"Classified as {prediction_label} ({spam_probability * 100:.1f}% spam probability). "
                "No input n-grams overlapped with the learned TF-IDF vocabulary; prediction reflects baseline prior."
            ),
        }

    # Compute exact linear/log-odds contribution per present n-gram
    if hasattr(classifier, "coef_"):
        weights = classifier.coef_[0]
    elif hasattr(classifier, "feature_log_prob_"):
        weights = classifier.feature_log_prob_[1] - classifier.feature_log_prob_[0]
    else:
        weights = np.zeros(len(feature_names))

    contributions: list[dict[str, Any]] = []
    for idx in nonzero_indices:
        tfidf_val = float(tfidf_matrix[0, idx])
        weight = float(weights[idx])
        contribution = tfidf_val * weight
        contributions.append(
            {
                "term": str(feature_names[idx]),
                "tfidf_weight": round(tfidf_val, 4),
                "model_weight": round(weight, 4),
                "contribution": round(contribution, 4),
                "direction": "spam" if contribution > 0 else "legitimate",
            }
        )

    spam_terms = sorted(
        [c for c in contributions if c["contribution"] > 0],
        key=lambda x: x["contribution"],
        reverse=True,
    )[:top_k]

    legit_terms = sorted(
        [c for c in contributions if c["contribution"] < 0],
        key=lambda x: x["contribution"],
    )[:top_k]

    highlighted_terms = [item["term"] for item in spam_terms[:6]]

    if prediction_label == "Spam":
        if spam_terms:
            lead = ", ".join(f"'{t['term']}'" for t in spam_terms[:4])
            summary = (
                f"ML classifier predicts Spam ({spam_probability * 100:.1f}% spam probability), "
                f"driven strongly by terms {lead}."
            )
        else:
            summary = f"ML classifier predicts Spam ({spam_probability * 100:.1f}% spam probability)."
    else:
        if legit_terms:
            lead = ", ".join(f"'{t['term']}'" for t in legit_terms[:4])
            summary = (
                f"ML classifier predicts Legitimate ({(1.0 - spam_probability) * 100:.1f}% legitimate probability), "
                f"supported by benign language cues {lead}."
            )
        else:
            summary = f"ML classifier predicts Legitimate ({(1.0 - spam_probability) * 100:.1f}% legitimate probability)."

    return {
        "top_spam_terms": spam_terms,
        "top_legit_terms": legit_terms,
        "highlighted_terms": highlighted_terms,
        "summary": summary,
    }


def render_highlighted_html(
    raw_text: str,
    xai_terms: list[str],
    security_keywords: list[str],
    urls_found: list[str],
) -> str:
    """Render safe HTML with color-coded highlights for XAI spam terms, security keywords, and URLs."""
    escaped = html.escape(raw_text)

    # Highlight URLs first with cyan pill
    for url in sorted(set(urls_found), key=len, reverse=True):
        esc_url = html.escape(url)
        escaped = re.sub(
            re.escape(esc_url),
            f'<span class="hl-url" title="Detected URL">{esc_url}</span>',
            escaped,
            flags=re.IGNORECASE,
        )

    # Highlight heuristic security keywords with amber/red tag
    combined_keywords = sorted(
        set(k for k in security_keywords if k and len(k) >= 2),
        key=len,
        reverse=True,
    )
    for kw in combined_keywords:
        esc_kw = html.escape(kw)
        escaped = re.sub(
            rf"(?<!\w)({re.escape(esc_kw)})(?!\w)",
            r'<span class="hl-sec" title="Heuristic Security Indicator">\1</span>',
            escaped,
            flags=re.IGNORECASE,
        )

    # Highlight ML XAI terms that were not already wrapped inside spans
    token_blacklist = {"urltoken", "emailtoken", "moneytoken", "phonetoken"}
    xai_clean = [
        t for t in xai_terms
        if t and t not in token_blacklist and len(t) >= 3 and " " not in t
        and t.lower() not in {k.lower() for k in combined_keywords}
    ]
    for term in sorted(set(xai_clean), key=len, reverse=True):
        esc_term = html.escape(term)
        # Avoid replacing inside HTML tags/attributes
        escaped = re.sub(
            rf"(?<!\w)(?![^<]*>)({re.escape(esc_term)})(?!\w)",
            r'<span class="hl-ml" title="ML Spam-Contributing Term">\1</span>',
            escaped,
            flags=re.IGNORECASE,
        )

    return escaped.replace("\n", "<br>")
