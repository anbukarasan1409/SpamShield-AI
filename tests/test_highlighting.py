"""Regression tests for turning untrusted message text into highlighted HTML."""

from __future__ import annotations

import html
import re
import time

import pytest
from fastapi.testclient import TestClient

from ml_engine.explainability import render_highlighted_html
from ml_engine.predict import predict_message

_OWN_MARKUP = re.compile(r'<span class="hl-(?:url|sec|ml)" title="[A-Za-z -]+">|</span>|<br>')


def _visible_text(rendered: str) -> str:
    """Remove the application's own markup. Anything left that looks like a tag is a leak."""
    return _OWN_MARKUP.sub(lambda m: "\n" if m.group() == "<br>" else "", rendered)


@pytest.mark.parametrize(
    "message",
    [
        r"see http://example.com/\074b\076 now",
        r"see http://example.com/\path now",
        r"see http://example.com/\9 now",
        r"see http://example.com/\g<0> now",
        "see http://example.com/?a=1&b=2 <b>urgent</b>",
        "urgent <script>alert(1)</script> prize\nclaim now",
        "span class title urgent http://example.com/span",
    ],
)
def test_message_text_survives_highlighting_unchanged(message: str) -> None:
    rendered = predict_message(message, save_to_db=False)["highlighted_html"]
    visible = _visible_text(rendered)
    assert "<" not in visible
    assert html.unescape(visible) == message


def test_each_kind_of_match_is_marked() -> None:
    rendered = render_highlighted_html(
        raw_text="Urgent prize at http://a.example today",
        xai_terms=["today"],
        security_keywords=["urgent", "prize"],
        urls_found=["http://a.example"],
    )
    assert '<span class="hl-sec" title="Heuristic Security Indicator">Urgent</span>' in rendered
    assert '<span class="hl-sec" title="Heuristic Security Indicator">prize</span>' in rendered
    assert '<span class="hl-url" title="Detected URL">http://a.example</span>' in rendered
    assert '<span class="hl-ml" title="ML Spam-Contributing Term">today</span>' in rendered


def test_matches_never_nest() -> None:
    rendered = render_highlighted_html(
        raw_text="http://a.example/prize http://a.example",
        xai_terms=["example"],
        security_keywords=["prize"],
        urls_found=["http://a.example", "http://a.example/prize"],
    )
    assert re.findall(r">([^<]+)</span>", rendered) == ["http://a.example/prize", "http://a.example"]


def test_long_messages_are_analysed_in_linear_time() -> None:
    """Quadratic matching took about 0.8 s at this length; linear matching takes a few milliseconds."""
    message = ("urgent prize claim free cash now " + ". " * 10_000)[:20_000]
    predict_message(message, save_to_db=False)  # warm caches
    started = time.perf_counter()
    predict_message(message, save_to_db=False)
    assert time.perf_counter() - started < 0.25


def test_api_analyses_a_message_with_a_backslash_link(api_client: TestClient) -> None:
    response = api_client.post(
        "/predict", json={"message": r"see http://example.com/\path", "save_history": False}
    )
    assert response.status_code == 200


def test_api_does_not_return_internal_error_text(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(**_: object) -> None:
        raise RuntimeError("secret path /srv/model.joblib")

    monkeypatch.setattr("api.main.predict_message", fail)
    monkeypatch.setattr("api.main.predict_batch", fail)
    single = api_client.post("/predict", json={"message": "hello"})
    batch = api_client.post("/predict/batch", json={"messages": ["hello"]})
    for response in (single, batch):
        assert response.status_code == 500
        assert "secret" not in response.text
