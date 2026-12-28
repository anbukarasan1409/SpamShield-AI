"""The detection result. Each kind of score stays in its own field."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

MAX_TEXT_LENGTH = 20_000


def _require_content(text: str) -> str:
    if not text.strip():
        raise ValueError("Enter some text to analyse")
    return text


class Channel(StrEnum):
    SMS = "sms"
    EMAIL = "email"


class DetectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: Annotated[str, Field(max_length=MAX_TEXT_LENGTH), AfterValidator(_require_content)]
    channel: Channel = Channel.SMS


class Classification(StrEnum):
    SPAM = "spam"
    LEGITIMATE = "legitimate"
    UNDETERMINED = "undetermined"


class RiskLevel(StrEnum):
    UNKNOWN = "unknown"
    LOW = "low"
    ELEVATED = "elevated"
    HIGH = "high"
    CRITICAL = "critical"


class Risk(BaseModel):
    """The overall level, and the version of the rules that combined the inputs."""

    level: RiskLevel
    policy_version: str


class ModelAssessment(BaseModel):
    """What the machine learning model predicted."""

    name: str
    version: str = Field(description="Start of the SHA-256 checksum of the model file.")
    is_demo: bool = Field(description="True for the 70-message demo model, which is not fit for real use.")
    spam_probability: float
    calibrated: bool = Field(description="False means the value ranks messages but is not a true frequency.")


class HeuristicAssessment(BaseModel):
    """How strongly the hand-written rules matched, from 0 to 1. This is not a probability."""

    score: float


class IntelligenceAssessment(BaseModel):
    """External intelligence. No provider is connected yet, so nothing was looked up."""

    status: Literal["not_consulted"] = "not_consulted"


class EvidenceKind(StrEnum):
    OBSERVED = "observed"
    MODEL = "model"
    EXTERNAL = "external"
    ANALYST = "analyst"


class Span(BaseModel):
    """A position in the submitted text, counted in Unicode code points, end exclusive.

    JavaScript strings count UTF-16 units, so clients must convert before slicing.
    """

    start: int
    end: int


class Evidence(BaseModel):
    kind: EvidenceKind
    category: Literal["link", "urgency", "financial", "action", "brand", "model_term"]
    source: str
    text: str
    flagged: bool = Field(description="True if a rule treats this as suspicious.")
    reason: str | None = None
    weight: float | None = Field(
        default=None, description="Model terms only. Above zero points to spam, below zero to legitimate."
    )
    spans: list[Span] = []
    observed_at: AwareDatetime


class Notice(StrEnum):
    """Limits of this result that the user should know about."""

    MODEL_UNAVAILABLE = "model_unavailable"
    DEMO_MODEL = "demo_model"
    CHANNEL_IGNORED_BY_MODEL = "channel_ignored_by_model"
    EVIDENCE_TRUNCATED = "evidence_truncated"


class DetectionResult(BaseModel):
    classification: Classification
    risk: Risk
    model: ModelAssessment | None
    heuristics: HeuristicAssessment
    intelligence: IntelligenceAssessment = IntelligenceAssessment()
    evidence: list[Evidence]
    notices: list[Notice]
    analyzed_at: datetime
