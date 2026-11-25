from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

PASSWORD = "correct horse battery"


def make_settings(tmp_path: Path, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "data_dir": tmp_path,
        "argon2_time_cost": 1,
        "argon2_memory_cost": 1024,
        "argon2_parallelism": 1,
        "login_max_attempts": 3,
        "login_window_seconds": 300,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as test_client:
        yield test_client


def setup_admin(client: TestClient, password: str = PASSWORD) -> dict[str, object]:
    response = client.post(
        "/api/v1/setup",
        json={"username": "admin", "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def csrf_token(client: TestClient) -> str:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 200, response.text
    token = response.json()["data"]["csrf_token"]
    assert isinstance(token, str) and token
    return token


def logout(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token(client)},
    )
    assert response.status_code == 200, response.text


def test_setup_creates_admin_and_logs_in(client: TestClient) -> None:
    body = setup_admin(client)

    assert body["code"] == 0
    assert body["data"]["user"]["username"] == "admin"
    assert body["data"]["csrf_token"]
    assert client.cookies.get("ms_session")

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["data"]["user"]["username"] == "admin"


def test_setup_is_only_available_once(client: TestClient) -> None:
    setup_admin(client)

    response = client.post(
        "/api/v1/setup",
        json={"username": "second", "password": PASSWORD},
    )

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_setup_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/setup",
        json={"username": "admin", "password": "short"},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_login_rejects_wrong_password(client: TestClient) -> None:
    setup_admin(client)
    logout(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong password"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == 40101


def test_login_succeeds_and_sets_new_session(client: TestClient) -> None:
    setup_admin(client)
    logout(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": PASSWORD},
    )

    assert response.status_code == 200
    assert response.json()["code"] == 0
    assert response.json()["data"]["csrf_token"]
    assert client.cookies.get("ms_session")


def test_logout_requires_csrf(client: TestClient) -> None:
    setup_admin(client)

    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 403
    assert response.json()["code"] == 40301


def test_logout_revokes_session(client: TestClient) -> None:
    setup_admin(client)
    logout(client)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["code"] == 40101


def test_login_is_rate_limited(client: TestClient) -> None:
    setup_admin(client)
    logout(client)

    for _ in range(3):
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "wrong password"},
        )
        assert response.status_code == 401

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": PASSWORD},
    )

    assert response.status_code == 429
    assert response.json()["code"] == 42901


def test_auth_status_is_public_and_reports_setup_required(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/auth/status")

    assert response.status_code == 200
    assert response.json()["data"] == {
        "setup_required": True,
        "auth_disabled": False,
        "version": "0.1.0",
    }


def test_auth_status_reports_initialized(client: TestClient) -> None:
    setup_admin(client)

    response = client.get("/api/v1/auth/status")

    assert response.status_code == 200
    assert response.json()["data"]["setup_required"] is False


def test_auth_status_reports_auth_disabled(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path, auth_disabled=True))
    with TestClient(app) as disabled_client:
        response = disabled_client.get("/api/v1/auth/status")

    assert response.status_code == 200
    assert response.json()["data"]["auth_disabled"] is True


def test_me_includes_auth_disabled(client: TestClient) -> None:
    setup_admin(client)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["data"]["auth_disabled"] is False


def test_change_password_rejects_wrong_current_password(
    client: TestClient,
) -> None:
    setup_admin(client)

    response = client.post(
        "/api/v1/auth/password",
        json={
            "current_password": "wrong password",
            "new_password": "brand new password",
        },
        headers={"X-CSRF-Token": csrf_token(client)},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_change_password_rejects_short_password(client: TestClient) -> None:
    setup_admin(client)

    response = client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "short"},
        headers={"X-CSRF-Token": csrf_token(client)},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_change_password_requires_csrf(client: TestClient) -> None:
    setup_admin(client)

    response = client.post(
        "/api/v1/auth/password",
        json={
            "current_password": PASSWORD,
            "new_password": "brand new password",
        },
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301


def test_change_password_revokes_other_sessions_and_updates_login(
    client: TestClient,
) -> None:
    new_password = "brand new password"
    setup_body = setup_admin(client)
    session_a_cookie = client.cookies.get("ms_session")
    session_a_csrf = setup_body["data"]["csrf_token"]
    assert session_a_cookie and isinstance(session_a_csrf, str)

    second_login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": PASSWORD},
    )
    assert second_login.status_code == 200, second_login.text
    session_b_cookie = client.cookies.get("ms_session")
    assert session_b_cookie and session_b_cookie != session_a_cookie

    client.cookies.clear()
    client.cookies.set("ms_session", session_a_cookie)
    changed = client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": new_password},
        headers={"X-CSRF-Token": session_a_csrf},
    )
    assert changed.status_code == 200, changed.text

    client.cookies.clear()
    client.cookies.set("ms_session", session_b_cookie)
    revoked = client.get("/api/v1/auth/me")
    assert revoked.status_code == 401

    old_login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": PASSWORD},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": new_password},
    )
    assert new_login.status_code == 200, new_login.text
