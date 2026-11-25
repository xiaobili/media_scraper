from __future__ import annotations

from pydantic import BaseModel, Field

from app.domain.models.user import User


class SetupRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=256)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class AuthStatusOut(BaseModel):
    setup_required: bool
    auth_disabled: bool
    version: str


class UserOut(BaseModel):
    id: int
    username: str
    created_at_ms: int

    @classmethod
    def from_user(cls, user: User) -> UserOut:
        return cls(id=user.id, username=user.username, created_at_ms=user.created_at_ms)


class AuthData(BaseModel):
    user: UserOut
    csrf_token: str
    auth_disabled: bool
