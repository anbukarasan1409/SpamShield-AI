"""Explainable AI (XAI) term attribution for SpamShield AI predictions."""

from __future__ import annotations

import html
import re
from collections.abc import Iterator
from typing import Any

import numpy as np
from sklearn.pipeline import Pipeline

from ml_engine.urls import find_links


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


_SPAN_OPENING_TAGS = {
    "url": '<span class="hl-url" title="Detected URL">',
    "security": '<span class="hl-sec" title="Heuristic Security Indicator">',
    "model": '<span class="hl-ml" title="ML Spam-Contributing Term">',
}
_SEMANTIC_TOKENS = frozenset({"urltoken", "emailtoken", "moneytoken", "phonetoken"})


def find_highlight_spans(
    raw_text: str,
    xai_terms: list[str],
    security_keywords: list[str],
    urls_found: list[str],
) -> list[tuple[int, int, str]]:
    """Return sorted, non-overlapping (start, end, kind) positions within the original text.

    Links take precedence over security keywords, which take precedence over model terms.
    """
    keywords = {k.lower() for k in security_keywords if len(k) >= 2}
    model_terms = {
        term
        for term in xai_terms
        if len(term) >= 3 and " " not in term and term not in _SEMANTIC_TOKENS and term.lower() not in keywords
    }
    wanted_urls = set(urls_found)
    candidates = [
        *((link.start, link.end, "url") for link in find_links(raw_text) if link.text in wanted_urls),
        *((m.start(), m.end(), "security") for m in _find_whole_words(raw_text, keywords)),
        *((m.start(), m.end(), "model") for m in _find_whole_words(raw_text, model_terms)),
    ]

    taken = bytearray(len(raw_text))
    spans: list[tuple[int, int, str]] = []
    for start, end, kind in candidates:
        if any(taken[start:end]):
            continue
        taken[start:end] = b"\x01" * (end - start)
        spans.append((start, end, kind))
    return sorted(spans)


def _find_whole_words(raw_text: str, terms: set[str]) -> Iterator[re.Match[str]]:
    """Match any of the terms as whole words, preferring longer phrases."""
    if not terms:
        return iter(())
    alternatives = "|".join(re.escape(term) for term in sorted(terms, key=len, reverse=True))
    return re.finditer(rf"(?<!\w)(?:{alternatives})(?!\w)", raw_text, re.IGNORECASE)


def render_highlighted_html(
    raw_text: str,
    xai_terms: list[str],
    security_keywords: list[str],
    urls_found: list[str],
) -> str:
    """Render the message as safe HTML with links, security keywords and model terms marked.

    Positions are found in the original text first. Every piece of text is then escaped
    exactly once as it is written out, so message content can never become markup.
    """
    pieces: list[str] = []
    position = 0
    for start, end, kind in find_highlight_spans(raw_text, xai_terms, security_keywords, urls_found):
        pieces += [
            html.escape(raw_text[position:start]),
            _SPAN_OPENING_TAGS[kind],
            html.escape(raw_text[start:end]),
            "</span>",
        ]
        position = end
    pieces.append(html.escape(raw_text[position:]))
    return "".join(pieces).replace("\n", "<br>")
