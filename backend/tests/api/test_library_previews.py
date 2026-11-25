from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.api.test_sources import create_library, create_local_source


def make_library(client: TestClient, media_root: Path) -> tuple[dict, Path]:
    source = create_local_source(client, media_root)
    root = media_root / "tv"
    root.mkdir()
    return create_library(client, source["id"], root), root


def preview_template(
    client: TestClient, library_id: int, body: dict
) -> dict:
    response = client.post(
        f"/api/v1/libraries/{library_id}/templates/preview",
        json=body,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_template_preview_uses_library_default(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "rename_in_place",
            "context": {
                "title": "绝命毒师",
                "year": 2008,
                "season": 1,
                "episode": 1,
                "episode_title": "Pilot",
                "ext": ".mkv",
            },
        },
    )

    assert data["rendered"] == "绝命毒师 - S01E01 - Pilot.mkv"
    assert data["valid"] is True
    assert data["error"] is None
    assert data["warnings"] == []


def test_template_preview_custom_template(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "rename_in_place",
            "template": "{title}.S{season:02}E{episode:02}{ext}",
            "context": {
                "title": "绝命毒师",
                "season": 1,
                "episode": 1,
                "ext": ".mkv",
            },
        },
    )

    assert data["rendered"] == "绝命毒师.S01E01.mkv"
    assert data["valid"] is True


def test_template_preview_rejects_unknown_variables(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "rename_in_place",
            "template": "{title}{bogus}{ext}",
            "context": {"title": "Show", "ext": ".mkv"},
        },
    )

    assert data["valid"] is False
    assert data["error"]
    assert any("bogus" in warning for warning in data["warnings"])


def test_template_preview_rejects_directory_in_rename_mode(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "rename_in_place",
            "template": "{title}/Season {season:02}{ext}",
            "context": {"title": "Show", "season": 1, "ext": ".mkv"},
        },
    )

    assert data["valid"] is False
    assert "目录分隔符" in (data["error"] or "")


def test_template_preview_warns_about_missing_multi_episode_marker(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "rename_in_place",
            "template": "{title} - S{season:02}E{episode:02}{ext}",
            "context": {
                "title": "Show",
                "season": 1,
                "episode": 1,
                "episode_end": 2,
                "ext": ".mkv",
            },
        },
    )

    assert data["valid"] is True
    assert any(
        "episode_end" in warning or "结束集号" in warning
        for warning in data["warnings"]
    )


def test_template_preview_warns_about_empty_variables(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "archive",
            "template": "{title} ({year}){ext}",
            "context": {"title": "Show", "year": None, "ext": ".mkv"},
        },
    )

    assert data["rendered"] == "Show.mkv"
    assert data["valid"] is True
    assert any("year" in warning for warning in data["warnings"])


def test_template_preview_unknown_library(
    admin_client: TestClient,
) -> None:
    response = admin_client.post(
        "/api/v1/libraries/9999/templates/preview",
        json={"mode": "rename_in_place"},
    )

    assert response.status_code == 404
    assert response.json()["code"] == 40401


def test_template_preview_does_not_require_csrf(
    admin_client: TestClient, media_root: Path
) -> None:
    library, _root = make_library(admin_client, media_root)
    admin_client.headers.pop("X-CSRF-Token", None)

    data = preview_template(
        admin_client,
        library["id"],
        {
            "mode": "rename_in_place",
            "context": {"title": "Show", "season": 1, "episode": 1, "ext": ".mkv"},
        },
    )

    assert data["rendered"]


def _seed_exclusion_files(root: Path) -> None:
    show = root / "Show"
    show.mkdir()
    (show / "Show.S01E01.mkv").write_bytes(b"x" * 1024)
    (show / "sample.mkv").write_bytes(b"x" * 1024)
    (show / "notes.txt").write_bytes(b"x" * 1024)
    hidden = root / ".hidden"
    hidden.mkdir()
    (hidden / "Show.S01E01.mkv").write_bytes(b"x" * 1024)


def preview_exclusions(
    client: TestClient, library_id: int, body: dict
) -> dict:
    response = client.post(
        f"/api/v1/libraries/{library_id}/exclusions/preview",
        json=body,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_exclusions_preview_counts_and_reasons(
    admin_client: TestClient, media_root: Path
) -> None:
    library, root = make_library(admin_client, media_root)
    _seed_exclusion_files(root)

    data = preview_exclusions(
        admin_client,
        library["id"],
        {"exclusions": {"min_size_bytes": 0}, "limit": 100},
    )

    assert data["scanned"] == 4
    assert data["allowed"] == 1
    assert data["excluded"] == 3
    assert data["truncated"] is False
    by_path = {sample["relative_path"]: sample for sample in data["samples"]}
    assert by_path["Show/Show.S01E01.mkv"]["allowed"] is True
    assert "关键字" in (by_path["Show/sample.mkv"]["reason"] or "")
    assert "扩展名" in (by_path["Show/notes.txt"]["reason"] or "")
    assert "隐藏" in (by_path[".hidden/Show.S01E01.mkv"]["reason"] or "")


def test_exclusions_preview_uses_library_defaults(
    admin_client: TestClient, media_root: Path
) -> None:
    library, root = make_library(admin_client, media_root)
    _seed_exclusion_files(root)

    data = preview_exclusions(admin_client, library["id"], {})

    assert data["scanned"] == 4
    assert data["allowed"] == 0
    assert data["excluded"] == 4
    assert all(not sample["allowed"] for sample in data["samples"])
    assert any(
        "最小大小" in (sample["reason"] or "")
        for sample in data["samples"]
    )


def test_exclusions_preview_truncates(
    admin_client: TestClient, media_root: Path
) -> None:
    library, root = make_library(admin_client, media_root)
    _seed_exclusion_files(root)

    data = preview_exclusions(
        admin_client,
        library["id"],
        {"exclusions": {"min_size_bytes": 0}, "limit": 2},
    )

    assert data["scanned"] == 2
    assert data["truncated"] is True


def test_exclusions_preview_unknown_library(
    admin_client: TestClient,
) -> None:
    response = admin_client.post(
        "/api/v1/libraries/9999/exclusions/preview",
        json={},
    )

    assert response.status_code == 404
    assert response.json()["code"] == 40401


def test_exclusions_preview_does_not_require_csrf(
    admin_client: TestClient, media_root: Path
) -> None:
    library, root = make_library(admin_client, media_root)
    _seed_exclusion_files(root)
    admin_client.headers.pop("X-CSRF-Token", None)

    data = preview_exclusions(
        admin_client,
        library["id"],
        {"exclusions": {"min_size_bytes": 0}},
    )

    assert data["scanned"] == 4
