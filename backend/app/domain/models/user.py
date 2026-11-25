from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class User:
    id: int
    username: str
    created_at_ms: int


@dataclass(frozen=True, slots=True)
class UserCredentials:
    user: User
    password_hash: str
