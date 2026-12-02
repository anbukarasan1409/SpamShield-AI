"""Prediction engine combining ML classification with distinct heuristic threat indicators."""

from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import joblib

from config import (
    BRAND_IMPERSONATION_TOKENS,
    FINANCIAL_SCAM_KEYWORDS,
    MODEL_PATH,
    SUSPICIOUS_ACTION_KEYWORDS,
    SUSPICIOUS_TLDS,
    URGENCY_KEYWORDS,
    URL_SHORTENER_DOMAINS,
)
from database.db_manager import log_bulk_detections, log_detection
from ml_engine.explainability import explain_prediction, render_highlighted_html
from ml_engine.feature_extraction import extract_lexical_signals
from ml_engine.preprocessing import clean_text, validate_message_text
from ml_engine.train import train_default_model

_URL_EXTRACT_RE = re.compile(
    r"(?:https?://[^\s<>'\"()]+|www\.[^\s<>'\"()]+)",
    re.IGNORECASE,
)
_IP_HOST_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")

_CACHE_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, Any] = {
    "path": None,
    "mtime": None,
    "bundle": None,
}


def load_model_bundle(
    model_path: Path = MODEL_PATH,
    auto_train_if_missing: bool = True,
) -> dict[str, Any]:
    """Load the Joblib model bundle, auto-reloading if the file changed on disk."""
    resolved = Path(model_path)
    if not resolved.exists():
        if not auto_train_if_missing:
            raise FileNotFoundError(f"Trained model not found at {resolved}")
        train_default_model(allow_download=True, model_path=resolved)

    current_mtime = resolved.stat().st_mtime
    with _CACHE_LOCK:
        if (
            _MODEL_CACHE["bundle"] is None
            or _MODEL_CACHE["path"] != str(resolved)
            or _MODEL_CACHE["mtime"] != current_mtime
        ):
            _MODEL_CACHE["bundle"] = joblib.load(resolved)
            _MODEL_CACHE["path"] = str(resolved)
            _MODEL_CACHE["mtime"] = current_mtime
        return _MODEL_CACHE["bundle"]


def invalidate_model_cache() -> None:
    """Clear in-memory model cache after retraining."""
    with _CACHE_LOCK:
        _MODEL_CACHE["bundle"] = None
        _MODEL_CACHE["path"] = None
        _MODEL_CACHE["mtime"] = None


def _match_keywords(text_lower: str, keyword_list: tuple[str, ...]) -> list[str]:
    """Find whole-phrase keyword matches in lowercased text."""
    found: list[str] = []
    for kw in keyword_list:
        pattern = rf"(?<!\w){re.escape(kw.lower())}(?!\w)"
        if re.search(pattern, text_lower):
            found.append(kw)
    return found


def analyze_security_heuristics(raw_text: str) -> dict[str, Any]:
    """Evaluate cybersecurity heuristic indicators separately from the ML model.

    Crucially, detecting a URL alone does NOT mark a message as malicious; it inspects
    domain patterns (IP literal hosts, shorteners, high-risk TLDs, punycode, @-tricks,
    and brand impersonation tokens).
    """
    text_lower = raw_text.lower()

    urls_found = list(dict.fromkeys(_URL_EXTRACT_RE.findall(raw_text)))
    suspicious_url_findings: list[dict[str, str]] = []
    informational_urls: list[str] = []

    for raw_url in urls_found:
        normalized_url = raw_url if raw_url.lower().startswith(("http://", "https://")) else f"http://{raw_url}"
        parsed = urlparse(normalized_url)
        host = (parsed.hostname or "").lower()
        reasons: list[str] = []

        if _IP_HOST_RE.match(host):
            reasons.append("Direct IP address URL instead of domain name")
        if host in URL_SHORTENER_DOMAINS:
            reasons.append(f"URL shortener domain ({host}) obscures final destination")
        if any(host.endswith(tld) for tld in SUSPICIOUS_TLDS):
            reasons.append("High-risk or commonly abused top-level domain")
        if "xn--" in host:
            reasons.append("Punycode/IDN domain (potential homograph attack)")
        if "@" in parsed.netloc:
            reasons.append("Embedded '@' credential/redirect trick in URL")
        if host.count(".") >= 3:
            reasons.append("Excessive subdomain depth")
        if normalized_url.startswith("http://") and any(
            brand in text_lower for brand in BRAND_IMPERSONATION_TOKENS
        ):
            reasons.append("Unencrypted HTTP link paired with brand reference")

        if reasons:
            suspicious_url_findings.append({"url": raw_url, "host": host, "reasons": "; ".join(reasons)})
        else:
            informational_urls.append(raw_url)

    urgency_hits = _match_keywords(text_lower, URGENCY_KEYWORDS)
    financial_hits = _match_keywords(text_lower, FINANCIAL_SCAM_KEYWORDS)
    action_hits = _match_keywords(text_lower, SUSPICIOUS_ACTION_KEYWORDS)
    brand_hits = _match_keywords(text_lower, BRAND_IMPERSONATION_TOKENS)

    all_flagged = list(dict.fromkeys(urgency_hits + financial_hits + action_hits))

    # Compute transparent heuristic score (0.0 to 1.0) purely for security telemetry
    heuristic_points = (
        min(len(urgency_hits) * 0.18, 0.36)
        + min(len(financial_hits) * 0.18, 0.36)
        + min(len(action_hits) * 0.12, 0.24)
        + min(len(suspicious_url_findings) * 0.30, 0.45)
        + (0.10 if (brand_hits and (urgency_hits or suspicious_url_findings)) else 0.0)
    )
    heuristic_score = round(min(heuristic_points, 1.0), 4)

    if suspicious_url_findings:
        url_assessment = "Suspicious domain pattern(s) detected"
    elif informational_urls:
        url_assessment = "URL present — no suspicious domain patterns detected (informational only)"
    else:
        url_assessment = "No URLs detected"

    return {
        "urls_found": urls_found,
        "informational_urls": informational_urls,
        "suspicious_url_findings": suspicious_url_findings,
        "url_assessment": url_assessment,
        "urgency_keywords": urgency_hits,
        "financial_keywords": financial_hits,
        "action_keywords": action_hits,
        "brand_mentions": brand_hits,
        "all_flagged_keywords": all_flagged,
        "heuristic_score": heuristic_score,
        "lexical_signals": extract_lexical_signals(raw_text),
    }


def _compute_risk_level(spam_probability: float, heuristic_score: float, prediction: str) -> str:
    """Combine ML probability and heuristic telemetry into an operational risk tier."""
    if prediction == "Spam":
        if spam_probability >= 0.85 or (spam_probability >= 0.70 and heuristic_score >= 0.35):
            return "Critical"
        if spam_probability >= 0.65:
            return "High"
        return "Elevated"
    if heuristic_score >= 0.45:
        return "Elevated"
    return "Low"


def predict_message(
    text: str,
    channel: str = "SMS",
    source: str = "single",
    save_to_db: bool = True,
    model_path: Path = MODEL_PATH,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Analyze a single SMS or Email message using ML + distinct heuristic threat indicators."""
    validated_text = validate_message_text(text)
    normalized_channel = "Email" if str(channel).strip().lower() == "email" else "SMS"

    bundle = load_model_bundle(model_path=model_path)
    pipeline = bundle["pipeline"]
    metadata = bundle["metadata"]

    cleaned = clean_text(validated_text)
    probs = pipeline.predict_proba([cleaned])[0]
    legit_prob = float(probs[0])
    spam_prob = float(probs[1])
    pred_idx = int(pipeline.predict([cleaned])[0])

    prediction = "Spam" if pred_idx == 1 else "Legitimate"
    confidence = spam_prob if pred_idx == 1 else legit_prob

    security_indicators = analyze_security_heuristics(validated_text)
    explanation = explain_prediction(
        pipeline=pipeline,
        raw_text=validated_text,
        cleaned_text=cleaned,
        prediction_label=prediction,
        spam_probability=spam_prob,
    )
    highlighted_html = render_highlighted_html(
        raw_text=validated_text,
        xai_terms=explanation["highlighted_terms"],
        security_keywords=security_indicators["all_flagged_keywords"],
        urls_found=security_indicators["urls_found"],
    )

    risk_level = _compute_risk_level(
        spam_probability=spam_prob,
        heuristic_score=security_indicators["heuristic_score"],
        prediction=prediction,
    )

    result: dict[str, Any] = {
        "channel": normalized_channel,
        "raw_text": validated_text,
        "cleaned_text": cleaned,
        "prediction": prediction,
        "is_spam": pred_idx == 1,
        "spam_probability": round(spam_prob, 4),
        "legitimate_probability": round(legit_prob, 4),
        "confidence_score": round(confidence, 4),
        "risk_level": risk_level,
        "model_name": metadata["model_name"],
        "model_is_demo": bool(metadata.get("is_demo", False)),
        "ml_analysis": {
            "prediction": prediction,
            "spam_probability": round(spam_prob, 4),
            "legitimate_probability": round(legit_prob, 4),
            "confidence_score": round(confidence, 4),
            "model_name": metadata["model_name"],
        },
        "security_indicators": security_indicators,
        "explanation": explanation,
        "highlighted_html": highlighted_html,
    }

    if save_to_db:
        record_id = log_detection(result, source=source, db_path=db_path)
        result["record_id"] = record_id

    return result


def predict_batch(
    messages: list[str],
    channel: str = "SMS",
    source: str = "bulk",
    save_to_db: bool = True,
    model_path: Path = MODEL_PATH,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Run prediction and heuristic analysis over a batch of messages."""
    if not messages:
        raise ValueError("Batch input cannot be empty.")

    validated_list = [validate_message_text(m) for m in messages]
    normalized_channel = "Email" if str(channel).strip().lower() == "email" else "SMS"

    bundle = load_model_bundle(model_path=model_path)
    pipeline = bundle["pipeline"]
    metadata = bundle["metadata"]

    cleaned_list = [clean_text(m) for m in validated_list]
    prob_matrix = pipeline.predict_proba(cleaned_list)
    preds = pipeline.predict(cleaned_list)

    results: list[dict[str, Any]] = []
    for raw_msg, cleaned_msg, probs, pred_idx in zip(validated_list, cleaned_list, prob_matrix, preds):
        legit_prob = float(probs[0])
        spam_prob = float(probs[1])
        pred_int = int(pred_idx)
        prediction = "Spam" if pred_int == 1 else "Legitimate"
        confidence = spam_prob if pred_int == 1 else legit_prob

        security_indicators = analyze_security_heuristics(raw_msg)
        explanation = explain_prediction(
            pipeline=pipeline,
            raw_text=raw_msg,
            cleaned_text=cleaned_msg,
            prediction_label=prediction,
            spam_probability=spam_prob,
        )
        risk_level = _compute_risk_level(
            spam_probability=spam_prob,
            heuristic_score=security_indicators["heuristic_score"],
            prediction=prediction,
        )

        results.append(
            {
                "channel": normalized_channel,
                "raw_text": raw_msg,
                "cleaned_text": cleaned_msg,
                "prediction": prediction,
                "is_spam": pred_int == 1,
                "spam_probability": round(spam_prob, 4),
                "legitimate_probability": round(legit_prob, 4),
                "confidence_score": round(confidence, 4),
                "risk_level": risk_level,
                "model_name": metadata["model_name"],
                "model_is_demo": bool(metadata.get("is_demo", False)),
                "ml_analysis": {
                    "prediction": prediction,
                    "spam_probability": round(spam_prob, 4),
                    "legitimate_probability": round(legit_prob, 4),
                    "confidence_score": round(confidence, 4),
                    "model_name": metadata["model_name"],
                },
                "security_indicators": security_indicators,
                "explanation": explanation,
            }
        )

    if save_to_db and results:
        log_bulk_detections(results, source=source, db_path=db_path)

    return results
