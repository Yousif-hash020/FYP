"""Tests for privacy-redacted structured logging and distributed tracing."""

import json
import uuid

from neuroproctor.modules.telemetry.logging import (
    PrivacyRedactor,
    StructuredTelemetryLogger,
    extract_trace_context,
)


def test_privacy_redactor_masks_sensitive_dictionary_keys() -> None:
    sensitive_dict = {
        "user_id": str(uuid.uuid4()),
        "password": "SuperSecretPassword123!",
        "auth_token": "Bearer eyJhbGciOi...",
        "session_cookie": "sess_abc123xyz",
        "biometric_embedding": [0.123, 0.456, 0.789],
        "private_key": "synthetic private key fixture",
        "nested": {
            "candidate_pin": "9988",
            "normal_score": 98.5,
        },
    }
    redacted = PrivacyRedactor.redact_value("context", sensitive_dict)

    assert redacted["password"] == "[REDACTED]"  # noqa: S105 -- synthetic test value, never a credential
    assert redacted["auth_token"] == "[REDACTED]"  # noqa: S105 -- synthetic test value, never a credential
    assert redacted["session_cookie"] == "[REDACTED]"
    assert redacted["biometric_embedding"] == "[REDACTED]"
    assert redacted["private_key"] == "[REDACTED]"
    assert redacted["nested"]["candidate_pin"] == "[REDACTED]"
    assert redacted["nested"]["normal_score"] == 98.5


def test_privacy_redactor_masks_email_and_tokens_in_strings() -> None:
    text_with_pii = (
        "Candidate student.john@university.edu presented Authorization: Bearer token123abc456 "
        "and JWT eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozG69w"
    )
    redacted = PrivacyRedactor.redact_string(text_with_pii)

    assert "student.john@university.edu" not in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "token123abc456" not in redacted
    assert "Bearer [REDACTED]" in redacted
    assert "[REDACTED_JWT]" in redacted


def test_extract_trace_context_from_w3c_traceparent() -> None:
    # W3C format: version-trace_id-parent_id-flags
    trace_id_32 = "4bf92f3577b34da6a3ce929d0e0e4736"
    parent_id_16 = "00f067aa0ba902b7"
    header = f"00-{trace_id_32}-{parent_id_16}-01"

    ctx = extract_trace_context({"traceparent": header})
    assert ctx.trace_id == trace_id_32
    assert ctx.parent_span_id == parent_id_16
    assert ctx.sampled is True
    assert len(ctx.span_id or "") == 16


def test_extract_trace_context_from_x_trace_id() -> None:
    custom_trace = "trace-custom-9988-aabb"
    ctx = extract_trace_context({"x-trace-id": custom_trace})
    assert ctx.trace_id == custom_trace
    assert ctx.sampled is True


def test_structured_logger_emits_redacted_json() -> None:
    logger = StructuredTelemetryLogger("test.telemetry")
    formatted = logger.format_record(
        event="user_login_attempt",
        trace_id="trace-123",
        request_id="req-456",
        tenant_id="inst-789",
        duration_ms=45.67,
        status_code=200,
        context={"password": "raw_password", "action": "authenticate"},
    )
    parsed = json.loads(formatted)
    assert parsed["event"] == "user_login_attempt"
    assert parsed["trace_id"] == "trace-123"
    assert parsed["request_id"] == "req-456"
    assert parsed["context"]["password"] == "[REDACTED]"  # noqa: S105 -- synthetic test value, never a credential
    assert parsed["context"]["action"] == "authenticate"
