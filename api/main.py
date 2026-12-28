"""FastAPI REST API for SpamShield AI threat detection and analytics."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from config import APP_NAME, APP_TAGLINE, APP_VERSION, MAX_MESSAGE_LENGTH
from database.db_manager import get_active_model_info, get_dashboard_stats, init_db
from ml_engine.predict import load_model_bundle, predict_batch, predict_message

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite and ensure the ML model bundle is ready on startup."""
    init_db()
    load_model_bundle(auto_train_if_missing=True)
    yield


app = FastAPI(
    title=f"{APP_NAME} REST API",
    description=(
        f"{APP_TAGLINE}. Provides real-time SMS/Email spam classification, "
        "explainable AI term attribution, heuristic security indicator extraction, "
        "batch scanning, and operational telemetry."
    ),
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictRequest(BaseModel):
    """Request payload for single-message threat analysis."""

    message: str = Field(..., description="SMS or Email text to classify.")
    channel: Literal["SMS", "Email"] = Field(
        default="SMS",
        description="Message channel type ('SMS' or 'Email').",
    )
    save_history: bool = Field(
        default=True,
        description="Whether to log this analysis to SQLite detection history.",
    )

    @field_validator("message")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be empty or whitespace only.")
        if len(stripped) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"Message exceeds maximum length of {MAX_MESSAGE_LENGTH} characters.")
        return stripped


class BatchPredictRequest(BaseModel):
    """Request payload for batch message threat analysis."""

    messages: list[str] = Field(..., min_length=1, max_length=500)
    channel: Literal["SMS", "Email"] = Field(default="SMS")
    save_history: bool = Field(default=True)

    @field_validator("messages")
    @classmethod
    def validate_messages(cls, items: list[str]) -> list[str]:
        if not items:
            raise ValueError("Messages list cannot be empty.")
        cleaned: list[str] = []
        for idx, msg in enumerate(items):
            if not isinstance(msg, str) or not msg.strip():
                raise ValueError(f"Message at index {idx} cannot be empty or whitespace only.")
            if len(msg.strip()) > MAX_MESSAGE_LENGTH:
                raise ValueError(f"Message at index {idx} exceeds maximum length of {MAX_MESSAGE_LENGTH}.")
            cleaned.append(msg.strip())
        return cleaned


@app.get("/health", tags=["System"])
def health_check() -> dict[str, Any]:
    """Check API, SQLite database, and ML model readiness."""
    init_db()
    try:
        bundle = load_model_bundle(auto_train_if_missing=False)
        metadata = bundle["metadata"]
        model_loaded = True
        model_name = metadata.get("model_name")
        is_demo = bool(metadata.get("is_demo", False))
    except FileNotFoundError:
        model_loaded = False
        model_name = None
        is_demo = False

    return {
        "status": "healthy" if model_loaded else "degraded",
        "service": APP_NAME,
        "version": APP_VERSION,
        "database_ready": True,
        "model_loaded": model_loaded,
        "active_model": model_name,
        "is_demo_model": is_demo,
    }


@app.get("/stats", tags=["Analytics"])
def get_stats() -> dict[str, Any]:
    """Return aggregate detection statistics and active model metrics."""
    stats = get_dashboard_stats()
    active_model = get_active_model_info()
    return {
        "detection_stats": stats,
        "active_model": {
            "model_name": active_model.get("model_name") if active_model else None,
            "dataset_name": active_model.get("dataset_name") if active_model else None,
            "is_demo": active_model.get("is_demo") if active_model else None,
            "accuracy": active_model.get("accuracy") if active_model else None,
            "precision": active_model.get("precision_score") if active_model else None,
            "recall": active_model.get("recall_score") if active_model else None,
            "f1_score": active_model.get("f1_score") if active_model else None,
            "trained_at": active_model.get("trained_at") if active_model else None,
        },
    }


@app.post("/predict", tags=["Detection"])
def predict_single(payload: PredictRequest) -> dict[str, Any]:
    """Classify a single SMS or Email message and return ML + heuristic security telemetry."""
    try:
        result = predict_message(
            text=payload.message,
            channel=payload.channel,
            source="api",
            save_to_db=payload.save_history,
        )
        return result
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Prediction failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The message could not be analysed.",
        ) from exc


@app.post("/predict/batch", tags=["Detection"])
def predict_multiple(payload: BatchPredictRequest) -> dict[str, Any]:
    """Classify a batch of SMS or Email messages in a single request."""
    try:
        results = predict_batch(
            messages=payload.messages,
            channel=payload.channel,
            source="api_batch",
            save_to_db=payload.save_history,
        )
        spam_count = sum(1 for r in results if r["is_spam"])
        return {
            "total_processed": len(results),
            "spam_count": spam_count,
            "legitimate_count": len(results) - spam_count,
            "results": results,
        }
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Batch prediction failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The batch could not be analysed.",
        ) from exc
