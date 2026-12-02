"""Integration and unit tests for ML training, detection, database, and FastAPI."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from api.main import (
    BatchPredictRequest,
    PredictRequest,
    get_stats,
    health_check,
    predict_multiple,
    predict_single,
)
from config import MODEL_PATH
from database.db_manager import (
    clear_detection_history,
    get_active_model_info,
    get_dashboard_stats,
    get_detection_history,
    init_db,
    log_bulk_detections,
    log_detection,
)
from ml_engine.predict import (
    analyze_security_heuristics,
    invalidate_model_cache,
    load_model_bundle,
    predict_batch,
    predict_message,
)
from ml_engine.train import ensure_demo_dataset, train_and_select_model


@pytest.fixture(scope="module")
def isolated_env(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Provide a module-scoped trained model and SQLite DB for fast isolated tests."""
    tmp_path = tmp_path_factory.mktemp("spamshield_test")
    db_file = tmp_path / "test_spamshield.db"
    init_db(db_file)

    if MODEL_PATH.exists():
        # Reuse existing trained model artifact without retraining
        return MODEL_PATH, db_file

    demo_csv = ensure_demo_dataset(tmp_path / "demo.csv")
    df = pd.read_csv(demo_csv)
    model_file = tmp_path / "test_model.joblib"
    invalidate_model_cache()
    train_and_select_model(
        df=df,
        dataset_name="Test Demo Dataset",
        dataset_source="pytest fixture",
        is_demo=True,
        model_path=model_file,
        db_path=db_file,
    )
    return model_file, db_file


def test_model_loading_and_metadata(isolated_env: tuple[Path, Path]) -> None:
    model_file, _ = isolated_env
    bundle = load_model_bundle(model_path=model_file, auto_train_if_missing=False)
    assert "pipeline" in bundle
    assert "metadata" in bundle
    assert bundle["metadata"]["model_name"] in {"Logistic Regression", "Multinomial Naive Bayes"}


def test_valid_spam_and_legitimate_predictions(isolated_env: tuple[Path, Path]) -> None:
    model_file, db_file = isolated_env

    spam_res = predict_message(
        text="URGENT! Your bank account is suspended. Claim your $1000 prize now at http://bit.ly/claim-now",
        channel="SMS",
        save_to_db=True,
        model_path=model_file,
        db_path=db_file,
    )
    assert spam_res["prediction"] == "Spam"
    assert spam_res["spam_probability"] > 0.5
    assert spam_res["security_indicators"]["urls_found"]
    assert spam_res["security_indicators"]["suspicious_url_findings"]
    assert spam_res["explanation"]["summary"]

    legit_res = predict_message(
        text="Hey, are we still meeting at 6pm near the coffee shop? Let me know when you arrive.",
        channel="SMS",
        save_to_db=True,
        model_path=model_file,
        db_path=db_file,
    )
    assert legit_res["prediction"] == "Legitimate"
    assert legit_res["legitimate_probability"] > 0.5


def test_benign_url_is_not_automatically_flagged_as_spam(isolated_env: tuple[Path, Path]) -> None:
    model_file, db_file = isolated_env
    msg = "Here is the official Python documentation I mentioned earlier: https://docs.python.org/3/"
    res = predict_message(
        text=msg,
        channel="Email",
        save_to_db=False,
        model_path=model_file,
        db_path=db_file,
    )
    sec = res["security_indicators"]
    assert "https://docs.python.org/3/" in sec["urls_found"]
    assert sec["suspicious_url_findings"] == []
    assert sec["informational_urls"] == ["https://docs.python.org/3/"]
    assert res["prediction"] == "Legitimate"


def test_invalid_empty_input_raises_value_error(isolated_env: tuple[Path, Path]) -> None:
    model_file, db_file = isolated_env
    with pytest.raises(ValueError):
        predict_message(text="   ", model_path=model_file, db_path=db_file)
    with pytest.raises(ValueError):
        predict_batch(messages=[], model_path=model_file, db_path=db_file)


def test_heuristic_security_indicators_detection() -> None:
    sec = analyze_security_heuristics(
        "Final warning: Verify your PayPal OTP immediately at http://192.168.1.50/verify"
    )
    assert "final warning" in sec["urgency_keywords"]
    assert "otp" in sec["financial_keywords"]
    assert len(sec["suspicious_url_findings"]) == 1
    assert sec["heuristic_score"] > 0.3


def test_database_operations_crud(isolated_env: tuple[Path, Path], tmp_path: Path) -> None:
    model_file, _ = isolated_env
    db_file = tmp_path / "crud_isolated.db"
    init_db(db_file)
    sample = predict_message(
        text="Congratulations! You won a free gift card! Click here immediately!",
        channel="Email",
        save_to_db=False,
        model_path=model_file,
        db_path=db_file,
    )
    row_id = log_detection(sample, source="pytest", db_path=db_file)
    assert row_id > 0

    inserted = log_bulk_detections([sample, sample], source="pytest_bulk", db_path=db_file)
    assert inserted == 2

    rows = get_detection_history(limit=10, prediction="Spam", channel="Email", db_path=db_file)
    assert len(rows) == 3

    stats = get_dashboard_stats(db_path=db_file)
    assert stats["total_analyzed"] == 3
    assert stats["spam_detected"] == 3

    removed = clear_detection_history(db_path=db_file)
    assert removed == 3
    assert get_dashboard_stats(db_path=db_file)["total_analyzed"] == 0


def test_fastapi_endpoints() -> None:
    health_data = health_check()
    assert health_data["database_ready"] is True
    assert health_data["model_loaded"] is True

    stats_data = get_stats()
    assert "detection_stats" in stats_data

    pred_data = predict_single(
        PredictRequest(
            message="URGENT! Claim your $5000 lottery prize now at http://prize-claim.xyz",
            channel="SMS",
            save_history=False,
        )
    )
    assert pred_data["prediction"] in {"Spam", "Legitimate"}
    assert 0.0 <= pred_data["spam_probability"] <= 1.0

    with pytest.raises(ValidationError):
        PredictRequest(message="   ", channel="SMS")

    batch_data = predict_multiple(
        BatchPredictRequest(
            messages=[
                "See you at 5pm for coffee",
                "Win FREE cash now! Click http://bit.ly/free-cash",
            ],
            channel="SMS",
            save_history=False,
        )
    )
    assert batch_data["total_processed"] == 2
