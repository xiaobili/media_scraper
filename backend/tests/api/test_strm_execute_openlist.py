from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

import httpx
import respx
from fastapi.testclient import TestClient

from tests.api.test_plan_series_sidecars import FakeImageFetcher
from tests.api.test_strm_plans import seed_openlist_library
from tests.conftest import wait_for_task

BASE = "http://nas2:5244"


@respx.mock
def test_execute_uploads_to_openlist_destination(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, source, _, _, _ = seed_openlist_library(admin_client, tmp_path)
    destination = admin_client.post(
        "/api/v1/sources",
        json={
            "name": "nas2",
            "type": "openlist",
            "base_url": BASE,
            "auth_mode": "token",
            "token": "jwt2",
        },
    ).json()["data"]
    with admin_client.app.state.database.write() as connection:
        connection.exec_driver_sql(
            "UPDATE source_endpoints SET writable = 1, capabilities_json = ? "
            "WHERE id = ?",
            (
                json.dumps(
                    {
                        "can_list": True,
                        "can_write": True,
                        "can_upload": True,
                        "driver": "local",
                        "checked_at_ms": 1,
                        "reason": None,
                    }
                ),
                destination["id"],
            ),
        )

    admin_client.patch(
        f"/api/v1/sources/{source['id']}",
        json={"strm_base_url": "http://nas:5244"},
    )
    configured = admin_client.put(
        f"/api/v1/libraries/{library['id']}/strm",
        json={
            "mode": "openlist_mirror",
            "endpoint_id": destination["id"],
            "root_path": "/strm/tv",
        },
    )
    assert configured.status_code == 200, configured.text

    uploaded: set[str] = set()
    directories: set[str] = {"/strm/tv", "/strm/tv/Show", "/strm/tv/Show/Season 01"}

    def fs_get(request: httpx.Request) -> httpx.Response:
        path = json.loads(request.content)["path"]
        if path in uploaded:
            return httpx.Response(
                200,
                json={
                    "code": 200,
                    "data": {
                        "name": PurePosixPath(path).name,
                        "is_dir": False,
                        "size": 10,
                        "modified": "2026-01-01T00:00:00Z",
                        "provider": "local",
                    },
                },
            )
        if path in directories:
            return httpx.Response(
                200,
                json={
                    "code": 200,
                    "data": {
                        "name": PurePosixPath(path).name,
                        "is_dir": True,
                        "provider": "local",
                    },
                },
            )
        return httpx.Response(200, json={"code": 404, "message": "object not found"})

    def fs_list(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"code": 200, "data": {"content": [], "total": 0}}
        )

    def fs_mkdir(request: httpx.Request) -> httpx.Response:
        directories.add(json.loads(request.content)["path"])
        return httpx.Response(200, json={"code": 200, "data": None})

    def fs_put(request: httpx.Request) -> httpx.Response:
        path = unquote(request.headers["File-Path"])
        uploaded.add(path)
        return httpx.Response(200, json={"code": 200, "data": None})

    def fs_rename(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        old = body["path"]
        new = str(PurePosixPath(old).parent / body["name"])
        uploaded.discard(old)
        uploaded.add(new)
        return httpx.Response(200, json={"code": 200, "data": None})

    respx.post(f"{BASE}/api/fs/get").mock(side_effect=fs_get)
    respx.post(f"{BASE}/api/fs/list").mock(side_effect=fs_list)
    respx.post(f"{BASE}/api/fs/mkdir").mock(side_effect=fs_mkdir)
    put_route = respx.put(f"{BASE}/api/fs/put").mock(side_effect=fs_put)
    respx.post(f"{BASE}/api/fs/rename").mock(side_effect=fs_rename)
    respx.post(f"{BASE}/api/fs/remove").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )

    task = admin_client.post(
        f"/api/v1/libraries/{library['id']}/strm-plans", json={}
    ).json()["data"]
    finished = wait_for_task(admin_client, task["id"])
    assert finished["status"] == "succeeded", finished
    plan_id = finished["result"]["plan_id"]
    admin_client.post(f"/api/v1/plans/{plan_id}/confirm")

    fetcher = FakeImageFetcher()
    admin_client.app.state.strm_execute_service._image_fetcher = fetcher
    executed = admin_client.post(
        f"/api/v1/plans/{plan_id}/execute"
    ).json()["data"]
    result = wait_for_task(admin_client, executed["id"])

    assert result["status"] == "succeeded", result
    headers = [call.request.headers for call in put_route.calls]
    assert any(".strm.tmp-" in header["File-Path"] for header in headers)
    assert {header["Authorization"] for header in headers} == {"jwt2"}
