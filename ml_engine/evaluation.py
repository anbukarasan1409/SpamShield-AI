"""Model evaluation and comparison metrics for SpamShield AI."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def evaluate_model(
    y_true: Any,
    y_pred: Any,
    y_prob: Any | None = None,
) -> dict[str, Any]:
    """Compute classification metrics, confusion matrix, and classification report."""
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    report = classification_report(
        y_true,
        y_pred,
        labels=[0, 1],
        target_names=["Legitimate", "Spam"],
        output_dict=True,
        zero_division=0,
    )

    roc_auc = None
    if y_prob is not None and len(np.unique(y_true)) > 1:
        try:
            roc_auc = round(float(roc_auc_score(y_true, y_prob)), 4)
        except Exception:
            roc_auc = None

    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": roc_auc,
        "confusion_matrix": cm,
        "classification_report": report,
    }


def select_best_model(candidates: dict[str, dict[str, Any]]) -> str:
    """Select the top-performing model using validation F1-score, then recall, then accuracy."""
    if not candidates:
        raise ValueError("No candidate model results provided for comparison.")

    def _score_key(model_name: str) -> tuple[float, float, float]:
        metrics = candidates[model_name]["selection_metrics"]
        return (
            float(metrics.get("f1_score", 0.0)),
            float(metrics.get("recall", 0.0)),
            float(metrics.get("accuracy", 0.0)),
        )

    return max(candidates.keys(), key=_score_key)
