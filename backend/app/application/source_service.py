from __future__ import annotations

import contextlib
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.adapters.db.repositories.libraries import LibraryRepository
from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.secrets import SecretCipher
from app.adapters.storage.base import StorageEntry
from app.adapters.storage.factory import StorageFactory
from app.application.dto import (
    ConnectionTestResult,
    PreflightResult,
    StrmUrlTestResult,
)
from app.clock import now_ms
from app.domain.models.source import SourceEndpoint
from app.domain.services.strm_url import build_play_url
from app.domain.values.capabilities import Capabilities
from app.domain.values.paths import is_within, normalize_path
from app.domain.values.strm import resolve_strm_mirror_config
from app.errors import Conflict, NotFound, ValidationError


class SourceService:
    def __init__(
        self,
        sources: SourceEndpointRepository,
        libraries: LibraryRepository,
        cipher: SecretCipher,
        storage_factory: StorageFactory,
    ) -> None:
        self._sources = sources
        self._libraries = libraries
        self._cipher = cipher
        self._storage_factory = storage_factory

    def list_all(self) -> list[SourceEndpoint]:
        return self._sources.list_all()

    def get(self, endpoint_id: int) -> SourceEndpoint:
        source = self._sources.get(endpoint_id)
        if source is None:
            raise NotFound("媒体源端点不存在")
        return source

    def browse(
        self, endpoint_id: int, path: str | None = None, *, dirs_only: bool = True
    ) -> list[StorageEntry]:
        source = self.get(endpoint_id)
        try:
            target = normalize_path(
                path or (source.base_path if source.type == "local" else "/")
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        if source.type == "local":
            if not is_within(source.base_path or "", target):
                raise ValidationError("浏览路径必须位于该端点的基础目录内")
            if not Path(target).is_dir():
                raise ValidationError("浏览路径不存在或不是目录")
        storage = self._storage_factory.for_source(source)
        try:
            entries = storage.list_dir(target)
        except FileNotFoundError as exc:
            raise ValidationError("浏览路径不存在或不是目录") from exc
        if dirs_only:
            return [entry for entry in entries if entry.is_dir]
        return entries

    def create(
        self,
        *,
        name: str,
        type: str,
        base_path: str | None,
        base_url: str | None,
        auth_mode: str | None,
        username: str | None,
        token: str | None,
        password: str | None,
        strm_base_url: str | None = None,
        strm_url_template: str | None = None,
    ) -> SourceEndpoint:
        name = name.strip()
        if not name:
            raise ValidationError("名称不能为空")
        strm_base_url = _clean_optional(strm_base_url)
        strm_url_template = _clean_optional(strm_url_template)

        credentials_enc: bytes | None = None
        if type == "local":
            if strm_base_url is not None or strm_url_template is not None:
                raise ValidationError("本地端点不支持 STRM 直链配置")
            if not base_path:
                raise ValidationError("本地端点必须提供 base_path")
            normalized_base = normalize_path(base_path)
            path = Path(normalized_base)
            if not path.exists() or not path.is_dir():
                raise ValidationError("本地基础目录不存在或不是目录")
            base_path = normalized_base
            base_url = None
            auth_mode = None
            username = None
        elif type == "openlist":
            if not base_url:
                raise ValidationError("OpenList 端点必须提供 base_url")
            parsed = urlparse(base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValidationError("OpenList base_url 必须是 http(s) 地址")
            if auth_mode not in {"token", "password"}:
                raise ValidationError("OpenList 必须指定 auth_mode")
            _validate_strm_config(base_url, strm_base_url, strm_url_template)
            if auth_mode == "token":
                if not token:
                    raise ValidationError("token 模式必须提供 token")
                credentials_enc = self._cipher.encrypt_json({"token": token})
                username = None
            else:
                if not username or not password:
                    raise ValidationError("password 模式必须提供 username 与 password")
                credentials_enc = self._cipher.encrypt_json({"password": password})
            base_path = None
        else:
            raise ValidationError("type 必须是 local 或 openlist")

        capabilities = Capabilities(driver=type, reason="未检测")
        return self._sources.create(
            name=name,
            type=type,
            base_path=base_path,
            base_url=base_url,
            auth_mode=auth_mode,
            username=username,
            credentials_enc=credentials_enc,
            capabilities=capabilities,
            now_ms=now_ms(),
            strm_base_url=strm_base_url,
            strm_url_template=strm_url_template,
        )

    def update(
        self,
        endpoint_id: int,
        *,
        name: str | None = None,
        base_path: str | None = None,
        base_url: str | None = None,
        auth_mode: str | None = None,
        username: str | None = None,
        token: str | None = None,
        password: str | None = None,
        strm_base_url: str | None = None,
        strm_url_template: str | None = None,
    ) -> SourceEndpoint:
        source = self.get(endpoint_id)
        new_name = name.strip() if name is not None else source.name
        if not new_name:
            raise ValidationError("名称不能为空")

        new_base_path = source.base_path
        new_base_url = source.base_url
        new_auth_mode = source.auth_mode
        new_username = source.username
        new_strm_base_url = source.strm_base_url
        new_strm_url_template = source.strm_url_template
        credentials_enc: bytes | None = None

        if source.type == "local":
            if strm_base_url is not None or strm_url_template is not None:
                cleaned = _clean_optional(strm_base_url) or _clean_optional(
                    strm_url_template
                )
                if cleaned is not None:
                    raise ValidationError("本地端点不支持 STRM 直链配置")
            if base_path is not None:
                new_base_path = normalize_path(base_path)
                path = Path(new_base_path)
                if not path.exists() or not path.is_dir():
                    raise ValidationError("本地基础目录不存在或不是目录")
                if any(
                    not is_within(new_base_path, library.root_path)
                    for library in self._libraries.list_by_endpoint(endpoint_id)
                ):
                    raise ValidationError("新的基础目录不再包含已有媒体库")
                for library in self._libraries.list_all():
                    try:
                        config = resolve_strm_mirror_config(library.strm)
                    except ValueError:
                        continue
                    if (
                        config is not None
                        and config.endpoint_id == endpoint_id
                        and not is_within(new_base_path, config.root_path)
                    ):
                        raise ValidationError("新的基础目录不再包含 STRM 镜像根")
        else:
            if base_url is not None:
                parsed = urlparse(base_url)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    raise ValidationError("OpenList base_url 必须是 http(s) 地址")
                new_base_url = base_url
            if auth_mode is not None:
                if auth_mode not in {"token", "password"}:
                    raise ValidationError("OpenList 必须指定 auth_mode")
                new_auth_mode = auth_mode
            if username is not None:
                new_username = username
            if token is not None:
                credentials_enc = self._cipher.encrypt_json({"token": token})
            elif password is not None:
                credentials_enc = self._cipher.encrypt_json({"password": password})
            if strm_base_url is not None:
                new_strm_base_url = _clean_optional(strm_base_url)
            if strm_url_template is not None:
                new_strm_url_template = _clean_optional(strm_url_template)
            _validate_strm_config(
                new_base_url, new_strm_base_url, new_strm_url_template
            )

        updated = self._sources.update_basic(
            endpoint_id,
            name=new_name,
            base_path=new_base_path,
            base_url=new_base_url,
            auth_mode=new_auth_mode,
            username=new_username,
            now_ms=now_ms(),
            strm_base_url=new_strm_base_url,
            strm_url_template=new_strm_url_template,
        )
        if credentials_enc is not None:
            updated = self._sources.update_credentials(endpoint_id, credentials_enc, now_ms())
        return updated

    def delete(self, endpoint_id: int) -> None:
        self.get(endpoint_id)
        for library in self._libraries.list_all():
            try:
                config = resolve_strm_mirror_config(library.strm)
            except ValueError:
                continue
            if config is not None and config.endpoint_id == endpoint_id:
                raise Conflict("端点仍被媒体库用作 STRM 镜像目标")
        if self._libraries.list_by_endpoint(endpoint_id):
            raise Conflict("媒体源端点仍被媒体库引用")
        self._sources.delete(endpoint_id)

    def test_strm_url(self, source_id: int, path: str) -> StrmUrlTestResult:
        source = self.get(source_id)
        if source.type != "openlist":
            raise ValidationError("只有 OpenList 端点支持 STRM 直链测试")
        base = source.strm_base_url or source.base_url
        if not base:
            raise ValidationError("端点缺少可用的公开基址")
        try:
            url = build_play_url(
                base_url=base,
                url_template=source.strm_url_template,
                source_path=path,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        with httpx.Client(timeout=10.0, follow_redirects=False) as client:
            status_code, error = _probe_url(client, url)
        return StrmUrlTestResult(
            url=url,
            reachable=status_code is not None and 200 <= status_code < 400,
            status_code=status_code,
            error=error,
        )

    def test_connection(self, endpoint_id: int) -> ConnectionTestResult:
        source = self.get(endpoint_id)
        checked_at = now_ms()
        if source.type == "openlist":
            try:
                storage = self._storage_factory.for_source(source)
                next(iter(storage.list_files("/")), None)
                ok = True
                reason = None
            except Exception as exc:
                ok = False
                reason = str(exc)
            capabilities = Capabilities(
                can_list=ok,
                driver="openlist",
                checked_at_ms=checked_at,
                reason=reason,
            )
            self._sources.set_capabilities(
                endpoint_id,
                capabilities=capabilities,
                writable=source.writable,
                last_error=reason,
                now_ms=checked_at,
            )
            return ConnectionTestResult(
                ok=ok,
                message="OpenList 可访问" if ok else (reason or "连接失败"),
                capabilities=capabilities,
            )

        base = Path(source.base_path or "")
        ok = base.exists() and base.is_dir() and os.access(base, os.R_OK | os.X_OK)
        reason = None if ok else "基础目录不存在、不是目录或不可读"
        capabilities = Capabilities(
            can_list=ok,
            driver="local",
            checked_at_ms=checked_at,
            reason=reason,
        )
        self._sources.set_capabilities(
            endpoint_id,
            capabilities=capabilities,
            writable=source.writable,
            last_error=reason,
            now_ms=checked_at,
        )
        return ConnectionTestResult(
            ok=ok,
            message="本地目录可访问" if ok else (reason or "连接失败"),
            capabilities=capabilities,
        )

    def preflight(self, endpoint_id: int, root_path: str | None) -> PreflightResult:
        source = self.get(endpoint_id)
        checked_at = now_ms()

        if source.type == "openlist":
            try:
                target = normalize_path(root_path or "/")
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
            writable = False
            can_list = False
            openlist_reason: str | None = None
            temp_name: str | None = None
            openlist_temp_dir = (
                f"{target.rstrip('/')}/.ms-preflight-{uuid.uuid4().hex}"
            )
            try:
                storage = self._storage_factory.for_source(source)
                can_list = storage.exists(target)
                if not can_list:
                    openlist_reason = "预检路径不存在"
                else:
                    storage.mkdir(openlist_temp_dir)
                    descriptor, temp_name = tempfile.mkstemp(
                        prefix="ms-preflight-", suffix=".txt"
                    )
                    os.close(descriptor)
                    Path(temp_name).write_text("ok", encoding="utf-8")
                    storage.upload(temp_name, f"{openlist_temp_dir}/probe.txt")
                    storage.rename(
                        f"{openlist_temp_dir}/probe.txt",
                        f"{openlist_temp_dir}/probe-renamed.txt",
                    )
                    storage.delete(f"{openlist_temp_dir}/probe-renamed.txt")
                    writable = True
            except Exception as exc:
                openlist_reason = str(exc)
            finally:
                if temp_name is not None:
                    Path(temp_name).unlink(missing_ok=True)
                with contextlib.suppress(Exception):
                    self._storage_factory.for_source(source).delete(openlist_temp_dir)
            capabilities = Capabilities(
                can_list=can_list,
                can_write=writable,
                can_upload=writable,
                driver="openlist",
                checked_at_ms=checked_at,
                reason=openlist_reason,
            )
            self._sources.set_capabilities(
                endpoint_id,
                capabilities=capabilities,
                writable=writable,
                last_error=openlist_reason,
                now_ms=checked_at,
            )
            self._libraries.set_writable_by_endpoint(
                endpoint_id, writable, checked_at
            )
            return PreflightResult(
                writable=writable,
                message=(
                    "OpenList 目录可写"
                    if writable
                    else (openlist_reason or "OpenList 目录不可写")
                ),
                capabilities=capabilities,
            )

        try:
            target = normalize_path(root_path or source.base_path or "")
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        if not is_within(source.base_path or "", target):
            raise ValidationError("预检路径必须位于该端点的基础目录内")

        root = Path(target)
        if not root.exists() or not root.is_dir():
            raise ValidationError("预检路径不存在或不是目录")

        can_list = os.access(root, os.R_OK | os.X_OK)
        writable = False
        reason: str | None = None
        if not can_list:
            reason = "目录不可读"
        else:
            temp_dir: Path | None = None
            try:
                temp_dir = Path(tempfile.mkdtemp(prefix=".ms-preflight-", dir=root))
                probe = temp_dir / "probe.txt"
                probe.write_text("ok", encoding="utf-8")
                renamed = temp_dir / "probe-renamed.txt"
                probe.rename(renamed)
                renamed.unlink()
                writable = True
            except OSError as exc:
                reason = str(exc)
            finally:
                if temp_dir is not None:
                    shutil.rmtree(temp_dir, ignore_errors=True)

        capabilities = Capabilities(
            can_list=can_list,
            can_write=writable,
            can_upload=writable,
            driver="local",
            checked_at_ms=checked_at,
            reason=reason,
        )
        self._sources.set_capabilities(
            endpoint_id,
            capabilities=capabilities,
            writable=writable,
            last_error=reason,
            now_ms=checked_at,
        )
        self._libraries.set_writable_by_endpoint(endpoint_id, writable, checked_at)
        return PreflightResult(
            writable=writable,
            message="目录可写" if writable else (reason or "目录不可写"),
            capabilities=capabilities,
        )


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_strm_config(
    base_url: str | None,
    strm_base_url: str | None,
    strm_url_template: str | None,
) -> None:
    if strm_base_url is None and strm_url_template is None:
        return
    effective_base = strm_base_url or base_url
    if not effective_base:
        raise ValidationError("STRM 直链配置需要 base_url")
    try:
        build_play_url(
            base_url=effective_base,
            url_template=strm_url_template,
            source_path="/probe.mkv",
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


def _probe_url(
    client: httpx.Client, url: str
) -> tuple[int | None, str | None]:
    headers = {"Range": "bytes=0-0"}
    try:
        status = client.head(url).status_code
        if status in {405, 501}:
            status = client.get(url, headers=headers).status_code
        return status, None
    except httpx.HTTPError:
        try:
            return client.get(url, headers=headers).status_code, None
        except httpx.HTTPError as exc:
            return None, str(exc)

