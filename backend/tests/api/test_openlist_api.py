from __future__ import annotations

import json

import httpx
import respx
from fastapi.testclient import TestClient


@respx.mock
def test_openlist_source_preflight(admin_client: TestClient) -> None:
    created = admin_client.post(
        "/api/v1/sources",
        json={
            "name": "openlist",
            "type": "openlist",
            "base_url": "http://nas:5244",
            "auth_mode": "token",
            "token": "jwt-token",
        },
    )
    assert created.status_code == 200, created.text
    source_id = created.json()["data"]["id"]

    def get_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if body["path"] == "/media":
            return httpx.Response(
                200,
                json={
                    "code": 200,
                    "data": {
                        "name": "media",
                        "is_dir": True,
                        "size": 0,
                        "modified": "2025-10-20T15:30:00+08:00",
                    },
                },
            )
        return httpx.Response(404, json={"code": 404, "message": "not found"})

    respx.post("http://nas:5244/api/fs/get").mock(side_effect=get_handler)
    respx.post("http://nas:5244/api/fs/mkdir").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    put_route = respx.put("http://nas:5244/api/fs/put").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    respx.post("http://nas:5244/api/fs/rename").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    respx.post("http://nas:5244/api/fs/remove").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )

    response = admin_client.post(
        f"/api/v1/sources/{source_id}/preflight",
        json={"root_path": "/media"},
    )

    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["writable"] is True
    assert body["capabilities"]["driver"] == "openlist"
    assert put_route.calls
    assert put_route.calls[0].request.headers["Authorization"] == "jwt-token"

    fetched = admin_client.get(f"/api/v1/sources/{source_id}").json()["data"]
    assert fetched["writable"] is True
