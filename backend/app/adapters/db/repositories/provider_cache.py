from __future__ import annotations

import json

from sqlalchemy import text

from app.adapters.db.engine import Database


class ProviderCacheRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    def get(
        self,
        *,
        provider: str,
        cache_key: str,
        language: str,
        now_ms: int,
    ) -> dict[str, object] | None:
        with self._db.read() as connection:
            row = connection.execute(
                text(
                    "SELECT payload_json FROM provider_cache "
                    "WHERE provider = :provider AND cache_key = :cache_key "
                    "AND language = :language AND expires_at_ms > :now_ms"
                ),
                {
                    "provider": provider,
                    "cache_key": cache_key,
                    "language": language,
                    "now_ms": now_ms,
                },
            ).first()
        if row is None:
            return None
        try:
            payload = json.loads(row[0])
        except (TypeError, ValueError):
            return None
        return payload if isinstance(payload, dict) else None

    def set(
        self,
        *,
        provider: str,
        cache_key: str,
        language: str,
        payload: dict[str, object],
        ttl_seconds: int,
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            connection.execute(
                text(
                    "INSERT INTO provider_cache "
                    "(provider, cache_key, language, payload_json, fetched_at_ms, "
                    "expires_at_ms) "
                    "VALUES (:provider, :cache_key, :language, :payload_json, "
                    ":now_ms, :expires_at_ms) "
                    "ON CONFLICT(provider, cache_key, language) DO UPDATE SET "
                    "payload_json = excluded.payload_json, "
                    "fetched_at_ms = excluded.fetched_at_ms, "
                    "expires_at_ms = excluded.expires_at_ms"
                ),
                {
                    "provider": provider,
                    "cache_key": cache_key,
                    "language": language,
                    "payload_json": json.dumps(payload, ensure_ascii=False),
                    "now_ms": now_ms,
                    "expires_at_ms": now_ms + ttl_seconds * 1000,
                },
            )

    def clear(self, provider: str | None = None) -> int:
        with self._db.write() as connection:
            if provider is None:
                result = connection.execute(text("DELETE FROM provider_cache"))
            else:
                result = connection.execute(
                    text("DELETE FROM provider_cache WHERE provider = :provider"),
                    {"provider": provider},
                )
        return int(result.rowcount or 0)

    def clear_expired(self, now_ms: int) -> int:
        with self._db.write() as connection:
            result = connection.execute(
                text("DELETE FROM provider_cache WHERE expires_at_ms <= :now_ms"),
                {"now_ms": now_ms},
            )
        return int(result.rowcount or 0)
