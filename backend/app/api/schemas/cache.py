from __future__ import annotations

from pydantic import BaseModel


class CacheClearRequest(BaseModel):
    provider: str | None = None


class CacheClearOut(BaseModel):
    cleared: int
