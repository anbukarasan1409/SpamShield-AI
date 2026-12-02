"""Feature extraction utilities for SpamShield AI."""

from __future__ import annotations

import re

from sklearn.feature_extraction.text import TfidfVectorizer

from config import MAX_TFIDF_FEATURES, NGRAM_RANGE

_DIGIT_RE = re.compile(r"\d")
_UPPER_RE = re.compile(r"[A-Z]")
_URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
_CURRENCY_RE = re.compile(r"[$£€₹]")


def build_tfidf_vectorizer(
    sample_count: int = 1000,
    max_features: int = MAX_TFIDF_FEATURES,
    ngram_range: tuple[int, int] = NGRAM_RANGE,
) -> TfidfVectorizer:
    """Create a configured TF-IDF vectorizer with unigrams and bigrams."""
    min_df = 2 if sample_count >= 200 else 1
    return TfidfVectorizer(
        ngram_range=ngram_range,
        max_features=max_features,
        sublinear_tf=True,
        min_df=min_df,
        strip_accents="unicode",
        token_pattern=r"(?u)\b\w\w+\b",
    )


def extract_lexical_signals(raw_text: str) -> dict[str, float | int]:
    """Compute non-ML lexical statistics for inspection and telemetry."""
    if not raw_text:
        return {
            "char_count": 0,
            "word_count": 0,
            "digit_count": 0,
            "uppercase_ratio": 0.0,
            "exclamation_count": 0,
            "currency_symbol_count": 0,
            "url_count": 0,
        }

    letters = [ch for ch in raw_text if ch.isalpha()]
    upper_count = len(_UPPER_RE.findall(raw_text))
    return {
        "char_count": len(raw_text),
        "word_count": len(raw_text.split()),
        "digit_count": len(_DIGIT_RE.findall(raw_text)),
        "uppercase_ratio": round(upper_count / len(letters), 4) if letters else 0.0,
        "exclamation_count": raw_text.count("!"),
        "currency_symbol_count": len(_CURRENCY_RE.findall(raw_text)),
        "url_count": len(_URL_RE.findall(raw_text)),
    }
