from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

OIDCAlgorithm = Literal["RS256", "RS384", "RS512", "ES256", "ES384"]


def _default_algorithms() -> list[OIDCAlgorithm]:
    return ["RS256"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NEUROPROCTOR_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    redis_url: str = "redis://localhost:6379/0"
    authorization_database_url: SecretStr | None = None
    oidc_issuer: str | None = None
    oidc_client_id: str = "neuroproctor-web"
    oidc_client_secret: SecretStr | None = None
    oidc_redirect_uri: str = "http://localhost:8000/api/v1/auth/callback"
    oidc_backchannel_base_url: str | None = None
    oidc_allowed_algorithms: list[OIDCAlgorithm] = Field(
        default_factory=_default_algorithms, min_length=1
    )
    oidc_http_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    oidc_cache_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    oidc_transaction_ttl_seconds: int = Field(default=300, ge=1, le=600)
    session_ttl_seconds: int = Field(default=3600, ge=1, le=28800)
    cookie_secure: bool | None = None
    service_name: str = "neuroproctor-api"
    release: str = "0.1.0"

    @model_validator(mode="after")
    def validate_deployed_identity_security(self) -> "Settings":
        if self.environment in {"staging", "production"}:
            if not self.oidc_issuer or not self.oidc_issuer.startswith("https://"):
                raise ValueError("deployed environments require an HTTPS OIDC issuer")
            if not self.oidc_redirect_uri.startswith("https://"):
                raise ValueError("deployed environments require an HTTPS OIDC redirect URI")
            if self.oidc_client_secret is None:
                raise ValueError("deployed environments require an OIDC client secret")
            if self.oidc_backchannel_base_url is not None:
                raise ValueError("deployed environments cannot rewrite OIDC endpoints")
            if self.cookie_secure is False:
                raise ValueError("deployed environments require Secure cookies")
        return self

    @property
    def expose_docs(self) -> bool:
        return self.environment in {"development", "test"}

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment in {"staging", "production"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
