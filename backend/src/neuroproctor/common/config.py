from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

OIDCAlgorithm = Literal["RS256", "RS384", "RS512", "ES256", "ES384"]


def _default_algorithms() -> list[OIDCAlgorithm]:
    return ["RS256"]


_BACKEND_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NEUROPROCTOR_",
        env_file=str(_BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )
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
    media_enabled: bool = False
    recording_enabled: bool = False
    model_attestation_key: SecretStr | None = None
    evidence_key: SecretStr | None = None
    evidence_worker_url: str | None = None
    evidence_worker_secret: SecretStr | None = None
    media_guard_path: str | None = None
    livekit_url: str | None = None
    livekit_api_key: str | None = None
    livekit_api_secret: SecretStr | None = None
    service_name: str = "neuroproctor-api"
    release: str = "0.1.0"

    @model_validator(mode="after")
    def validate_deployed_identity_security(self) -> "Settings":
        if (
            self.model_attestation_key is not None
            and len(self.model_attestation_key.get_secret_value().encode()) < 32
        ):
            raise ValueError(
                "Model attestations require a separate operator key of at least 32 bytes"
            )
        if self.recording_enabled:
            if (
                not self.media_enabled
                or self.evidence_key is None
                or self.evidence_worker_secret is None
                or not self.evidence_worker_url
            ):
                raise ValueError("Recording requires media, private worker and evidence keys")
            key = self.evidence_key.get_secret_value()
            if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
                raise ValueError("Evidence key must encode 32 random bytes as lowercase hex")
            if len(self.evidence_worker_secret.get_secret_value()) < 32:
                raise ValueError("Private worker authentication requires a strong separate key")
            target = urlsplit(self.evidence_worker_url)
            if (
                target.scheme not in {"http", "https"}
                or not target.hostname
                or target.username
                or target.password
                or target.path not in {"", "/"}
                or target.query
                or target.fragment
            ):
                raise ValueError("Worker address must be a fixed private HTTP origin")
            if self.environment in {"staging", "production"} and target.scheme != "https":
                raise ValueError("Deployed private recording requires HTTPS")
        if self.media_enabled:
            if (
                not self.livekit_url
                or not self.livekit_api_key
                or self.livekit_api_secret is None
                or len(self.livekit_api_secret.get_secret_value()) < 32
                or not self.media_guard_path
            ):
                raise ValueError(
                    "Enabled media requires operator-configured SFU and signing credentials"
                )
            journal = Path(self.media_guard_path)
            if not journal.is_absolute() or journal.suffix != ".sqlite" or journal.is_symlink():
                raise ValueError("Media guard requires an absolute private SQLite journal path")
            target = urlsplit(self.livekit_url)
            if (
                target.scheme not in {"http", "https"}
                or not target.hostname
                or target.username is not None
                or target.password is not None
                or target.path not in {"", "/"}
                or target.query
                or target.fragment
            ):
                raise ValueError(
                    "SFU target must be a fixed HTTP origin without credentials or paths"
                )
            if self.environment in {"staging", "production"} and target.scheme != "https":
                raise ValueError("Deployed SFU control requires HTTPS")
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
