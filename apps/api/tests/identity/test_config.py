from typing import Any

import pytest
from pydantic import ValidationError

from neuroproctor.common.config import Settings


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"oidc_issuer": "http://idp.example"}, "HTTPS OIDC issuer"),
        ({"oidc_redirect_uri": "http://app.example/callback"}, "HTTPS OIDC redirect"),
        ({"oidc_client_secret": None}, "OIDC client secret"),
        ({"cookie_secure": False}, "Secure cookies"),
        ({"oidc_backchannel_base_url": "http://keycloak:8080"}, "cannot rewrite"),
    ],
)
def test_deployed_identity_configuration_fails_closed(
    override: dict[str, object], message: str
) -> None:
    # Deliberately invalid, heterogeneous settings exercise runtime validation.
    values: dict[str, Any] = {
        "environment": "production",
        "oidc_issuer": "https://idp.example",
        "oidc_redirect_uri": "https://app.example/api/v1/auth/callback",
        "oidc_client_secret": "test-only-secret",
        "oidc_backchannel_base_url": None,
    }
    values.update(override)
    with pytest.raises(ValidationError, match=message):
        Settings(_env_file=None, **values)
