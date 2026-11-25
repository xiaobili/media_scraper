from __future__ import annotations

import base64
import json
import os
import secrets
from pathlib import Path
from typing import cast

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_VERSION = 1
_NONCE_BYTES = 12
_KEY_BYTES = 32


class SecretCipher:
    """AES-256-GCM envelope for credentials stored in SQLite."""

    def __init__(self, key: bytes, *, generated: bool = False) -> None:
        if len(key) != _KEY_BYTES:
            raise ValueError("密钥必须是 32 字节")
        self._key = key
        self._aead = AESGCM(key)
        self._generated = generated

    @property
    def generated(self) -> bool:
        """True when no key existed and a fresh in-memory key was created."""
        return self._generated

    def persist_key(self, key_path: Path) -> None:
        """Write a generated key to disk without clobbering an existing file."""
        key_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            key_path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        try:
            os.write(descriptor, self._key)
        finally:
            os.close(descriptor)

    def encrypt_json(self, value: dict[str, object]) -> bytes:
        nonce = secrets.token_bytes(_NONCE_BYTES)
        plaintext = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ciphertext = self._aead.encrypt(nonce, plaintext, None)
        return bytes([_VERSION]) + nonce + ciphertext

    def decrypt_json(self, blob: bytes) -> dict[str, object]:
        if len(blob) < 1 + _NONCE_BYTES + 16 or blob[0] != _VERSION:
            raise ValueError("密文格式无效")
        nonce = blob[1 : 1 + _NONCE_BYTES]
        ciphertext = blob[1 + _NONCE_BYTES :]
        plaintext = self._aead.decrypt(nonce, ciphertext, None)
        return cast(dict[str, object], json.loads(plaintext.decode("utf-8")))

    @classmethod
    def from_secret_or_file(cls, app_secret: str | None, key_path: Path) -> SecretCipher:
        if app_secret:
            padded = app_secret + "=" * ((4 - len(app_secret) % 4) % 4)
            key = base64.urlsafe_b64decode(padded)
            if len(key) != _KEY_BYTES:
                raise ValueError("MS_APP_SECRET 必须是 32 字节的 base64url")
            return cls(key)

        if key_path.exists():
            os.chmod(key_path, 0o600)
            key = key_path.read_bytes()
            if len(key) != _KEY_BYTES:
                raise ValueError(f"密钥文件 {key_path} 必须是 32 字节")
            return cls(key)

        # The key is generated in memory only. The caller persists it after
        # confirming the database does not already hold data encrypted with a
        # different (now missing) key.
        return cls(secrets.token_bytes(_KEY_BYTES), generated=True)
