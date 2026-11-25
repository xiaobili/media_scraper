from __future__ import annotations

import json
from pathlib import Path

import httpx
import respx

from app.adapters.storage.openlist import OpenListStorage, login_openlist


def make_storage() -> OpenListStorage:
    return OpenListStorage(
        base_url="http://nas:5244",
        token="jwt-token",
        client=httpx.Client(),
    )


@respx.mock
def test_list_files_recurses_and_paginates() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.headers["Authorization"] == "jwt-token"
        if body["path"] == "/":
            return httpx.Response(
                200,
                json={
                    "code": 200,
                    "data": {
                        "content": [
                            {
                                "name": "Show",
                                "is_dir": True,
                                "size": 0,
                                "modified": "2025-10-20T15:30:00+08:00",
                            }
                        ],
                        "total": 1,
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "code": 200,
                "data": {
                    "content": [
                        {
                            "name": "Show.S01E01.mkv",
                            "is_dir": False,
                            "size": 123,
                            "modified": "2025-10-20T15:30:00+08:00",
                        },
                        {
                            "name": "poster.jpg",
                            "is_dir": False,
                            "size": 10,
                            "modified": "2025-10-20T15:30:00+08:00",
                        },
                    ],
                    "total": 2,
                },
            },
        )

    respx.post("http://nas:5244/api/fs/list").mock(side_effect=handler)

    entries = list(make_storage().list_files("/"))

    assert [entry.name for entry in entries] == ["Show.S01E01.mkv", "poster.jpg"]
    assert entries[0].path == "/Show/Show.S01E01.mkv"
    assert entries[0].size_bytes == 123
    assert entries[0].mtime_ms > 0


@respx.mock
def test_stat_mkdir_rename_move_and_delete() -> None:
    respx.post("http://nas:5244/api/fs/get").mock(
        return_value=httpx.Response(
            200,
            json={
                "code": 200,
                "data": {
                    "name": "Show.S01E01.mkv",
                    "is_dir": False,
                    "size": 123,
                    "modified": "2025-10-20T15:30:00+08:00",
                },
            },
        )
    )
    respx.post("http://nas:5244/api/fs/mkdir").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    respx.post("http://nas:5244/api/fs/rename").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    move_route = respx.post("http://nas:5244/api/fs/move").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    remove_route = respx.post("http://nas:5244/api/fs/remove").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    storage = make_storage()

    # exists() always sees the mocked file, so use stat directly.
    entry = storage.stat("/Show/Show.S01E01.mkv")
    assert entry.size_bytes == 123
    storage.rename("/Show/old.mkv", "/Show/new.mkv", overwrite=True)
    storage.move("/Show/new.mkv", "/Archive", overwrite=True)
    storage.delete("/Show/new.mkv")

    assert move_route.calls
    assert remove_route.calls


@respx.mock
def test_upload_uses_file_path_header_and_temp_rename(tmp_path: Path) -> None:
    respx.post("http://nas:5244/api/fs/get").mock(
        return_value=httpx.Response(404, json={"code": 404, "message": "not found"})
    )
    put_route = respx.put("http://nas:5244/api/fs/put").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    respx.post("http://nas:5244/api/fs/rename").mock(
        return_value=httpx.Response(200, json={"code": 200, "data": None})
    )
    local = tmp_path / "episode.nfo"
    local.write_text("<episodedetails />", encoding="utf-8")

    storage = make_storage()
    assert storage.upload(str(local), "/Show/Season 01/episode.nfo") is True

    request = put_route.calls[0].request
    assert request.headers["Authorization"] == "jwt-token"
    assert "/Show/Season%2001/episode.nfo.tmp-" in request.headers["File-Path"]


@respx.mock
def test_login_returns_token() -> None:
    respx.post("http://nas:5244/api/auth/login").mock(
        return_value=httpx.Response(
            200,
            json={"code": 200, "data": {"token": "new-token"}},
        )
    )

    token = login_openlist("http://nas:5244", "admin", "secret")

    assert token == "new-token"
