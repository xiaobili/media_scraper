from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

from app.adapters.db.repositories.sessions import SessionRepository
from app.adapters.db.repositories.users import UserRepository
from app.adapters.security import PasswordService
from app.clock import now_ms
from app.config import Settings
from app.domain.models.session import SessionRecord
from app.domain.models.user import User
from app.errors import AuthenticationError, Conflict, RateLimited, ValidationError


@dataclass(frozen=True, slots=True)
class AuthSession:
    user: User
    session: SessionRecord
    disabled: bool = False


class LoginRateLimiter:
    """In-process sliding-window limiter keyed by client IP and username."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._failures: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: tuple[str, str], now: float) -> deque[float]:
        bucket = self._failures[key]
        cutoff = now - self._window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def is_blocked(self, client_ip: str, username: str) -> bool:
        key = (client_ip, username)
        with self._lock:
            bucket = self._prune(key, time.monotonic())
            return len(bucket) >= self._max_attempts

    def record_failure(self, client_ip: str, username: str) -> None:
        key = (client_ip, username)
        with self._lock:
            bucket = self._prune(key, time.monotonic())
            bucket.append(time.monotonic())

    def clear(self, client_ip: str, username: str) -> None:
        with self._lock:
            self._failures.pop((client_ip, username), None)


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        passwords: PasswordService,
        settings: Settings,
        clock: Callable[[], int] = now_ms,
        limiter: LoginRateLimiter | None = None,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._passwords = passwords
        self._settings = settings
        self._clock = clock
        self._limiter = limiter or LoginRateLimiter(
            max_attempts=settings.login_max_attempts,
            window_seconds=settings.login_window_seconds,
        )
        self._dummy_hash = passwords.hash("not-a-real-password")

    def setup_required(self) -> bool:
        return self._users.count() == 0

    def setup(self, username: str, password: str) -> AuthSession:
        if not username.strip():
            raise ValidationError("用户名不能为空")
        if len(password) < 8:
            raise ValidationError("密码至少需要 8 个字符")
        # Fast path for the already-initialized case: reject before spending
        # CPU on Argon2. Correctness under concurrency comes from create_first.
        if not self.setup_required():
            raise Conflict("系统已初始化")
        user = self._users.create_first(
            username.strip(), self._passwords.hash(password), self._clock()
        )
        if user is None:
            raise Conflict("系统已初始化")
        return self._new_session(user)

    def login(self, username: str, password: str, client_ip: str) -> AuthSession:
        if self._limiter.is_blocked(client_ip, username):
            raise RateLimited("登录尝试过于频繁，请稍后再试")
        credentials = self._users.find_by_username(username)
        if credentials is None:
            self._passwords.verify(self._dummy_hash, password)
            self._limiter.record_failure(client_ip, username)
            raise AuthenticationError("用户名或密码错误")
        if not self._passwords.verify(credentials.password_hash, password):
            self._limiter.record_failure(client_ip, username)
            raise AuthenticationError("用户名或密码错误")
        self._limiter.clear(client_ip, username)
        return self._new_session(credentials.user)

    def authenticate(self, session_id: str) -> AuthSession:
        now = self._clock()
        record = self._sessions.find_valid(session_id, now)
        if record is None:
            raise AuthenticationError()
        user = self._users.find_by_id(record.user_id)
        if user is None:
            self._sessions.revoke(session_id, now)
            raise AuthenticationError()
        self._sessions.touch(session_id, now)
        return AuthSession(user=user, session=record)

    def logout(self, session_id: str) -> None:
        self._sessions.revoke(session_id, self._clock())

    def change_password(
        self,
        session: AuthSession,
        current_password: str,
        new_password: str,
    ) -> None:
        if session.disabled:
            raise ValidationError("鉴权已关闭，不能修改密码")
        if len(new_password) < 8:
            raise ValidationError("密码至少需要 8 个字符")
        credentials = self._users.find_credentials_by_id(session.user.id)
        if credentials is None:
            raise AuthenticationError()
        if not self._passwords.verify(credentials.password_hash, current_password):
            raise ValidationError("当前密码不正确")
        now = self._clock()
        self._users.update_password(
            session.user.id,
            self._passwords.hash(new_password),
            now,
        )
        self._sessions.revoke_others(session.user.id, session.session.id, now)

    def _new_session(self, user: User) -> AuthSession:
        now = self._clock()
        record = SessionRecord(
            id=secrets.token_urlsafe(32),
            user_id=user.id,
            csrf_token=secrets.token_urlsafe(32),
            expires_at_ms=now + self._settings.session_ttl_seconds * 1000,
        )
        self._sessions.create(record, now)
        return AuthSession(user=user, session=record)
