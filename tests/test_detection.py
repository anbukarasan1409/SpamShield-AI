"""Integration and unit tests for ML training, detection, database, and FastAPI."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from config import DB_PATH, MODEL_PATH
from database.db_manager import (
    clear_detection_history,
    get_dashboard_stats,
    get_detection_history,
    init_db,
    log_bulk_detections,
    log_detection,
)
from ml_engine.predict import (
    analyze_security_heuristics,
    load_model_bundle,
    predict_batch,
    predict_message,
)


@pytest.fixture(scope="module")
def isolated_env(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Provide the trained demo model and an empty SQLite database."""
    db_file = tmp_path_factory.mktemp("spamshield_test") / "test_spamshield.db"
    init_db(db_file)
    return MODEL_PATH, db_file


def test_suite_never_uses_the_working_copy_state() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    assert repo_root not in MODEL_PATH.parents
    assert repo_root not in DB_PATH.parents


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


def test_api_reports_a_loaded_model(api_client: TestClient) -> None:
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["database_ready"] is True
    assert health.json()["model_loaded"] is True
    assert health.json()["is_demo_model"] is True

    assert "detection_stats" in api_client.get("/stats").json()


def test_api_classifies_a_single_message(api_client: TestClient) -> None:
    response = api_client.post(
        "/predict",
        json={
            "message": "URGENT! Claim your $5000 lottery prize now at http://prize-claim.xyz",
            "channel": "SMS",
            "save_history": False,
        },
    )
    assert response.status_code == 200
    assert response.json()["prediction"] == "Spam"
    assert 0.0 <= response.json()["spam_probability"] <= 1.0


def test_api_rejects_blank_messages(api_client: TestClient) -> None:
    assert api_client.post("/predict", json={"message": "   "}).status_code == 422


def test_api_classifies_a_batch(api_client: TestClient) -> None:
    response = api_client.post(
        "/predict/batch",
        json={
            "messages": ["See you at 5pm for coffee", "Win FREE cash now! Click http://bit.ly/free-cash"],
            "channel": "SMS",
            "save_history": False,
        },
    )
    assert response.status_code == 200
    assert response.json()["total_processed"] == 2
