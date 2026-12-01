from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.adapters.db.repositories.strm_artifacts import StrmArtifactRepository
from tests.api.test_sources import create_library, create_local_source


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


def create_openlist_library(
    client: TestClient, source_id: int, root: str = "/media/tv", media_type: str = "tv"
) -> dict:
    response = client.post(
        "/api/v1/libraries",
        json={
            "name": "TV",
            "endpoint_id": source_id,
            "root_path": root,
            "media_type": media_type,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def setup_mirror(client: TestClient, tmp_path: Path) -> tuple[dict, dict, dict]:
    openlist = create_openlist(client)
    (tmp_path / "mirror-root").mkdir()
    mirror = create_local_source(client, tmp_path / "mirror-root")
    library = create_openlist_library(client, openlist["id"])
    return library, openlist, mirror


def put_config(
    client: TestClient,
    library_id: int,
    mirror_id: int,
    root: Path,
    *,
    mode: str = "local_mirror",
    keep_old: bool = False,
):
    return client.put(
        f"/api/v1/libraries/{library_id}/strm",
        json={
            "mode": mode,
            "endpoint_id": mirror_id,
            "root_path": str(root),
            "write_options": {"nfo": True, "poster": True},
            "keep_old_artifacts": keep_old,
        },
    )


def test_configure_local_mirror_for_openlist_library(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)

    response = put_config(
        admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv"
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["strm"]["mode"] == "local_mirror"
    assert data["strm"]["artifact_count"] == 0

    fetched = admin_client.get(f"/api/v1/libraries/{library['id']}/strm")
    assert fetched.status_code == 200
    assert fetched.json()["data"]["root_path"] == str(tmp_path / "mirror-root" / "tv")


def test_local_source_library_rejects_strm(
    admin_client: TestClient, media_root: Path, tmp_path: Path
) -> None:
    local = create_local_source(admin_client, media_root)
    (media_root / "tv").mkdir()
    library = create_library(admin_client, local["id"], media_root / "tv")
    (tmp_path / "mirror-root").mkdir()
    mirror = create_local_source(admin_client, tmp_path / "mirror-root", name="mirror")

    response = put_config(
        admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv"
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_movie_library_rejects_strm(admin_client: TestClient, tmp_path: Path) -> None:
    openlist = create_openlist(admin_client)
    library = create_openlist_library(
        admin_client, openlist["id"], root="/media/movies", media_type="movie"
    )
    (tmp_path / "mirror-root").mkdir()
    mirror = create_local_source(admin_client, tmp_path / "mirror-root")

    response = put_config(
        admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "movies"
    )

    assert response.status_code == 400


def test_destination_type_must_match_mode(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)

    response = put_config(
        admin_client,
        library["id"],
        mirror["id"],
        tmp_path / "mirror-root" / "tv",
        mode="openlist_mirror",
    )

    assert response.status_code == 400


def test_mirror_root_must_be_inside_local_base(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)

    response = put_config(admin_client, library["id"], mirror["id"], Path("/other/tv"))

    assert response.status_code == 400


def test_mirror_root_must_not_overlap_library_root(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    (tmp_path / "mirror-root" / "tv").mkdir()
    create_library(admin_client, mirror["id"], tmp_path / "mirror-root" / "tv", name="Mirror")

    response = put_config(
        admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv"
    )

    assert response.status_code == 409
    assert response.json()["code"] == 40902


def test_later_library_root_cannot_overlap_mirror_root(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    (tmp_path / "mirror-root" / "tv").mkdir()
    put_config(admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv")

    response = admin_client.post(
        "/api/v1/libraries",
        json={
            "name": "Overlap",
            "endpoint_id": mirror["id"],
            "root_path": str(tmp_path / "mirror-root" / "tv"),
            "media_type": "tv",
        },
    )

    assert response.status_code == 409


def test_source_base_path_must_keep_mirror_root(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    put_config(admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv")
    (tmp_path / "mirror-root" / "other").mkdir()

    response = admin_client.patch(
        f"/api/v1/sources/{mirror['id']}",
        json={"base_path": str(tmp_path / "mirror-root" / "other")},
    )

    assert response.status_code == 400


def test_config_change_with_artifacts_requires_keep_old(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    put_config(admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv")
    StrmArtifactRepository(admin_client.app.state.database).upsert(
        library_id=library["id"],
        endpoint_id=mirror["id"],
        series_id=None,
        kind="strm",
        source_path="/media/tv/Show/01.mkv",
        dst_path=str(tmp_path / "mirror-root/tv/01.strm"),
        content_sha256="h",
        content_text="u\n",
        source_url=None,
        size_bytes=1,
        mtime_ms=1,
        state="active",
        now_ms=1,
    )

    blocked = put_config(
        admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "new"
    )
    assert blocked.status_code == 409

    allowed = put_config(
        admin_client,
        library["id"],
        mirror["id"],
        tmp_path / "mirror-root" / "new",
        keep_old=True,
    )
    assert allowed.status_code == 200
    assert admin_client.get(
        f"/api/v1/libraries/{library['id']}/strm"
    ).json()["data"]["artifact_count"] == 0


def test_clear_config_with_artifacts_requires_keep_old(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    put_config(admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv")
    StrmArtifactRepository(admin_client.app.state.database).upsert(
        library_id=library["id"],
        endpoint_id=mirror["id"],
        series_id=None,
        kind="strm",
        source_path="/media/tv/Show/01.mkv",
        dst_path=str(tmp_path / "mirror-root/tv/01.strm"),
        content_sha256="h",
        content_text="u\n",
        source_url=None,
        size_bytes=1,
        mtime_ms=1,
        state="active",
        now_ms=1,
    )

    blocked = admin_client.delete(f"/api/v1/libraries/{library['id']}/strm")
    assert blocked.status_code == 409

    allowed = admin_client.delete(
        f"/api/v1/libraries/{library['id']}/strm?keep_old_artifacts=true"
    )
    assert allowed.status_code == 200
    assert admin_client.get(f"/api/v1/libraries/{library['id']}/strm").json()["data"] is None


def test_delete_library_with_artifacts_requires_keep_old(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    put_config(admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv")
    repo = StrmArtifactRepository(admin_client.app.state.database)
    repo.upsert(
        library_id=library["id"],
        endpoint_id=mirror["id"],
        series_id=None,
        kind="strm",
        source_path="/media/tv/Show/01.mkv",
        dst_path=str(tmp_path / "mirror-root/tv/01.strm"),
        content_sha256="h",
        content_text="u\n",
        source_url=None,
        size_bytes=1,
        mtime_ms=1,
        state="active",
        now_ms=1,
    )

    blocked = admin_client.delete(f"/api/v1/libraries/{library['id']}")
    assert blocked.status_code == 409

    allowed = admin_client.delete(
        f"/api/v1/libraries/{library['id']}?keep_old_artifacts=true"
    )
    assert allowed.status_code == 200
    assert repo.count_active_by_library(library["id"]) == 0


def test_delete_endpoint_used_as_mirror_target_is_blocked(
    admin_client: TestClient, tmp_path: Path
) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    put_config(admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv")

    blocked = admin_client.delete(f"/api/v1/sources/{mirror['id']}")
    assert blocked.status_code == 409
    assert "STRM" in blocked.json()["message"]

    admin_client.delete(
        f"/api/v1/libraries/{library['id']}/strm?keep_old_artifacts=true"
    )
    allowed = admin_client.delete(f"/api/v1/sources/{mirror['id']}")
    assert allowed.status_code == 200


def test_strm_config_requires_csrf(admin_client: TestClient, tmp_path: Path) -> None:
    library, _, mirror = setup_mirror(admin_client, tmp_path)
    del admin_client.headers["X-CSRF-Token"]

    response = put_config(
        admin_client, library["id"], mirror["id"], tmp_path / "mirror-root" / "tv"
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301
