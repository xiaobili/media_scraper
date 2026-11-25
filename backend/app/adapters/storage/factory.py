from __future__ import annotations

import httpx

from app.adapters.db.repositories.source_endpoints import SourceEndpointRepository
from app.adapters.secrets import SecretCipher
from app.adapters.storage.base import StorageBackend
from app.adapters.storage.local import LocalStorage
from app.adapters.storage.openlist import OpenListStorage, login_openlist
from app.domain.models.source import SourceEndpoint
from app.errors import StorageError


class StorageFactory:
    def __init__(
        self,
        sources: SourceEndpointRepository,
        cipher: SecretCipher,
        client: httpx.Client | None = None,
    ) -> None:
        self._sources = sources
        self._cipher = cipher
        self._client = client

    def for_source(self, source: SourceEndpoint) -> StorageBackend:
        if source.type == "local":
            if not source.base_path:
                raise StorageError("本地媒体源缺少基础目录")
            return LocalStorage(source.base_path)
        if source.type == "openlist":
            if not source.base_url:
                raise StorageError("OpenList 媒体源缺少地址")
            blob = self._sources.get_credentials_blob(source.id)
            if blob is None:
                raise StorageError("OpenList 媒体源缺少凭据")
            credentials = self._cipher.decrypt_json(blob)
            token = credentials.get("token")
            if not isinstance(token, str) or not token:
                password = credentials.get("password")
                if not isinstance(password, str) or not source.username:
                    raise StorageError("OpenList 凭据不完整")
                token = login_openlist(
                    source.base_url,
                    source.username,
                    password,
                    client=self._client,
                )
            return OpenListStorage(
                base_url=source.base_url,
                token=token,
                client=self._client,
            )
        raise StorageError(f"不支持的媒体源类型: {source.type}")
