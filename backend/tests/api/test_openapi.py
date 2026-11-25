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
