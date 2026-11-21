from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/context"),
        ("GET", f"/principals/{uuid4()}"),
        ("GET", "/assignments"),
        ("POST", "/assignments"),
        ("DELETE", f"/assignments/{uuid4()}"),
        ("PATCH", f"/principals/{uuid4()}/status"),
        ("GET", "/audit"),
    ],
)
def test_every_authorization_route_denies_without_configured_identity(
    method: str, path: str
) -> None:
    client = TestClient(create_app(Settings(environment="test", oidc_issuer=None)))
    response = client.request(method, f"/api/v1/authorization{path}")
    assert response.status_code == 401
    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_oidc_login_route_denies_when_oidc_not_configured() -> None:
    client = TestClient(create_app(Settings(environment="test", oidc_issuer=None)))
    response = client.get("/api/v1/auth/login")
    assert response.status_code == 503
    assert response.json()["code"] == "OIDC_NOT_CONFIGURED"


def test_authorization_openapi_contract() -> None:
    schema = (
        TestClient(create_app(Settings(environment="test", oidc_issuer=None)))
        .get("/openapi.json")
        .json()
    )
    paths = {p for p in schema["paths"] if p.startswith("/api/v1/authorization/")}
    assert paths == {
        "/api/v1/authorization/context",
        "/api/v1/authorization/principals/{principal_id}",
        "/api/v1/authorization/principals/{principal_id}/status",
        "/api/v1/authorization/assignments",
        "/api/v1/authorization/assignments/{assignment_id}",
        "/api/v1/authorization/audit",
    }
    properties = schema["components"]["schemas"]["GrantRequest"]["properties"]
    assert set(properties) == {"principal_id", "role", "scope_type", "scope_id"}
    assert schema["components"]["schemas"]["GrantRequest"]["additionalProperties"] is False
