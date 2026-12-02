"""Unit tests for text preprocessing, validation, and dataset normalization."""

from __future__ import annotations

import pandas as pd
import pytest

from ml_engine.preprocessing import (
    batch_clean_texts,
    clean_text,
    normalize_dataset_columns,
    normalize_labels,
    tokenize_text,
    validate_message_text,
)


def test_clean_text_removes_punctuation_and_normalizes_whitespace() -> None:
    raw = "  HELLO!!!   Are we   meeting   at 5:00pm???  "
    cleaned = clean_text(raw, preserve_semantic_tokens=False)
    assert cleaned == "hello are we meeting at 5 00pm"


def test_clean_text_replaces_urls_and_currency_with_semantic_tokens() -> None:
    raw = "Claim $500 now at https://example.com/claim or email test@example.com!"
    cleaned = clean_text(raw, preserve_semantic_tokens=True)
    assert "urltoken" in cleaned
    assert "moneytoken" in cleaned
    assert "emailtoken" in cleaned


def test_validate_message_text_rejects_empty_and_whitespace() -> None:
    with pytest.raises(ValueError):
        validate_message_text("")
    with pytest.raises(ValueError):
        validate_message_text("    \n\t  ")
    with pytest.raises(ValueError):
        validate_message_text(None)


def test_validate_message_text_trims_valid_input() -> None:
    assert validate_message_text("  Valid message text  ") == "Valid message text"


def test_tokenize_text_and_batch_clean() -> None:
    tokens = tokenize_text("Meeting tomorrow at noon!")
    assert "meeting" in tokens
    assert "tomorrow" in tokens

    cleaned_list = batch_clean_texts(["First   message!", "Second... message?"])
    assert cleaned_list == ["first message", "second message"]


def test_normalize_dataset_columns_supports_common_schemas() -> None:
    df_uci = pd.DataFrame({"v1": ["ham", "spam"], "v2": ["See you at lunch", "FREE cash prize!"]})
    norm_uci = normalize_dataset_columns(df_uci)
    assert list(norm_uci["target"]) == [0, 1]
    assert list(norm_uci["message"]) == ["See you at lunch", "FREE cash prize!"]

    df_custom = pd.DataFrame(
        {"category": ["legitimate", "phishing"], "text": ["Project update attached", "Verify bank OTP now"]}
    )
    norm_custom = normalize_dataset_columns(df_custom)
    assert list(norm_custom["target"]) == [0, 1]


def test_normalize_labels_rejects_unknown_label() -> None:
    with pytest.raises(ValueError):
        normalize_labels(pd.Series(["spam", "unknown_class"]))
