"""Adapter over the legacy detection code. The only module that may import it (ADR-0002).

It never trains or downloads a model, and never writes to the legacy database.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import shutil
import sys
import tempfile
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import joblib
import pandas as pd

from spamshield.core.config import REPOSITORY_ROOT
from spamshield.core.health import Component, ComponentStatus
from spamshield.detection.schemas import (
    Channel,
    Classification,
    DetectionResult,
    Evidence,
    EvidenceKind,
    HeuristicAssessment,
    ModelAssessment,
    Notice,
    Risk,
    RiskLevel,
    Span,
)

# Appended, not inserted, so that generic legacy names never hide installed packages.
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.append(str(REPOSITORY_ROOT))

from ml_engine import train
from ml_engine.explainability import explain_prediction
from ml_engine.predict import _compute_risk_level, analyze_security_heuristics
from ml_engine.preprocessing import clean_text
from ml_engine.urls import find_links

_POLICY_VERSION = "legacy-1"
_RULES_ONLY_ELEVATED_SCORE = 0.45  # the same threshold _compute_risk_level uses for non-spam
_MAX_ITEMS = 100
_PLACEHOLDERS = {
    "urltoken": "[link]",
    "emailtoken": "[email address]",
    "moneytoken": "[amount]",
    "phonetoken": "[phone number]",
}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _LoadedModel:
    pipeline: Any
    name: str
    version: str
    is_demo: bool


class LegacyTextAnalyzer:
    """Analyse text with the legacy rules and, when one is available, the trained model."""

    def __init__(self, model_path: Path) -> None:
        self._path = model_path
        self._lock = threading.Lock()
        self._model: _LoadedModel | None = None
        self._rejected_file: tuple[int, int] | None = None

    def check(self) -> Component:
        """Report whether a model is loaded. The service works without one."""
        status = ComponentStatus.OK if self._get_model() else ComponentStatus.UNAVAILABLE
        return Component(name="model", status=status, required=False)

    def analyze(self, text: str, channel: Channel) -> DetectionResult:
        now = datetime.now(UTC)
        rules = analyze_security_heuristics(text)
        evidence = [
            *_link_evidence(text, rules, now),
            *_keyword_evidence(text, rules["urgency_keywords"], "urgency", True, now),
            *_keyword_evidence(text, rules["financial_keywords"], "financial", True, now),
            *_keyword_evidence(text, rules["action_keywords"], "action", True, now),
            *_keyword_evidence(text, rules["brand_mentions"], "brand", False, now),
        ]
        notices: list[Notice] = []
        score: float = rules["heuristic_score"]
        assessment: ModelAssessment | None = None

        if model := self._get_model():
            cleaned = clean_text(text)
            probability = float(model.pipeline.predict_proba([cleaned])[0][1])
            is_spam = bool(model.pipeline.predict([cleaned])[0] == 1)
            label = "Spam" if is_spam else "Legitimate"
            classification = Classification.SPAM if is_spam else Classification.LEGITIMATE
            level = RiskLevel(_compute_risk_level(probability, score, label).lower())
            assessment = ModelAssessment(
                name=model.name,
                version=model.version,
                is_demo=model.is_demo,
                spam_probability=round(probability, 4),
                calibrated=False,
            )
            explanation = explain_prediction(model.pipeline, text, cleaned, label, probability)
            evidence += _model_evidence(text, explanation, model, now)
            if model.is_demo:
                notices.append(Notice.DEMO_MODEL)
            if channel is Channel.EMAIL:
                notices.append(Notice.CHANNEL_IGNORED_BY_MODEL)
        else:
            classification = Classification.UNDETERMINED
            # Rules can raise suspicion on their own, but finding nothing does not mean low risk.
            level = RiskLevel.ELEVATED if score >= _RULES_ONLY_ELEVATED_SCORE else RiskLevel.UNKNOWN
            notices.append(Notice.MODEL_UNAVAILABLE)

        evidence, truncated = _limit(evidence)
        if truncated:
            notices.append(Notice.EVIDENCE_TRUNCATED)
        return DetectionResult(
            classification=classification,
            risk=Risk(level=level, policy_version=_POLICY_VERSION),
            model=assessment,
            heuristics=HeuristicAssessment(score=score),
            evidence=evidence,
            notices=notices,
            analyzed_at=now,
        )

    def _get_model(self) -> _LoadedModel | None:
        """Load the model once. A missing or damaged file is tried again when it changes."""
        if self._model:
            return self._model
        with self._lock:
            if self._model:
                return self._model
            try:
                info = self._path.stat()
            except OSError:
                return None
            stamp = (info.st_mtime_ns, info.st_size)
            if stamp == self._rejected_file:
                return None
            try:
                self._model = _load(self._path)
            except Exception:  # unpickling can raise anything
                logger.exception("The model could not be loaded", extra={"path": str(self._path)})
                self._rejected_file = stamp
                return None
            logger.info("Model loaded", extra={"model": self._model.name, "version": self._model.version})
            return self._model


def _load(path: Path) -> _LoadedModel:
    """Load a trusted model file. joblib files can run code, so never load one from a user."""
    content = path.read_bytes()
    bundle = joblib.load(io.BytesIO(content))
    metadata = bundle["metadata"]
    return _LoadedModel(
        pipeline=bundle["pipeline"],
        name=metadata["model_name"],
        version=hashlib.sha256(content).hexdigest()[:12],
        is_demo=bool(metadata["is_demo"]),
    )


def _link_evidence(text: str, rules: dict[str, Any], now: datetime) -> list[Evidence]:
    reasons = {item["url"]: item["reasons"] for item in rules["suspicious_url_findings"]}
    spans: dict[str, list[Span]] = {}
    for link in find_links(text):
        spans.setdefault(link.text, []).append(Span(start=link.start, end=link.end))
    items = [
        Evidence(
            kind=EvidenceKind.OBSERVED,
            category="link",
            source="rules",
            text=link,
            flagged=link in reasons,
            reason=reasons.get(link),
            spans=positions,
            observed_at=now,
        )
        for link, positions in spans.items()
    ]
    return sorted(items, key=lambda item: not item.flagged)


def _keyword_evidence(
    text: str,
    keywords: Iterable[str],
    category: Literal["urgency", "financial", "action", "brand"],
    flagged: bool,
    now: datetime,
) -> list[Evidence]:
    return [
        Evidence(
            kind=EvidenceKind.OBSERVED,
            category=category,
            source="rules",
            text=keyword,
            flagged=flagged,
            spans=_find_words(text, keyword),
            observed_at=now,
        )
        for keyword in keywords
    ]


def _model_evidence(
    text: str, explanation: dict[str, Any], model: _LoadedModel, now: datetime
) -> list[Evidence]:
    return [
        Evidence(
            kind=EvidenceKind.MODEL,
            category="model_term",
            source=f"{model.name} {model.version}",
            text=" ".join(_PLACEHOLDERS.get(word, word) for word in item["term"].split()),
            flagged=False,
            weight=item["contribution"],
            spans=_find_words(text, item["term"]),
            observed_at=now,
        )
        for item in (*explanation["top_spam_terms"], *explanation["top_legit_terms"])
    ]


def _find_words(text: str, words: str) -> list[Span]:
    matches = re.finditer(rf"(?<!\w){re.escape(words)}(?!\w)", text, re.IGNORECASE)
    return [Span(start=match.start(), end=match.end()) for match in matches]


def _limit(evidence: list[Evidence]) -> tuple[list[Evidence], bool]:
    """Keep the response small. Links are sorted with flagged ones first, so those survive."""
    links = [item for item in evidence if item.category == "link"]
    kept = links[:_MAX_ITEMS] + [item for item in evidence if item.category != "link"]
    truncated = len(links) > _MAX_ITEMS
    for item in kept:
        if len(item.spans) > _MAX_ITEMS:
            item.spans = item.spans[:_MAX_ITEMS]
            truncated = True
    return kept, truncated


def train_demo_model(output: Path) -> None:
    """Train on the 70 built-in examples and write the result to `output`. Uses no network."""
    with tempfile.TemporaryDirectory() as directory:
        workspace = Path(directory)
        examples = pd.read_csv(train.ensure_demo_dataset(workspace / "demo.csv"))
        train.train_and_select_model(
            examples,
            dataset_name="Demo Fallback Dataset (70 samples)",
            dataset_source="Examples built into the application",
            is_demo=True,
            model_path=workspace / "model.joblib",
            db_path=workspace / "runs.db",
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        partial = output.with_name(f"{output.name}.partial")
        shutil.copyfile(workspace / "model.joblib", partial)
        partial.replace(output)
