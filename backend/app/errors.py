from __future__ import annotations

from typing import Any


class OperationCancelled(Exception):
    """Raised when a running task observes a cancellation request."""


class AppError(Exception):
    """Base class for errors that map to the public error envelope."""

    code: int = 50001
    status_code: int = 500
    default_message: str = "内部错误"

    def __init__(
        self,
        message: str | None = None,
        detail: Any | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.detail = detail
        super().__init__(self.message)


class ValidationError(AppError):
    code = 40001
    status_code = 400
    default_message = "参数校验失败"


class AuthenticationError(AppError):
    code = 40101
    status_code = 401
    default_message = "未登录或会话已失效"


class PermissionDenied(AppError):
    code = 40301
    status_code = 403
    default_message = "无权限执行该操作"


class NotFound(AppError):
    code = 40401
    status_code = 404
    default_message = "资源不存在"


class Conflict(AppError):
    code = 40901
    status_code = 409
    default_message = "资源状态冲突"


class LibraryRootOverlap(AppError):
    code = 40902
    status_code = 409
    default_message = "库根路径与已有媒体库重叠"


class RateLimited(AppError):
    code = 42901
    status_code = 429
    default_message = "请求过于频繁"


class ProviderError(AppError):
    code = 42201
    status_code = 422
    default_message = "元数据源返回错误"


class StorageError(AppError):
    code = 50002
    status_code = 502
    default_message = "媒体源操作失败"


class InternalError(AppError):
    code = 50001
    status_code = 500
    default_message = "内部错误"
