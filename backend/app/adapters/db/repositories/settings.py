from __future__ import annotations

import base64
import json

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.adapters.db.engine import Database
from app.adapters.secrets import SecretCipher


class SettingsRepository:
    """Persisted key/value settings, with optional AES-GCM encryption."""

    def __init__(self, database: Database, cipher: SecretCipher) -> None:
        self._db = database
        self._cipher = cipher

    def get_all(self) -> dict[str, str]:
        with self._db.read() as connection:
            rows = connection.execute(
                text("SELECT key, value_json, encrypted FROM settings")
            ).mappings().all()
        values: dict[str, str] = {}
        for row in rows:
            value = self._decode(row)
            if value is not None:
                values[str(row["key"])] = value
        return values

    def apply(
        self,
        *,
        values: dict[str, tuple[str, bool]],
        deletes: list[str],
        now_ms: int,
    ) -> None:
        with self._db.write() as connection:
            for key, (value, encrypted) in values.items():
                value_json = self._encode(value, encrypted)
                connection.execute(
                    text(
                        "INSERT INTO settings "
                        "(key, value_json, encrypted, updated_at_ms) "
                        "VALUES (:key, :value_json, :encrypted, :now_ms) "
                        "ON CONFLICT(key) DO UPDATE SET "
                        "value_json = excluded.value_json, "
                        "encrypted = excluded.encrypted, "
                        "updated_at_ms = excluded.updated_at_ms"
                    ),
                    {
                        "key": key,
                        "value_json": value_json,
                        "encrypted": int(encrypted),
                        "now_ms": now_ms,
                    },
                )
            for key in deletes:
                connection.execute(
                    text("DELETE FROM settings WHERE key = :key"),
                    {"key": key},
                )

    def _encode(self, value: str, encrypted: bool) -> str:
        if encrypted:
            blob = self._cipher.encrypt_json({"value": value})
            return json.dumps(base64.b64encode(blob).decode("ascii"))
        return json.dumps(value, ensure_ascii=False)

    def _decode(self, row: RowMapping) -> str | None:
        try:
            raw = json.loads(row["value_json"])
        except (TypeError, ValueError):
            return None
        if not isinstance(raw, str):
            return None
        if not bool(row["encrypted"]):
            return raw
        try:
            blob = base64.b64decode(raw)
            decoded = self._cipher.decrypt_json(blob)
        except Exception:
            return None
        value = decoded.get("value")
        return value if isinstance(value, str) else None
