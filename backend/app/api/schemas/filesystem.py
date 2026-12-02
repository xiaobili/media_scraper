from __future__ import annotations

from pydantic import BaseModel

from app.adapters.storage.base import StorageEntry


class EntryOut(BaseModel):
    name: str
    path: str
    is_dir: bool

    @classmethod
    def from_entry(cls, entry: StorageEntry) -> EntryOut:
        return cls(name=entry.name, path=entry.path, is_dir=entry.is_dir)
