"""Text preprocessing, validation, and dataset normalization for SpamShield AI."""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Iterable

import pandas as pd

from config import LABEL_COLUMN_ALIASES, MAX_MESSAGE_LENGTH, MESSAGE_COLUMN_ALIASES

# Built-in fallback English stopwords (augmented with NLTK stopwords when available)
_FALLBACK_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "been", "by", "for", "from",
        "has", "have", "he", "her", "his", "i", "in", "is", "it", "its", "me",
        "my", "of", "on", "or", "our", "she", "that", "the", "their", "them",
        "they", "this", "to", "us", "was", "we", "were", "with", "you", "your",
    }
)

_URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
# The lookbehind lets matching start only once per run of characters, which keeps it linear.
_EMAIL_PATTERN = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_PATTERN = re.compile(r"(?:\+?\d[\d\s\-().]{6,}\d)")
_CURRENCY_PATTERN = re.compile(r"(?:[$£€₹]\s?\d+(?:[.,]\d+)?|\b\d+(?:[.,]\d+)?\s?(?:usd|eur|gbp|inr)\b)", re.IGNORECASE)
_PUNCT_PATTERN = re.compile(r"[^\w\s]")
_WHITESPACE_PATTERN = re.compile(r"\s+")

_SPAM_LABEL_VALUES = frozenset({"spam", "1", "true", "yes", "phishing", "malicious", "scam", "junk"})
_HAM_LABEL_VALUES = frozenset({"ham", "0", "false", "no", "legitimate", "legit", "safe", "normal"})


def get_stopwords() -> frozenset[str]:
    """Return NLTK English stopwords if installed locally, otherwise fallback set."""
    try:
        from nltk.corpus import stopwords

        words = set(stopwords.words("english"))
        # Preserve urgency/action negation cues where helpful, or keep standard set
        return frozenset(words)
    except Exception:
        return _FALLBACK_STOPWORDS


def validate_message_text(text: str | None) -> str:
    """Validate and normalize raw user input text, raising ValueError if empty."""
    if text is None or not isinstance(text, str):
        raise ValueError("Message input must be a non-empty string.")
    stripped = text.strip()
    if not stripped:
        raise ValueError("Message input cannot be empty or whitespace only.")
    if len(stripped) > MAX_MESSAGE_LENGTH:
        raise ValueError(f"Message exceeds maximum allowed length of {MAX_MESSAGE_LENGTH} characters.")
    return stripped


def clean_text(
    text: str,
    remove_stopwords: bool = False,
    preserve_semantic_tokens: bool = True,
) -> str:
    """Clean and normalize SMS/Email text while preserving predictive signal.

    Steps:
    1. Decode HTML entities and normalize Unicode NFKC.
    2. Lowercase text.
    3. Optionally replace URLs, emails, phones, and currency amounts with semantic tokens.
    4. Remove unnecessary punctuation and collapse whitespace.
    5. Optionally filter stopwords.
    """
    if not isinstance(text, str):
        return ""

    normalized = html.unescape(text)
    normalized = unicodedata.normalize("NFKC", normalized).lower().strip()
    if not normalized:
        return ""

    if preserve_semantic_tokens:
        normalized = _URL_PATTERN.sub(" urltoken ", normalized)
        normalized = _EMAIL_PATTERN.sub(" emailtoken ", normalized)
        normalized = _CURRENCY_PATTERN.sub(" moneytoken ", normalized)
        normalized = _PHONE_PATTERN.sub(" phonetoken ", normalized)

    normalized = _PUNCT_PATTERN.sub(" ", normalized)
    normalized = _WHITESPACE_PATTERN.sub(" ", normalized).strip()

    if remove_stopwords and normalized:
        sw = get_stopwords()
        tokens = [tok for tok in normalized.split() if tok not in sw]
        return " ".join(tokens)

    return normalized


def tokenize_text(text: str) -> list[str]:
    """Tokenize cleaned text using NLTK word_tokenize when available, else regex split."""
    cleaned = clean_text(text)
    if not cleaned:
        return []
    try:
        from nltk.tokenize import word_tokenize

        return word_tokenize(cleaned)
    except Exception:
        return cleaned.split()


def batch_clean_texts(texts: Iterable[str]) -> list[str]:
    """Clean an iterable of messages consistently."""
    return [clean_text(t if isinstance(t, str) else str(t or "")) for t in texts]


def normalize_labels(series: pd.Series) -> pd.Series:
    """Map common binary spam/ham label representations to 1 (Spam) and 0 (Legitimate)."""
    mapped: list[int] = []
    for raw in series:
        val = str(raw).strip().lower()
        if val in _SPAM_LABEL_VALUES:
            mapped.append(1)
        elif val in _HAM_LABEL_VALUES:
            mapped.append(0)
        else:
            raise ValueError(
                f"Unsupported label value '{raw}'. Expected values such as spam/ham, 1/0, or legitimate/phishing."
            )
    return pd.Series(mapped, index=series.index, dtype="int64")


def normalize_dataset_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Detect common message and label columns and return a standardized DataFrame."""
    if df is None or df.empty:
        raise ValueError("Uploaded dataset is empty.")

    lower_map = {str(col).strip().lower(): col for col in df.columns}

    msg_col = next((lower_map[alias] for alias in MESSAGE_COLUMN_ALIASES if alias in lower_map), None)
    lbl_col = next((lower_map[alias] for alias in LABEL_COLUMN_ALIASES if alias in lower_map), None)

    if msg_col is None or lbl_col is None:
        # Fallback: if there are exactly 2 columns, infer label vs message by unique count / average string length
        if len(df.columns) >= 2:
            col_a, col_b = df.columns[0], df.columns[1]
            unique_a = df[col_a].dropna().astype(str).nunique()
            unique_b = df[col_b].dropna().astype(str).nunique()
            if unique_a <= 5 and unique_b > unique_a:
                lbl_col, msg_col = col_a, col_b
            elif unique_b <= 5 and unique_a > unique_b:
                lbl_col, msg_col = col_b, col_a

    if msg_col is None or lbl_col is None:
        raise ValueError(
            "Could not identify message and label columns. "
            "Include columns such as ('message', 'label'), ('text', 'category'), or ('v2', 'v1')."
        )

    cleaned_df = df[[msg_col, lbl_col]].copy()
    cleaned_df.columns = ["message", "label"]
    cleaned_df = cleaned_df.dropna(subset=["message", "label"])
    cleaned_df["message"] = cleaned_df["message"].astype(str).str.strip()
    cleaned_df = cleaned_df[cleaned_df["message"] != ""].reset_index(drop=True)
    cleaned_df["target"] = normalize_labels(cleaned_df["label"])
    return cleaned_df
