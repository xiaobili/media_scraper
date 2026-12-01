from __future__ import annotations

from fastapi.testclient import TestClient


def test_openapi_includes_error_schema_and_per_operation_errors(
    client: TestClient,
) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert "ErrorResponse" in schema["components"]["schemas"]
    source_create = schema["paths"]["/api/v1/sources"]["post"]
    assert "401" in source_create["responses"]
    assert "403" in source_create["responses"]
    assert source_create["responses"]["403"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ErrorResponse"
    }


def test_openapi_uses_typed_schemas_for_loose_json_fields(
    client: TestClient,
) -> None:
    schema = client.get("/openapi.json").json()
    components = schema["components"]["schemas"]

    assert "LibraryExclusions-Output" in components
    assert "LibraryTemplates-Output" in components
    assert "PlanSidecars" in components
    assert "TaskParams" in components
    assert "TaskCounts" in components
    assert "TaskResult" in components

    assert components["LibraryOut"]["properties"]["exclusions"]["$ref"].endswith(
        "/LibraryExclusions-Output"
    )
    assert components["LibraryOut"]["properties"]["templates"]["$ref"].endswith(
        "/LibraryTemplates-Output"
    )
    assert components["PlanItemOut"]["properties"]["sidecars"]["$ref"].endswith(
        "/PlanSidecars"
    )
    assert components["TaskOut"]["properties"]["params"]["$ref"].endswith(
        "/TaskParams"
    )
    assert components["TaskOut"]["properties"]["counts"]["$ref"].endswith(
        "/TaskCounts"
    )
    result_schema = components["TaskOut"]["properties"]["result"]["anyOf"]
    assert any(
        item.get("$ref", "").endswith("/TaskResult") for item in result_schema
    )
    assert components["LibraryCreate"]["properties"]["exclusions"]["$ref"].endswith(
        "/LibraryExclusions-Input"
    )


def _parameter(
    schema: dict, path: str, method: str, name: str
) -> dict:
    for parameter in schema["paths"][path][method]["parameters"]:
        if parameter["name"] == name:
            return parameter
    raise AssertionError(f"missing parameter {name}")


def test_openapi_exposes_strm_plan_enums(client: TestClient) -> None:
    components = client.get("/openapi.json").json()["components"]["schemas"]

    assert components["PlanOut"]["properties"]["kind"]["enum"] == [
        "apply",
        "undo",
        "strm",
    ]
    assert components["PlanOut"]["properties"]["mode"]["enum"] == [
        "rename_in_place",
        "archive",
        "local_mirror",
        "openlist_mirror",
    ]
    assert components["PlanItemOut"]["properties"]["action"]["enum"] == [
        "rename",
        "archive",
        "undo",
        "strm",
    ]
    assert components["PlanCreateRequest"]["properties"]["mode"]["enum"] == [
        "rename_in_place",
        "archive",
    ]
    assert components["PlanOut"]["properties"]["summary"]["$ref"].endswith(
        "/PlanSummary"
    )


def test_openapi_query_parameters_are_enums(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    state = _parameter(
        schema,
        "/api/v1/libraries/{library_id}/series",
        "get",
        "state",
    )
    assert state["schema"]["anyOf"][0]["enum"] == [
        "unmatched",
        "low_confidence",
        "matched",
        "locked",
        "ignored",
    ]

    task_status = _parameter(schema, "/api/v1/tasks", "get", "status")
    assert "interrupted" in task_status["schema"]["anyOf"][0]["enum"]

    task_type = _parameter(schema, "/api/v1/tasks", "get", "type")
    assert task_type["schema"]["anyOf"][0]["enum"] == [
        "scan",
        "match",
        "scrape",
        "plan",
        "execute",
        "undo",
        "cleanup",
    ]

    plan_status = _parameter(schema, "/api/v1/plans", "get", "status")
    assert "partially_undone" in plan_status["schema"]["anyOf"][0]["enum"]
