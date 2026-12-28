"""Regression tests for finding and assessing links in message text."""

from __future__ import annotations

import time

import pytest

from ml_engine.predict import analyze_security_heuristics, predict_batch, predict_message


def _suspicious(text: str) -> list[str]:
    return [item["url"] for item in analyze_security_heuristics(text)["suspicious_url_findings"]]


@pytest.mark.parametrize("ending", [".", ",", "!", "?", ";", ":", "...", "”", "*", "]", ".”"])
def test_punctuation_after_a_link_does_not_hide_a_risky_domain(ending: str) -> None:
    assert _suspicious(f"Log in at http://evil.xyz{ending}") == ["http://evil.xyz"]


def test_a_fully_qualified_host_is_assessed_like_the_plain_one() -> None:
    assert _suspicious("Log in at http://evil.xyz./login") == ["http://evil.xyz./login"]


@pytest.mark.parametrize(
    ("text", "url"),
    [
        ("You won! Claim via bit.ly/win-5000", "bit.ly/win-5000"),
        ("Verify at chase-verify.xyz/login now", "chase-verify.xyz/login"),
        ("Verify at chase-verify.xyz now", "chase-verify.xyz"),
        ("Open (tinyurl.com/abc) today", "tinyurl.com/abc"),
        ("BIT.LY/WIN", "BIT.LY/WIN"),
    ],
)
def test_links_without_a_scheme_are_assessed(text: str, url: str) -> None:
    assert _suspicious(text) == [url]


def test_ordinary_links_without_a_scheme_are_listed_but_not_flagged() -> None:
    result = analyze_security_heuristics("Docs are on example.com and example.org/help.")
    assert result["urls_found"] == ["example.com", "example.org/help"]
    assert result["suspicious_url_findings"] == []


@pytest.mark.parametrize(
    "text",
    [
        "Meet at 5.30pm, i.e. after work.",
        "Total is 1.50/month or 3.14 overall",
        "Edit main.py, README.md and archive.zip please",
        "Thanks.See you tomorrow",
        "Write to someone@example.com or first.last@mail.example.xyz",
        "w.r.t. the plan, e.g. lunch",
        "Finished lunch.Work resumes at 2.Top job",
        "About 250.ml of water",
    ],
)
def test_ordinary_text_is_not_mistaken_for_a_link(text: str) -> None:
    assert analyze_security_heuristics(text)["urls_found"] == []


def test_a_link_without_a_scheme_is_not_called_unencrypted() -> None:
    assert _suspicious("An apple pie recipe: example.com/pie") == []


@pytest.mark.parametrize("url", ["http://[abc", "http://[::1", "http://example.com\u2100evil"])
def test_a_malformed_link_is_reported_instead_of_rejected(url: str) -> None:
    findings = analyze_security_heuristics(f"see {url} now")["suspicious_url_findings"]
    assert [item["url"] for item in findings] == [url]
    assert "malformed" in findings[0]["reasons"].lower()


def test_a_bracketed_ipv6_link_is_kept_whole() -> None:
    result = analyze_security_heuristics("see http://[2001:db8::1]")
    assert result["urls_found"] == ["http://[2001:db8::1]"]


def test_one_malformed_link_does_not_fail_the_batch() -> None:
    results = predict_batch(["hello there", "see http://[abc", "ok bye"], save_to_db=False)
    assert len(results) == 3


@pytest.mark.parametrize(
    "message",
    [
        " ".join(f"http://a{i}.io" for i in range(2_000))[:20_000],
        " ".join(f"b{i}.io" for i in range(4_000))[:20_000],
        "a." * 10_000,
        "a-" * 10_000,
        "a@" * 10_000,
    ],
    ids=["many links", "many bare links", "dots", "hyphens", "at signs"],
)
def test_hostile_input_is_analysed_quickly(message: str) -> None:
    predict_message("warm up", save_to_db=False)
    started = time.perf_counter()
    predict_message(message, save_to_db=False)
    assert time.perf_counter() - started < 0.25
