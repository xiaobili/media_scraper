from __future__ import annotations

import contextlib
import threading
import uuid
from collections.abc import Iterator
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

import httpx

from app.adapters.providers.base import HttpParam
from app.adapters.storage.base import StorageEntry
from app.errors import StorageError

_LIST_PAGE_SIZE = 200
_DIRECT_UPLOAD_PROVIDER_PREFIXES = ("quark",)


class OpenListStorage:
    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        client: httpx.Client | None = None,
        timeout_seconds: float = 300.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(timeout_seconds, connect=10.0)
        )
        self._provider_cache: dict[str, str] = {}
        self._provider_lock = threading.Lock()

    def list_files(
        self, start: str | None = None, *, refresh: bool = False
    ) -> Iterator[StorageEntry]:
        root = start or "/"
        stack = [root]
        while stack:
            directory = stack.pop()
            page = 1
            while True:
                data = self._request(
                    "POST",
                    "/api/fs/list",
                    json_body={
                        "path": directory,
                        "page": page,
                        "per_page": _LIST_PAGE_SIZE,
                        "refresh": refresh and page == 1,
                    },
                )
                content = data.get("content") if isinstance(data, dict) else None
                total = data.get("total", 0) if isinstance(data, dict) else 0
                if not isinstance(content, list):
                    break
                for item in content:
                    if not isinstance(item, dict):
                        continue
                    name = str(item.get("name", ""))
                    if not name:
                        continue
                    path = str(PurePosixPath(directory) / name)
                    if bool(item.get("is_dir")):
                        stack.append(path)
                        continue
                    yield StorageEntry(
                        path=path,
                        relative_path=path.lstrip("/"),
                        name=name,
                        size_bytes=int(item.get("size", 0)),
                        mtime_ms=_parse_mtime(item.get("modified")),
                        ext=PurePosixPath(name).suffix.lower(),
                    )
                if not content or page * _LIST_PAGE_SIZE >= int(total or 0):
                    break
                page += 1

    def list_dir(self, path: str) -> list[StorageEntry]:
        directory = path or "/"
        entries: list[StorageEntry] = []
        page = 1
        while True:
            data = self._request(
                "POST",
                "/api/fs/list",
                json_body={
                    "path": directory,
                    "page": page,
                    "per_page": _LIST_PAGE_SIZE,
                    "refresh": False,
                },
            )
            content = data.get("content") if isinstance(data, dict) else None
            total = data.get("total", 0) if isinstance(data, dict) else 0
            if not isinstance(content, list):
                break
            for item in content:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name", ""))
                if not name:
                    continue
                is_dir = bool(item.get("is_dir"))
                child = str(PurePosixPath(directory) / name)
                entries.append(
                    StorageEntry(
                        path=child,
                        relative_path=child.lstrip("/"),
                        name=name,
                        size_bytes=0 if is_dir else int(item.get("size", 0)),
                        mtime_ms=_parse_mtime(item.get("modified")),
                        ext="" if is_dir else PurePosixPath(name).suffix.lower(),
                        is_dir=is_dir,
                    )
                )
            if not content or page * _LIST_PAGE_SIZE >= int(total or 0):
                break
            page += 1
        entries.sort(key=lambda entry: (not entry.is_dir, entry.name.lower()))
        return entries

    def exists(self, path: str) -> bool:
        try:
            data = self._request("POST", "/api/fs/get", json_body={"path": path})
        except FileNotFoundError:
            return False
        return isinstance(data, dict)

    def stat(self, path: str) -> StorageEntry:
        data = self._request("POST", "/api/fs/get", json_body={"path": path})
        if not isinstance(data, dict):
            raise StorageError("OpenList 返回了无效的文件信息")
        if bool(data.get("is_dir")):
            raise StorageError("目标不是文件")
        name = str(data.get("name") or PurePosixPath(path).name)
        return StorageEntry(
            path=path,
            relative_path=path.lstrip("/"),
            name=name,
            size_bytes=int(data.get("size", 0)),
            mtime_ms=_parse_mtime(data.get("modified")),
            ext=PurePosixPath(name).suffix.lower(),
        )

    def mkdir(self, path: str, exist_ok: bool = False) -> bool:
        if self.exists(path):
            if exist_ok:
                return False
            raise FileExistsError(path)
        self._request("POST", "/api/fs/mkdir", json_body={"path": path})
        return True

    def rename(self, src: str, dst: str, overwrite: bool = False) -> bool:
        source = PurePosixPath(src)
        target = PurePosixPath(dst)
        if self.exists(dst) and not overwrite:
            raise FileExistsError(dst)
        if source.parent == target.parent:
            self._request(
                "POST",
                "/api/fs/rename",
                json_body={
                    "path": src,
                    "name": target.name,
                    "overwrite": overwrite,
                },
            )
            return True
        self._request(
            "POST",
            "/api/fs/move",
            json_body={
                "src_dir": str(source.parent),
                "dst_dir": str(target.parent),
                "names": [source.name],
                "overwrite": overwrite,
                "skip_existing": False,
            },
        )
        if target.name != source.name:
            self._request(
                "POST",
                "/api/fs/rename",
                json_body={
                    "path": str(target.parent / source.name),
                    "name": target.name,
                    "overwrite": overwrite,
                },
            )
        return True

    def move(self, src: str, dst_dir: str, overwrite: bool = False) -> bool:
        source = PurePosixPath(src)
        target = PurePosixPath(dst_dir) / source.name
        if self.exists(str(target)) and not overwrite:
            raise FileExistsError(str(target))
        self._request(
            "POST",
            "/api/fs/move",
            json_body={
                "src_dir": str(source.parent),
                "dst_dir": dst_dir,
                "names": [source.name],
                "overwrite": overwrite,
                "skip_existing": False,
            },
        )
        return True

    def upload(self, local_path: str, dst: str, overwrite: bool = False) -> bool:
        if self.exists(dst) and not overwrite:
            raise FileExistsError(dst)
        if self._uploads_directly(dst):
            self._put_file(local_path, dst, overwrite=overwrite)
            return True
        temp = f"{dst}.tmp-{uuid.uuid4().hex}"
        try:
            self._put_file(local_path, temp)
            try:
                self._request(
                    "POST",
                    "/api/fs/rename",
                    json_body={
                        "path": temp,
                        "name": PurePosixPath(dst).name,
                        "overwrite": overwrite,
                    },
                )
            except FileNotFoundError:
                # Quark-style providers lag their directory listing behind
                # upload_finish, so rename cannot resolve the temp path yet.
                # Write the final name directly; the provider commits the
                # object atomically when the upload finishes.
                self._put_file(local_path, dst, overwrite=overwrite)
                with contextlib.suppress(Exception):
                    self.delete(temp)
                return True
        except Exception:
            with contextlib.suppress(Exception):
                self.delete(temp)
            raise
        return True

    def _provider_for(self, directory: str) -> str:
        with self._provider_lock:
            cached = self._provider_cache.get(directory)
            if cached is not None:
                return cached
            try:
                data = self._request(
                    "POST", "/api/fs/get", json_body={"path": directory}
                )
            except (FileNotFoundError, StorageError):
                provider = ""
            else:
                value = data.get("provider")
                provider = value if isinstance(value, str) else ""
            self._provider_cache[directory] = provider
            return provider

    def _uploads_directly(self, dst: str) -> bool:
        provider = self._provider_for(str(PurePosixPath(dst).parent)).casefold()
        return any(
            provider.startswith(prefix)
            for prefix in _DIRECT_UPLOAD_PROVIDER_PREFIXES
        )

    def delete(self, path: str) -> None:
        target = PurePosixPath(path)
        if str(target) == "/":
            raise StorageError("不能删除根目录")
        self._request(
            "POST",
            "/api/fs/remove",
            json_body={"dir": str(target.parent), "names": [target.name]},
        )

    def is_dir_empty(self, path: str) -> bool:
        try:
            data = self._request(
                "POST",
                "/api/fs/list",
                json_body={"path": path, "page": 1, "per_page": 1},
            )
        except FileNotFoundError:
            return True
        content = data.get("content") if isinstance(data, dict) else None
        return not isinstance(content, list) or len(content) == 0

    def _put_file(
        self, local_path: str, dst: str, *, overwrite: bool = True
    ) -> None:
        headers = {
            "Authorization": self._token,
            "File-Path": quote(dst, safe="/"),
            "Overwrite": "true" if overwrite else "false",
            "Content-Type": "application/octet-stream",
        }
        with open(local_path, "rb") as handle:
            response = self._client.put(
                f"{self._base_url}/api/fs/put",
                content=handle,
                headers=headers,
            )
        if response.status_code >= 400:
            raise StorageError(
                f"OpenList 上传失败 ({response.status_code}): {response.text[:200]}"
            )
        try:
            payload = response.json()
        except ValueError:
            return
        if isinstance(payload, dict) and payload.get("code") not in (None, 200):
            message = str(payload.get("message") or "OpenList 上传失败")
            if _is_exists(message):
                raise FileExistsError(dst)
            raise StorageError(message)

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, object] | None = None,
        params: dict[str, HttpParam] | None = None,
    ) -> dict[str, Any]:
        response = self._client.request(
            method,
            f"{self._base_url}{path}",
            json=json_body,
            params=params,
            headers={"Authorization": self._token},
        )
        if response.status_code == 404:
            raise FileNotFoundError(path)
        if response.status_code >= 400:
            raise StorageError(
                f"OpenList 请求失败 ({response.status_code}): {response.text[:200]}"
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise StorageError("OpenList 返回了非 JSON 响应") from exc
        if not isinstance(payload, dict):
            raise StorageError("OpenList 返回了无效响应")
        if payload.get("code") != 200:
            message = str(payload.get("message") or "OpenList 请求失败")
            if _is_not_found(message):
                raise FileNotFoundError(path)
            raise StorageError(message)
        data = payload.get("data")
        return data if isinstance(data, dict) else {}


def login_openlist(
    base_url: str,
    username: str,
    password: str,
    client: httpx.Client | None = None,
) -> str:
    owns_client = client is None
    http = client or httpx.Client(timeout=20.0)
    try:
        response = http.post(
            f"{base_url.rstrip('/')}/api/auth/login",
            json={"username": username, "password": password},
        )
        if response.status_code >= 400:
            raise StorageError(
                f"OpenList 登录失败 ({response.status_code}): {response.text[:200]}"
            )
        payload = response.json()
        token = payload.get("data", {}).get("token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token:
            raise StorageError("OpenList 登录未返回 token")
        return token
    finally:
        if owns_client:
            http.close()


def _is_not_found(message: str) -> bool:
    lowered = message.casefold()
    return any(
        marker in lowered
        for marker in ("not found", "no such file", "object not found", "不存在")
    )


def _is_exists(message: str) -> bool:
    lowered = message.casefold()
    return any(
        marker in lowered
        for marker in ("file exists", "already exists", "已存在", "同名文件")
    )


def _parse_mtime(value: object) -> int:
    if not value:
        return 0
    text = str(value).replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(text).timestamp() * 1000)
    except ValueError:
        return 0
