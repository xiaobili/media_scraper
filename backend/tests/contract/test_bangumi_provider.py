from __future__ import annotations

import httpx
import respx

from app.adapters.providers.bangumi import BangumiProvider
from app.domain.values.media_type import MediaType


def make_provider(client: httpx.Client) -> BangumiProvider:
    return BangumiProvider(
        base_url="https://api.bgm.tv/v0",
        user_agent="media-scraper-test/0.1 (test@example.com)",
        client=client,
    )


@respx.mock
def test_bangumi_search_maps_chinese_title() -> None:
    route = respx.post("https://api.bgm.tv/v0/search/subjects").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": 253,
                        "name": "カウボーイビバップ",
                        "name_cn": "星际牛仔",
                        "date": "1998-04-03",
                        "summary": "简介",
                        "images": {"large": "https://lain.bgm.tv/large.jpg"},
                        "eps": 26,
                        "rating": {"score": 9.1},
                    }
                ]
            },
        )
    )

    with httpx.Client() as client:
        candidates = make_provider(client).search(
            "星际牛仔", MediaType.ANIME, None, "zh-CN"
        )

    assert len(candidates) == 1
    assert candidates[0].title == "星际牛仔"
    assert candidates[0].original_title == "カウボーイビバップ"
    assert candidates[0].year == 1998
    assert route.calls[0].request.headers["User-Agent"].startswith("media-scraper-test")


@respx.mock
def test_bangumi_get_series_maps_main_and_special_episodes() -> None:
    respx.get("https://api.bgm.tv/v0/subjects/253").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": 253,
                "name": "カウボーイビバップ",
                "name_cn": "星际牛仔",
                "summary": "简介",
                "date": "1998-04-03",
                "eps": 2,
                "images": {"large": "https://lain.bgm.tv/large.jpg"},
                "rating": {"score": 9.1, "total": 5000},
                "tags": [{"name": "科幻"}],
            },
        )
    )
    respx.get("https://api.bgm.tv/v0/episodes").mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "total": 2,
                    "limit": 200,
                    "offset": 0,
                    "data": [
                        {
                            "id": 1,
                            "type": 0,
                            "name": "Asteroid Blues",
                            "name_cn": "小行星布鲁斯",
                            "sort": 1.0,
                            "ep": 1.0,
                            "airdate": "1998-04-03",
                            "duration_seconds": 1500,
                        },
                        {
                            "id": 2,
                            "type": 0,
                            "name": "Stray Dog Strut",
                            "sort": 2.0,
                            "ep": 2.0,
                            "airdate": "1998-04-10",
                        },
                    ],
                },
            ),
            httpx.Response(
                200,
                json={
                    "total": 1,
                    "limit": 200,
                    "offset": 0,
                    "data": [
                        {
                            "id": 3,
                            "type": 1,
                            "name": "Special",
                            "sort": 1.0,
                            "ep": 1.0,
                        }
                    ],
                },
            ),
        ]
    )

    with httpx.Client() as client:
        metadata = make_provider(client).get_series("253", "zh-CN")

    assert metadata.title == "星际牛仔"
    assert metadata.original_title == "カウボーイビバップ"
    assert metadata.rating == 9.1
    assert metadata.genres == ("科幻",)
    assert [season.season_number for season in metadata.seasons] == [1, 0]
    main = metadata.seasons[0]
    assert len(main.episodes) == 2
    assert main.episodes[0].title == "小行星布鲁斯"
    assert main.episodes[0].runtime_minutes == 25
    specials = metadata.seasons[1]
    assert specials.episodes[0].episode_number == 1
