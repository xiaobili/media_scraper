from __future__ import annotations

from pathlib import Path

import httpx
import respx
from fastapi.testclient import TestClient

from app.adapters.db.engine import Database
from app.adapters.db.repositories.provider_cache import ProviderCacheRepository
from app.adapters.providers.tmdb import TmdbProvider
from app.clock import now_ms
from app.domain.values.media_type import MediaType


def make_cache(tmp_path: Path) -> tuple[ProviderCacheRepository, Database]:
    database = Database(f"sqlite+pysqlite:///{tmp_path / 'cache.db'}")
    database.initialize()
    return ProviderCacheRepository(database), database


def test_cache_roundtrip_expiry_and_clear(tmp_path: Path) -> None:
    cache, database = make_cache(tmp_path)
    now = now_ms()

    cache.set(
        provider="tmdb",
        cache_key="search:show",
        language="zh-CN",
        payload={"results": [1]},
        ttl_seconds=60,
        now_ms=now,
    )

    assert cache.get(
        provider="tmdb", cache_key="search:show", language="zh-CN", now_ms=now
    ) == {"results": [1]}
    assert (
        cache.get(
            provider="tmdb",
            cache_key="search:show",
            language="zh-CN",
            now_ms=now + 61_000,
        )
        is None
    )
    assert cache.clear("tmdb") == 1
    database.close()


@respx.mock
def test_tmdb_provider_reuses_cached_search(tmp_path: Path) -> None:
    cache, database = make_cache(tmp_path)
    route = respx.get("https://api.themoviedb.org/3/search/tv").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 1,
                        "name": "Show",
                        "original_name": "Show",
                        "first_air_date": "2008-01-20",
                    }
                ]
            },
        )
    )
    with httpx.Client() as client:
        provider = TmdbProvider(
            api_key="key",
            bearer_token=None,
            base_url="https://api.themoviedb.org/3",
            image_base_url="https://image.tmdb.org/t/p/",
            language="zh-CN",
            fallback_language="en-US",
            client=client,
            cache=cache,
        )
        first = provider.search("Show", MediaType.TV, 2008, "zh-CN")
        second = provider.search("Show", MediaType.TV, 2008, "zh-CN")

    assert len(first) == len(second) == 1
    assert route.call_count == 1
    database.close()


def test_cache_clear_api(admin_client: TestClient) -> None:
    now = now_ms()
    admin_client.app.state.provider_cache.set(
        provider="bangumi",
        cache_key="detail:1",
        language="raw",
        payload={"id": 1},
        ttl_seconds=60,
        now_ms=now,
    )

    response = admin_client.post("/api/v1/cache/clear", json={})

    assert response.status_code == 200, response.text
    assert response.json()["data"]["cleared"] == 1
