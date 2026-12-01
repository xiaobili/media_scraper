from __future__ import annotations

from typing import Literal, cast

from pydantic import BaseModel, Field

from app.api.schemas.enums import AuthMode, SourceType
from app.domain.models.source import SourceEndpoint
from app.domain.values.capabilities import Capabilities


class CapabilitiesOut(BaseModel):
    can_list: bool
    can_write: bool
    can_upload: bool
    driver: str
    checked_at_ms: int | None
    reason: str | None

    @classmethod
    def from_capabilities(cls, capabilities: Capabilities) -> CapabilitiesOut:
        return cls(
            can_list=capabilities.can_list,
            can_write=capabilities.can_write,
            can_upload=capabilities.can_upload,
            driver=capabilities.driver,
            checked_at_ms=capabilities.checked_at_ms,
            reason=capabilities.reason,
        )


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    type: Literal["local", "openlist"]
    base_path: str | None = None
    base_url: str | None = None
    auth_mode: Literal["token", "password"] | None = None
    username: str | None = None
    token: str | None = None
    password: str | None = None
    strm_base_url: str | None = None
    strm_url_template: str | None = None


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    base_path: str | None = None
    base_url: str | None = None
    auth_mode: Literal["token", "password"] | None = None
    username: str | None = None
    token: str | None = None
    password: str | None = None
    strm_base_url: str | None = None
    strm_url_template: str | None = None


class SourceOut(BaseModel):
    id: int
    name: str
    type: SourceType
    base_path: str | None
    base_url: str | None
    auth_mode: AuthMode | None
    username: str | None
    capabilities: CapabilitiesOut
    writable: bool
    last_checked_at_ms: int | None
    last_error: str | None
    created_at_ms: int
    updated_at_ms: int
    strm_base_url: str | None
    strm_url_template: str | None

    @classmethod
    def from_domain(cls, source: SourceEndpoint) -> SourceOut:
        return cls(
            id=source.id,
            name=source.name,
            type=cast(SourceType, source.type),
            base_path=source.base_path,
            base_url=source.base_url,
            auth_mode=cast(AuthMode | None, source.auth_mode),
            username=source.username,
            capabilities=CapabilitiesOut.from_capabilities(source.capabilities),
            writable=source.writable,
            last_checked_at_ms=source.last_checked_at_ms,
            last_error=source.last_error,
            created_at_ms=source.created_at_ms,
            updated_at_ms=source.updated_at_ms,
            strm_base_url=source.strm_base_url,
            strm_url_template=source.strm_url_template,
        )


class SourceTestOut(BaseModel):
    ok: bool
    message: str
    capabilities: CapabilitiesOut


class PreflightRequest(BaseModel):
    root_path: str | None = None


class PreflightOut(BaseModel):
    writable: bool
    message: str
    capabilities: CapabilitiesOut


class StrmTestRequest(BaseModel):
    path: str = Field(min_length=1)


class StrmTestOut(BaseModel):
    url: str
    reachable: bool
    status_code: int | None
    error: str | None
