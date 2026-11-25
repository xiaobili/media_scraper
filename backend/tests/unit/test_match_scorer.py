from __future__ import annotations

from app.domain.services.match_scorer import normalize_title, score_candidate
from app.domain.values.media_type import MediaType
from app.domain.values.metadata import Candidate


def candidate(
    title: str = "Breaking Bad",
    original: str | None = "Breaking Bad",
    year: int | None = 2008,
    media_type: MediaType = MediaType.TV,
    total_episodes: int | None = 62,
) -> Candidate:
    return Candidate(
        provider="tmdb",
        subject_id="1396",
        media_type=media_type,
        title=title,
        original_title=original,
        year=year,
        total_episodes=total_episodes,
    )


def test_normalize_title_removes_articles_and_punctuation() -> None:
    assert normalize_title("The.Breaking_Bad!") == "breaking bad"
    assert normalize_title("绝命毒师") == "绝命毒师"


def test_exact_title_and_year_score_high() -> None:
    score = score_candidate(
        query_title="Breaking Bad",
        query_year=2008,
        media_type=MediaType.TV,
        candidate=candidate(),
        wanted_episode=1,
    )

    assert score >= 0.9


def test_wrong_year_lowers_score() -> None:
    exact = score_candidate(
        query_title="Breaking Bad",
        query_year=2008,
        media_type=MediaType.TV,
        candidate=candidate(),
    )
    wrong = score_candidate(
        query_title="Breaking Bad",
        query_year=1999,
        media_type=MediaType.TV,
        candidate=candidate(),
    )

    assert wrong < exact


def test_type_mismatch_lowers_score() -> None:
    correct = score_candidate(
        query_title="Breaking Bad",
        query_year=2008,
        media_type=MediaType.TV,
        candidate=candidate(),
    )
    wrong = score_candidate(
        query_title="Breaking Bad",
        query_year=2008,
        media_type=MediaType.ANIME,
        candidate=candidate(),
    )

    assert wrong < correct


def test_chinese_title_matches() -> None:
    score = score_candidate(
        query_title="绝命毒师",
        query_year=2008,
        media_type=MediaType.TV,
        candidate=candidate(title="绝命毒师", original="Breaking Bad"),
    )

    assert score >= 0.8
