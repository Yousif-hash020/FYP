from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OIDCChallenge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str
    nonce: str
    code_verifier: str
    return_to: str


class VerifiedIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issuer: str
    subject: str
    display_name: str
    email: str | None = None
    authenticated_at: int
    institution_id: UUID | None = None


class UserSession(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    csrf_token: str
    issuer: str
    subject: str
    display_name: str
    email: str | None = None
    authenticated_at: int
    expires_at: int
    issued_at_ms: int = Field(default=0, ge=0)
    session_epoch: int | None = Field(default=None, ge=0)
    schema_version: str = Field(default="1.2", frozen=True)
    institution_id: UUID | None = None
    role: str | None = Field(default=None)


# Re-export admin models for unified identity persistence registration
from neuroproctor.modules.identity.admin_models import (  # noqa: E402
    AdminAuditLogRow,
    AdminCredential,
    AdminCredentialRow,
)
