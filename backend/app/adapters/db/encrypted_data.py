from __future__ import annotations

from app.adapters.db.engine import Database

_QUERIES = (
    "SELECT 1 FROM source_endpoints WHERE credentials_enc IS NOT NULL LIMIT 1",
    "SELECT 1 FROM settings WHERE encrypted = 1 LIMIT 1",
)


def has_encrypted_credentials(database: Database) -> bool:
    """True when any stored secret needs the application key to decrypt."""
    with database.read() as connection:
        return any(
            connection.exec_driver_sql(query).first() is not None
            for query in _QUERIES
        )
