from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag

from app.adapters.secrets import SecretCipher


def test_roundtrip_and_no_plaintext() -> None:
    cipher = SecretCipher(b"0" * 32)

    blob = cipher.encrypt_json({"token": "super-secret-token"})

    assert b"super-secret-token" not in blob
    assert cipher.decrypt_json(blob) == {"token": "super-secret-token"}


def test_wrong_key_cannot_decrypt() -> None:
    blob = SecretCipher(b"0" * 32).encrypt_json({"token": "abc"})

    with pytest.raises(InvalidTag):
        SecretCipher(b"1" * 32).decrypt_json(blob)


def test_generates_0600_key_file(tmp_path: Path) -> None:
    key_path = tmp_path / "secret.key"

    cipher = SecretCipher.from_secret_or_file(None, key_path)

    assert cipher.generated is True
    assert not key_path.exists()
    cipher.persist_key(key_path)
    assert key_path.exists()
    assert oct(key_path.stat().st_mode & 0o777) == "0o600"
    assert cipher.decrypt_json(cipher.encrypt_json({"a": 1})) == {"a": 1}


def test_reuses_existing_key_file(tmp_path: Path) -> None:
    key_path = tmp_path / "secret.key"
    first = SecretCipher.from_secret_or_file(None, key_path)
    first.persist_key(key_path)
    blob = first.encrypt_json({"a": 1})

    second = SecretCipher.from_secret_or_file(None, key_path)

    assert second.generated is False
    assert second.decrypt_json(blob) == {"a": 1}
