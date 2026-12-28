"""Tests for choosing the training dataset."""

from __future__ import annotations

import logging

import pytest

from ml_engine import train


def test_a_failed_download_is_logged_before_using_demo_data(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def unreachable(*_: object, **__: object) -> None:
        raise ConnectionError("dataset host unreachable")

    monkeypatch.setattr(train, "download_uci_sms_dataset", unreachable)
    with caplog.at_level(logging.WARNING):
        _, info = train.load_training_dataset(allow_download=True)

    assert info["is_demo"] is True
    assert "dataset host unreachable" in caplog.text
