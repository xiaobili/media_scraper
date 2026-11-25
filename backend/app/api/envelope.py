from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ApiResponse[T](BaseModel):
    code: int = Field(default=0, examples=[0])
    data: T


class PagedData[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class ErrorResponse(BaseModel):
    code: int = Field(examples=[40101])
    message: str = Field(examples=["未登录或会话已失效"])
    detail: Any | None = None
