"""Analysis through the adapter: honest results with and without a model."""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from spamshield.core.config import Settings, get_settings
from spamshield.core.health import ComponentStatus
from spamshield.detection import demo_model
from spamshield.detection.legacy import LegacyTextAnalyzer
from spamshield.detection.schemas import Channel, DetectionResult, EvidenceKind, RiskLevel
from spamshield.main import create_app

PHISHING = "URGENT! Your bank account is suspended. Verify now at http://chase-verify.xyz/login."
ORDINARY = "Hey, are we still meeting at 6pm near the coffee shop?"
DETECTIONS = "/api/v1/detections"


@pytest.fixture(scope="session")
def model_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("model") / "demo.joblib"
    demo_model.main(["--output", str(path)])
    return path


@pytest.fixture
def analyzer(model_path: Path) -> LegacyTextAnalyzer:
    return LegacyTextAnalyzer(model_path)


@pytest.fixture
def analyzer_without_model(tmp_path: Path) -> LegacyTextAnalyzer:
    return LegacyTextAnalyzer(tmp_path / "missing.joblib")


def _covered(text: str, result: DetectionResult, category: str) -> list[str]:
    return [
        text[span.start : span.end]
        for item in result.evidence
        if item.category == category
        for span in item.spans
    ]


def test_a_phishing_message_is_flagged_with_its_evidence(analyzer: LegacyTextAnalyzer) -> None:
    result = analyzer.analyze(PHISHING, Channel.SMS)
    assert result.classification == "spam"
    assert result.risk.level in {RiskLevel.HIGH, RiskLevel.CRITICAL}
    assert _covered(PHISHING, result, "urgency") == ["URGENT", "suspended", "Verify now"]
    assert _covered(PHISHING, result, "financial") == ["bank"]
    assert _covered(PHISHING, result, "link") == ["http://chase-verify.xyz/login"]
    (link,) = [item for item in result.evidence if item.category == "link"]
    assert link.flagged
    assert "top-level domain" in (link.reason or "")


def test_an_ordinary_message_is_not_flagged(analyzer: LegacyTextAnalyzer) -> None:
    result = analyzer.analyze(ORDINARY, Channel.SMS)
    assert result.classification == "legitimate"
    assert result.risk.level is RiskLevel.LOW
    assert not any(item.flagged for item in result.evidence)


def test_scores_match_the_legacy_application(analyzer: LegacyTextAnalyzer, model_path: Path) -> None:
    from ml_engine.predict import predict_message

    for text in (PHISHING, ORDINARY, "Win FREE cash now! bit.ly/free", "Docs: https://docs.python.org/3/"):
        expected = predict_message(text, save_to_db=False, model_path=model_path)
        result = analyzer.analyze(text, Channel.SMS)
        assert result.model is not None
        assert result.model.spam_probability == expected["spam_probability"]
        assert result.heuristics.score == expected["security_indicators"]["heuristic_score"]
        assert result.classification == expected["prediction"].lower()
        assert result.risk.level == expected["risk_level"].lower()


def test_the_model_is_identified_and_not_presented_as_calibrated(analyzer: LegacyTextAnalyzer) -> None:
    model = analyzer.analyze(ORDINARY, Channel.SMS).model
    assert model is not None
    assert len(model.version) == 12
    assert model.is_demo is True
    assert model.calibrated is False
    assert "demo_model" in analyzer.analyze(ORDINARY, Channel.SMS).notices


def test_email_results_say_that_the_model_ignores_the_channel(analyzer: LegacyTextAnalyzer) -> None:
    assert "channel_ignored_by_model" in analyzer.analyze(ORDINARY, Channel.EMAIL).notices
    assert "channel_ignored_by_model" not in analyzer.analyze(ORDINARY, Channel.SMS).notices


def test_without_a_model_the_rules_still_work_and_nothing_is_guessed(
    analyzer_without_model: LegacyTextAnalyzer,
) -> None:
    flagged = analyzer_without_model.analyze(PHISHING, Channel.SMS)
    assert flagged.model is None
    assert flagged.classification == "undetermined"
    assert flagged.risk.level is RiskLevel.ELEVATED
    assert "model_unavailable" in flagged.notices
    assert flagged.evidence

    ordinary = analyzer_without_model.analyze(ORDINARY, Channel.SMS)
    assert ordinary.risk.level is RiskLevel.UNKNOWN


def test_a_missing_model_is_never_trained(analyzer_without_model: LegacyTextAnalyzer, tmp_path: Path) -> None:
    analyzer_without_model.analyze(ORDINARY, Channel.SMS)
    assert analyzer_without_model.check().status is ComponentStatus.UNAVAILABLE
    assert list(tmp_path.iterdir()) == []


def test_a_model_added_later_is_picked_up(tmp_path: Path, model_path: Path) -> None:
    path = tmp_path / "later.joblib"
    analyzer = LegacyTextAnalyzer(path)
    assert analyzer.check().status is ComponentStatus.UNAVAILABLE
    path.write_bytes(model_path.read_bytes())
    assert analyzer.check().status is ComponentStatus.OK


def test_a_damaged_model_is_reported_and_not_used(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / "damaged.joblib"
    path.write_bytes(b"not a model")
    analyzer = LegacyTextAnalyzer(path)
    with caplog.at_level(logging.ERROR):
        result = analyzer.analyze(ORDINARY, Channel.SMS)
        analyzer.analyze(ORDINARY, Channel.SMS)
    assert result.model is None
    assert len([r for r in caplog.records if "could not be loaded" in r.message]) == 1


def test_positions_count_characters_not_bytes(analyzer: LegacyTextAnalyzer) -> None:
    text = "🎉 İstanbul prize"
    assert _covered(text, analyzer.analyze(text, Channel.SMS), "financial") == ["prize"]


def test_positions_refer_to_the_text_exactly_as_sent(analyzer: LegacyTextAnalyzer) -> None:
    text = "\n  urgent  "
    assert _covered(text, analyzer.analyze(text, Channel.SMS), "urgency") == ["urgent"]


def test_repeated_links_are_one_item_with_several_positions(analyzer: LegacyTextAnalyzer) -> None:
    text = "bit.ly/a then bit.ly/a"
    (link,) = [i for i in analyzer.analyze(text, Channel.SMS).evidence if i.category == "link"]
    assert [(s.start, s.end) for s in link.spans] == [(0, 8), (14, 22)]


def test_a_flood_of_links_is_cut_short_but_flagged_ones_are_kept(analyzer: LegacyTextAnalyzer) -> None:
    text = " ".join(f"a{i}.com" for i in range(500)) + " http://evil.xyz"
    result = analyzer.analyze(text, Channel.SMS)
    links = [item for item in result.evidence if item.category == "link"]
    assert len(links) == 100
    assert any(item.text == "http://evil.xyz" and item.flagged for item in links)
    assert "evidence_truncated" in result.notices


def test_a_word_repeated_thousands_of_times_does_not_inflate_the_result(analyzer: LegacyTextAnalyzer) -> None:
    result = analyzer.analyze("won " * 5_000, Channel.SMS)
    assert max(len(item.spans) for item in result.evidence) == 100
    assert "evidence_truncated" in result.notices


def test_every_item_states_where_it_came_from(analyzer: LegacyTextAnalyzer) -> None:
    result = analyzer.analyze(PHISHING, Channel.SMS)
    sources = {(item.kind, item.source) for item in result.evidence}
    assert (EvidenceKind.OBSERVED, "rules") in sources
    assert result.model is not None
    assert (EvidenceKind.MODEL, f"{result.model.name} {result.model.version}") in sources
    assert result.intelligence.status == "not_consulted"


def test_legacy_storage_is_never_touched(analyzer: LegacyTextAnalyzer) -> None:
    analyzer.analyze(PHISHING, Channel.SMS)
    import config

    assert not config.DB_PATH.exists()


def test_legacy_packages_cannot_shadow_installed_ones() -> None:
    root = str(Path(__file__).resolve().parents[2])
    assert root in sys.path
    assert sys.path.index(root) > max(i for i, p in enumerate(sys.path) if "site-packages" in p)


def test_the_demo_command_does_not_replace_an_existing_model(tmp_path: Path) -> None:
    path = tmp_path / "model.joblib"
    path.write_bytes(b"keep me")
    with pytest.raises(SystemExit):
        demo_model.main(["--output", str(path)])
    assert path.read_bytes() == b"keep me"


@pytest.fixture
def detection_client(
    migrated_database: None, clean_redis: Any, model_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    settings = Settings(model_path=model_path, detection_requests_per_minute=3)
    for module in ("main", "core.rate_limit"):
        monkeypatch.setattr(f"spamshield.{module}.get_settings", lambda: settings)
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client


@pytest.mark.services
def test_the_endpoint_returns_separate_scores(detection_client: TestClient) -> None:
    response = detection_client.post(DETECTIONS, json={"text": PHISHING})
    data = response.json()["data"]
    assert response.status_code == 200
    assert data["classification"] == "spam"
    assert 0 < data["model"]["spam_probability"] < 1
    assert 0 < data["heuristics"]["score"] <= 1
    assert data["risk"]["policy_version"]
    assert "highlighted_html" not in response.text


@pytest.mark.services
@pytest.mark.parametrize(
    "body",
    [{}, {"text": "  \n "}, {"text": "a" * 20_001}, {"text": "hi", "channel": "fax"}, {"text": "hi", "x": 1}],
)
def test_the_endpoint_rejects_invalid_input(detection_client: TestClient, body: dict[str, Any]) -> None:
    response = detection_client.post(DETECTIONS, json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.services
def test_text_that_is_not_valid_unicode_is_rejected(detection_client: TestClient) -> None:
    response = detection_client.post(
        DETECTIONS, content='{"text": "a \\ud83d b"}', headers={"content-type": "application/json"}
    )
    assert response.status_code == 422


@pytest.mark.services
def test_the_longest_message_fits_in_the_size_limit(detection_client: TestClient) -> None:
    longest = "\\ud83d\\ude00" * 20_000  # each emoji takes twelve bytes when escaped
    response = detection_client.post(
        DETECTIONS, content=f'{{"text": "{longest}"}}', headers={"content-type": "application/json"}
    )
    assert response.status_code == 200


@pytest.mark.services
def test_the_endpoint_is_rate_limited(detection_client: TestClient) -> None:
    responses = [detection_client.post(DETECTIONS, json={"text": ORDINARY}) for _ in range(4)]
    assert [r.status_code for r in responses] == [200, 200, 200, 429]
    assert responses[0].headers["ratelimit-remaining"] == "2"
    assert responses[-1].json()["error"]["code"] == "rate_limited"
    assert 1 <= int(responses[-1].headers["retry-after"]) <= 60


@pytest.mark.services
def test_message_text_is_not_logged(detection_client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger="spamshield"):
        detection_client.post(DETECTIONS, json={"text": "my pin is 4821 http://[broken"})
    assert "4821" not in caplog.text


def test_settings_point_at_the_model_the_legacy_application_trains() -> None:
    default = Settings.model_fields["model_path"].default
    assert default == Path(__file__).resolve().parents[2] / "models" / "spamshield_model.joblib"
    assert get_settings().model_path != default
