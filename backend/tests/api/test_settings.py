from __future__ import annotations

from fastapi.testclient import TestClient


def test_get_settings_requires_auth(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.status_code == 401
    assert response.json()["code"] == 40101


def test_get_settings_returns_defaults_without_secrets(
    admin_client: TestClient,
) -> None:
    response = admin_client.get("/api/v1/settings")

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["tmdb"]["api_key_configured"] is False
    assert data["tmdb"]["bearer_token_configured"] is False
    assert data["tmdb"]["base_url"] == "https://api.themoviedb.org/3"
    assert data["tmdb"]["language"] == "zh-CN"
    assert data["tmdb"]["fallback_language"] == "en-US"
    assert data["bangumi"]["access_token_configured"] is False
    assert data["bangumi"]["user_agent"].startswith("media-scraper")
    assert data["proxy"]["http_proxy_configured"] is False
    assert "api_key" not in data["tmdb"]
    assert "bearer_token" not in data["tmdb"]
    assert "access_token" not in data["bangumi"]
    assert "http_proxy" not in data["proxy"]


def test_patch_settings_encrypts_secret_and_rebuilds_provider(
    admin_client: TestClient,
) -> None:
    before = admin_client.app.state.provider_registry.get("tmdb")

    response = admin_client.patch(
        "/api/v1/settings",
        json={"tmdb_api_key": "super-secret-key"},
    )

    assert response.status_code == 200, response.text
    assert "super-secret-key" not in response.text
    data = response.json()["data"]
    assert data["tmdb"]["api_key_configured"] is True
    after = admin_client.app.state.provider_registry.get("tmdb")
    assert after is not before
    effective = admin_client.app.state.settings_service.effective()
    assert effective.tmdb_api_key == "super-secret-key"

    with admin_client.app.state.database.read() as connection:
        row = connection.exec_driver_sql(
            "SELECT value_json, encrypted FROM settings WHERE key = 'tmdb_api_key'"
        ).one()
    assert row[1] == 1
    assert "super-secret-key" not in row[0]


def test_patch_settings_clears_secret_override(
    admin_client: TestClient,
) -> None:
    admin_client.patch(
        "/api/v1/settings",
        json={"tmdb_api_key": "super-secret-key"},
    )

    response = admin_client.patch(
        "/api/v1/settings",
        json={"tmdb_api_key": ""},
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["tmdb"]["api_key_configured"] is False
    with admin_client.app.state.database.read() as connection:
        count = connection.exec_driver_sql(
            "SELECT count(*) FROM settings WHERE key = 'tmdb_api_key'"
        ).scalar_one()
    assert count == 0


def test_patch_settings_validates_urls(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/v1/settings",
        json={"tmdb_base_url": "ftp://not-http"},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001
    with admin_client.app.state.database.read() as connection:
        count = connection.exec_driver_sql(
            "SELECT count(*) FROM settings WHERE key = 'tmdb_base_url'"
        ).scalar_one()
    assert count == 0


def test_patch_settings_rejects_empty_bangumi_user_agent(
    admin_client: TestClient,
) -> None:
    response = admin_client.patch(
        "/api/v1/settings",
        json={"bangumi_user_agent": ""},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_patch_settings_requires_csrf(admin_client: TestClient) -> None:
    admin_client.headers.pop("X-CSRF-Token", None)

    response = admin_client.patch(
        "/api/v1/settings",
        json={"tmdb_api_key": "super-secret-key"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301


def test_patch_settings_updates_non_secret_values(
    admin_client: TestClient,
) -> None:
    response = admin_client.patch(
        "/api/v1/settings",
        json={
            "tmdb_language": "en-US",
            "bangumi_user_agent": "media-scraper/0.1 (contact: admin@example.com)",
            "no_proxy": "localhost,127.0.0.1",
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["tmdb"]["language"] == "en-US"
    assert data["bangumi"]["user_agent"] == (
        "media-scraper/0.1 (contact: admin@example.com)"
    )
    assert data["proxy"]["no_proxy"] == "localhost,127.0.0.1"
