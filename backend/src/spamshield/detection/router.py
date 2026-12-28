"""Endpoints for analysing messages."""

from __future__ import annotations

from typing import Protocol

from fastapi import APIRouter, Depends

from spamshield.core.rate_limit import limit_detections
from spamshield.core.responses import Envelope, ErrorEnvelope, ok
from spamshield.detection.schemas import Channel, DetectionRequest, DetectionResult


class TextAnalyzer(Protocol):
    def analyze(self, text: str, channel: Channel) -> DetectionResult: ...


def build_router(analyzer: TextAnalyzer) -> APIRouter:
    router = APIRouter(prefix="/detections", tags=["Detections"])

    @router.post(
        "",
        dependencies=[Depends(limit_detections)],
        responses={413: {"model": ErrorEnvelope}, 429: {"model": ErrorEnvelope}},
    )
    def create_detection(request: DetectionRequest) -> Envelope[DetectionResult]:
        """Analyse one message. The text is not stored or logged, and links are not opened."""
        return ok(analyzer.analyze(request.text, request.channel))

    return router
