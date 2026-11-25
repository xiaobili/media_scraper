from __future__ import annotations

import httpx
import respx

from app.adapters.providers.tmdb import TmdbProvider
from app.domain.values.media_type import MediaType


def make_provider(client: httpx.Client) -> TmdbProvider:
    return TmdbProvider(
        api_key="test-key",
        bearer_token=None,
        base_url="https://api.themoviedb.org/3",
        image_base_url="https://image.tmdb.org/t/p/",
        language="zh-CN",
        fallback_language="en-US",
        client=client,
    )


@respx.mock
def test_tmdb_search_maps_candidate() -> None:
    respx.get("https://api.themoviedb.org/3/search/tv").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 1396,
                        "name": "绝命毒师",
                        "original_name": "Breaking Bad",
                        "first_air_date": "2008-01-20",
                        "poster_path": "/poster.jpg",
                        "overview": "一名高中化学教师……",
                        "popularity": 123.4,
                        "vote_average": 8.9,
                    }
                ]
            },
        )
    )

    with httpx.Client() as client:
        candidates = make_provider(client).search(
            "Breaking Bad", MediaType.TV, 2008, "zh-CN"
        )

    assert len(candidates) == 1
    item = candidates[0]
    assert item.subject_id == "1396"
    assert item.title == "绝命毒师"
    assert item.original_title == "Breaking Bad"
    assert item.year == 2008
    assert item.poster_url == "https://image.tmdb.org/t/p/w500/poster.jpg"


@respx.mock
def test_tmdb_get_series_maps_seasons_and_episodes() -> None:
    respx.get("https://api.themoviedb.org/3/tv/1396").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": 1396,
                "name": "绝命毒师",
                "original_name": "Breaking Bad",
                "overview": "简介",
                "first_air_date": "2008-01-20",
                "status": "Ended",
                "vote_average": 8.9,
                "vote_count": 1000,
                "genres": [{"name": "剧情"}],
                "networks": [{"name": "AMC"}],
                "external_ids": {"imdb_id": "tt0903747"},
                "poster_path": "/poster.jpg",
                "backdrop_path": "/backdrop.jpg",
                "number_of_seasons": 1,
                "number_of_episodes": 2,
                "seasons": [
                    {
                        "id": 3572,
                        "season_number": 1,
                        "name": "第 1 季",
                        "overview": "第一季",
                        "air_date": "2008-01-20",
                    }
                ],
            },
        )
    )
    respx.get("https://api.themoviedb.org/3/tv/1396/season/1").mock(
        return_value=httpx.Response(
            200,
            json={
                "episodes": [
                    {
                        "id": 62085,
                        "episode_number": 1,
                        "name": "试播集",
                        "overview": "第一集",
                        "air_date": "2008-01-20",
                        "runtime": 58,
                        "still_path": "/still1.jpg",
                        "vote_average": 8.8,
                    },
                    {
                        "id": 62086,
                        "episode_number": 2,
                        "name": "猫入袋中",
                        "air_date": "2008-01-27",
                        "runtime": 48,
                    },
                ]
            },
        )
    )
    respx.get("https://api.themoviedb.org/3/tv/1396/aggregate_credits").mock(
        return_value=httpx.Response(
            200,
            json={
                "cast": [
                    {
                        "name": "Bryan Cranston",
                        "order": 0,
                        "roles": [{"character": "Walter White"}],
                    }
                ]
            },
        )
    )

    with httpx.Client() as client:
        metadata = make_provider(client).get_series("1396", "zh-CN")

    assert metadata.title == "绝命毒师"
    assert metadata.premiered_date == "2008-01-20"
    assert metadata.external_ids == {"tmdb": "1396", "imdb": "tt0903747"}
    assert len(metadata.seasons) == 1
    assert metadata.seasons[0].season_number == 1
    assert len(metadata.seasons[0].episodes) == 2
    assert metadata.seasons[0].episodes[0].title == "试播集"
    assert metadata.seasons[0].episodes[0].runtime_minutes == 58
    assert metadata.actors[0].name == "Bryan Cranston"
    assert metadata.actors[0].role == "Walter White"
