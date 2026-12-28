"""Find links in message text. Links are only ever parsed, never opened."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from config import (
    LINK_TLDS_REQUIRING_PATH,
    LINK_TLDS_WITHOUT_PATH,
    URL_SHORTENER_DOMAINS,
)

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_LINK_RE = re.compile(
    rf"""
    (?P<explicit>(?:https?://|www\.)[^\s<>'"()]+)
    |
    (?<![\w@./:%+-])                        # not inside an address, path or longer name
    (?P<host>(?:{_LABEL}\.)+(?P<tld>[a-z]{{2,24}}))
    (?![\w@-]|\.\w)
    (?P<rest>(?::\d{{1,5}})?(?:[/?\#][^\s<>'"()]*)?)
    """,
    re.IGNORECASE | re.VERBOSE,
)
_TRAILING_PUNCTUATION = frozenset(".,;:!?*…'\"’”»]}")


@dataclass(frozen=True)
class Link:
    """A link as it appears in the text, with its position and normalised host."""

    text: str
    start: int
    host: str
    netloc: str
    malformed: bool = False

    @property
    def end(self) -> int:
        return self.start + len(self.text)


def find_links(text: str) -> list[Link]:
    """Return every link in reading order, including repeated ones."""
    links: list[Link] = []
    for match in _LINK_RE.finditer(text):
        if match["explicit"] is None and not _is_plausible_bare_link(match):
            continue
        candidate = _strip_trailing_punctuation(match.group())
        if candidate.lower() in {"http://", "https://", "www"}:
            continue
        links.append(_parse(candidate, match.start()))
    return links


def _is_plausible_bare_link(match: re.Match[str]) -> bool:
    """Tell `bit.ly/x` and `evil.xyz` apart from `report.zip` and `lunch.Work`."""
    host, tld = match["host"].lower(), match["tld"].lower()
    if host in URL_SHORTENER_DOMAINS:
        return True
    if not any(char.isalpha() for char in host.removesuffix(tld)):
        return False
    if tld in LINK_TLDS_WITHOUT_PATH:
        return True
    return tld in LINK_TLDS_REQUIRING_PATH and match["rest"].startswith("/")


def _strip_trailing_punctuation(candidate: str) -> str:
    """Drop sentence punctuation, but keep the bracket that closes an IPv6 host."""
    end = len(candidate)
    while end and candidate[end - 1] in _TRAILING_PUNCTUATION:
        if candidate[end - 1] == "]" and candidate.count("[", 0, end) >= candidate.count("]", 0, end):
            break
        end -= 1
    return candidate[:end]


def _parse(candidate: str, start: int) -> Link:
    has_scheme = candidate.lower().startswith(("http://", "https://"))
    try:
        parts = urlsplit(candidate if has_scheme else f"http://{candidate}")
        host = (parts.hostname or "").rstrip(".")
    except ValueError:
        return Link(candidate, start, host="", netloc="", malformed=True)
    return Link(candidate, start, host=host, netloc=parts.netloc)
