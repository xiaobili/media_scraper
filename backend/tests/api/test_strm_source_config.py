from __future__ import annotations

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from tests.api.test_sources import create_local_source


def create_openlist(client: TestClient, name: str = "nas") -> dict:
    response = client.post(
        "/api/v1/sources",
        json={
            "name": name,
            "type": "openlist",
            "base_url": "http://nas:5244",
            "auth_mode": "token",
            "token": "jwt",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


@respx.mock
def test_openlist_source_accepts_strm_config_and_tests_url(
    admin_client: TestClient,
) -> None:
    source = create_openlist(admin_client)
    route = respx.head("http://nas:5244/d/media/tv/Show%2001.mkv").mock(
        return_value=httpx.Response(200)
    )

    response = admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={
            "strm_base_url": "http://nas:5244",
            "strm_url_template": "{base}/d/{path}",
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["strm_base_url"] == "http://nas:5244"
    assert data["strm_url_template"] == "{base}/d/{path}"

    tested = admin_client.post(
        f"/api/v1/sources/{source['id']}/strm-test",
        json={"path": "/media/tv/Show 01.mkv"},
    )

    assert tested.status_code == 200, tested.text
    assert tested.json()["data"] == {
        "url": "http://nas:5244/d/media/tv/Show%2001.mkv",
        "reachable": True,
        "status_code": 200,
        "error": None,
    }
    assert route.called


def test_name_update_preserves_strm_config(admin_client: TestClient) -> None:
    source = create_openlist(admin_client)
    admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"strm_base_url": "http://nas:5244"},
    )

    updated = admin_client.patch(
        f"/api/v1/sources/{source['id']}", json={"name": "renamed"}
    )

    assert updated.status_code == 200
    assert updated.json()["data"]["strm_base_url"] == "http://nas:5244"


def test_empty_string_clears_strm_config(admin_client: TestClient) -> None:
    source = create_openlist(admin_client)
    admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"strm_base_url": "http://nas:5244"},
    )

    cleared = admin_client.patch(
        f"/api/v1/sources/{source['id']}", json={"strm_base_url": ""}
    )

    assert cleared.status_code == 200
    assert cleared.json()["data"]["strm_base_url"] is None


def test_local_source_rejects_strm_config(
    admin_client: TestClient, media_root
) -> None:
    source = create_local_source(admin_client, media_root)

    response = admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"strm_base_url": "http://nas:5244"},
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


@pytest.mark.parametrize(
    "template",
    ["{base}/d", "{base}/{nope}"],
)
def test_invalid_template_rejected(admin_client: TestClient, template: str) -> None:
    source = create_openlist(admin_client)

    response = admin_client.patch(
        f"/api/v1/sources/{source['id']}", json={"strm_url_template": template}
    )

    assert response.status_code == 400


@respx.mock
def test_head_405_falls_back_to_get(admin_client: TestClient) -> None:
    source = create_openlist(admin_client)
    respx.head("http://nas:5244/d/a.mkv").mock(return_value=httpx.Response(405))
    get_route = respx.get("http://nas:5244/d/a.mkv").mock(
        return_value=httpx.Response(206)
    )

    tested = admin_client.post(
        f"/api/v1/sources/{source['id']}/strm-test", json={"path": "/a.mkv"}
    )

    assert tested.status_code == 200
    assert tested.json()["data"]["reachable"] is True
    assert get_route.called
    assert get_route.calls[0].request.headers["Range"] == "bytes=0-0"


def test_strm_test_requires_csrf(admin_client: TestClient) -> None:
    source = create_openlist(admin_client)
    del admin_client.headers["X-CSRF-Token"]

    response = admin_client.post(
        f"/api/v1/sources/{source['id']}/strm-test", json={"path": "/a.mkv"}
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301
