import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
import pytest
from pydantic import SecretStr, ValidationError

from neuroproctor.modules.attempts.media_access import MediaEligibility
from neuroproctor.modules.media.contracts import MediaGrantRequest, ServiceCapability
from neuroproctor.modules.media.tokens import LiveKitSigner, sources


def student_payload() -> dict[str, object]:
    return {
        "command_id": str(uuid4()),
        "purpose": "student",
        "device_id": str(uuid4()),
        "lease_generation": 1,
    }


def eligibility(**flags: bool) -> MediaEligibility:
    return MediaEligibility(
        institution_id=uuid4(),
        attempt_id=uuid4(),
        exam_id=uuid4(),
        actor_id=uuid4(),
        student_id=uuid4(),
        lease_generation=1,
        policy_version=1,
        deadline=datetime.now(UTC) + timedelta(hours=1),
        camera=flags.get("camera", True),
        screen=flags.get("screen", False),
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("purpose", "recorder"),
        ("purpose", "ai_sampler"),
        ("purpose", "administrator"),
        ("institution_id", str(uuid4())),
        ("student_id", str(uuid4())),
        ("room", "other-room"),
        ("access_token", "forged"),
        ("can_subscribe", True),
        ("can_publish_data", True),
        ("room_admin", True),
        ("sources", ["microphone"]),
        ("lease_generation", True),
        ("lease_generation", "1"),
        ("lease_generation", 0),
        ("device_id", "invalid"),
        ("expires_at", "2030-01-01T00:00:00Z"),
        ("url", "https://other.invalid"),
    ],
)
def test_client_cannot_supply_authority(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        MediaGrantRequest.model_validate({**student_payload(), field: value})


def test_student_and_viewer_device_contracts() -> None:
    assert MediaGrantRequest.model_validate(student_payload()).purpose == "student"
    assert MediaGrantRequest(command_id=uuid4(), purpose="invigilator").device_id is None
    for fields in (
        {"command_id": str(uuid4()), "purpose": "student"},
        {**student_payload(), "purpose": "invigilator"},
        {**student_payload(), "device_id": None},
    ):
        with pytest.raises(ValidationError):
            MediaGrantRequest.model_validate(fields)


def decoded(signer: LiveKitSigner, token: SecretStr) -> dict[str, Any]:
    return jwt.decode(
        token.get_secret_value(),
        signer.api_secret.get_secret_value(),
        algorithms=["HS256"],
        issuer=signer.api_key,
        options={"require": ["exp", "nbf", "iat", "sub"]},
    )


def test_student_grant_is_publish_only_and_policy_scoped() -> None:
    eligible = eligibility(screen=True)
    signer = LiveKitSigner("synthetic-key", SecretStr(secrets.token_urlsafe(32)))
    room, participant = uuid4(), uuid4()
    token = signer.participant(
        eligible, "student", room, participant, datetime.now(UTC) + timedelta(seconds=30)
    )
    claims = decoded(signer, token)
    grant = claims["video"]
    assert grant["room"] == str(room) and claims["sub"] == str(participant)
    assert grant["canPublish"] is True and grant["canSubscribe"] is False
    assert grant["canPublishSources"] == ["camera", "screen_share"]
    assert grant["canPublishData"] is False and grant["canUpdateOwnMetadata"] is False
    assert not any(grant[f] for f in ("roomAdmin", "roomCreate", "roomList", "roomRecord"))
    assert "metadata" not in claims and "name" not in claims and "attributes" not in claims
    assert "institution_id" not in claims and "student_id" not in claims
    assert str(token) == "**********" and token.get_secret_value() not in repr(token)
    assert UUID(claims["sub"]) != eligible.student_id


def test_viewer_grant_cannot_publish_data_sources_or_administer() -> None:
    signer = LiveKitSigner("synthetic-key", SecretStr(secrets.token_urlsafe(32)))
    claims = decoded(
        signer,
        signer.participant(
            eligibility(camera=True, screen=True),
            "invigilator",
            uuid4(),
            uuid4(),
            datetime.now(UTC) + timedelta(seconds=30),
        ),
    )
    grant = claims["video"]
    assert grant["canSubscribe"] is True and grant["canPublish"] is False
    assert grant["canPublishSources"] == [] and grant["canPublishData"] is False
    assert grant["roomAdmin"] is False and grant["roomRecord"] is False


@pytest.mark.parametrize("seconds", [-1, 0, 61, 3600])
def test_token_deadline_is_bounded(seconds: int) -> None:
    signer = LiveKitSigner("synthetic-key", SecretStr(secrets.token_urlsafe(32)))
    with pytest.raises(ValueError):
        signer.participant(
            eligibility(),
            "student",
            uuid4(),
            uuid4(),
            datetime.now(UTC) + timedelta(seconds=seconds),
        )


def test_policy_cannot_enable_unspecified_sources() -> None:
    assert sources(eligibility(camera=False, screen=False)) == []
    signer = LiveKitSigner("synthetic-key", SecretStr(secrets.token_urlsafe(32)))
    with pytest.raises(ValueError):
        signer.participant(
            eligibility(camera=False),
            "student",
            uuid4(),
            uuid4(),
            datetime.now(UTC) + timedelta(seconds=30),
        )
    assert sources(eligibility(screen=True)) == ["camera", "screen_share"]
    with pytest.raises(ValidationError):
        MediaEligibility.model_validate({**eligibility().model_dump(), "microphone": True})


def test_invalid_signature_issuer_and_expiry_rejected() -> None:
    signer = LiveKitSigner("synthetic-key", SecretStr(secrets.token_urlsafe(32)))
    token = signer.participant(
        eligibility(), "student", uuid4(), uuid4(), datetime.now(UTC) + timedelta(seconds=30)
    )
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token.get_secret_value(), secrets.token_urlsafe(32), algorithms=["HS256"])
    with pytest.raises(jwt.InvalidIssuerError):
        jwt.decode(
            token.get_secret_value(),
            signer.api_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer="wrong-issuer",
        )
    claims = decoded(signer, token)
    claims["exp"] = int(datetime.now(UTC).timestamp()) - 1
    expired = jwt.encode(claims, signer.api_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(expired, signer.api_secret.get_secret_value(), algorithms=["HS256"])


def test_control_capabilities_room_scoped_and_not_browser_contract() -> None:
    signer = LiveKitSigner("synthetic-key", SecretStr(secrets.token_urlsafe(32)))
    room = uuid4()
    for create in (True, False):
        claims = jwt.decode(
            signer.administration(room, create=create).get_secret_value(),
            signer.api_secret.get_secret_value(),
            algorithms=["HS256"],
        )
        assert claims["video"]["room"] == str(room)
        assert claims["video"]["roomCreate"] is create
        assert claims["video"]["roomAdmin"] is (not create)
        assert claims["video"]["roomList"] is False
        assert claims["video"]["canSubscribe"] is False
    for purpose in ("recorder", "ai_sampler"):
        capability = ServiceCapability.model_validate({"purpose": purpose})
        assert capability.can_publish is False and capability.can_administer is False
        with pytest.raises(ValidationError):
            ServiceCapability.model_validate({"purpose": purpose, "can_publish": True})
