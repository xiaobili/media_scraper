from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from app.domain.values.media_type import MediaType
from app.domain.values.metadata import Candidate

_ARTICLES = {"the", "a", "an"}
_PUNCTUATION_RE = re.compile(r"[^0-9a-z一-鿿]+")


def normalize_title(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = _PUNCTUATION_RE.sub(" ", text)
    words = [word for word in text.split() if word not in _ARTICLES]
    return " ".join(words)


def score_candidate(
    *,
    query_title: str,
    query_year: int | None,
    media_type: MediaType,
    candidate: Candidate,
    wanted_episode: int | None = None,
) -> float:
    query = normalize_title(query_title)
    titles = [
        normalize_title(candidate.title),
        normalize_title(candidate.original_title or ""),
    ]
    title_score = 0.0
    for title in titles:
        if not title or not query:
            continue
        if title == query:
            title_score = max(title_score, 1.0)
        elif query in title or title in query:
            title_score = max(title_score, 0.9)
        else:
            title_score = max(title_score, SequenceMatcher(None, query, title).ratio())

    year_score = 0.4
    if query_year is not None and candidate.year is not None:
        difference = abs(query_year - candidate.year)
        if difference == 0:
            year_score = 1.0
        elif difference == 1:
            year_score = 0.7
        else:
            year_score = 0.0

    episode_score = 0.5
    if wanted_episode is not None and candidate.total_episodes is not None:
        episode_score = 1.0 if 1 <= wanted_episode <= candidate.total_episodes else 0.0

    type_score = 1.0 if candidate.media_type == media_type else 0.0
    return round(
        title_score * 0.55
        + year_score * 0.20
        + episode_score * 0.15
        + type_score * 0.10,
        4,
    )
