"""Unit tests for cryptographic SHA-256 hash chaining and tamper detection."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from neuroproctor.modules.incidents.contracts import IncidentActionView
from neuroproctor.modules.incidents.repository import (
    GENESIS_PREV_HASH,
    compute_event_hash,
)


def make_action(
    institution_id: UUID,
    incident_id: UUID,
    prev_hash: str,
    action_type: str,
    actor_id: UUID,
    created_at: datetime,
    notes: str,
) -> IncidentActionView:
    event_sha256 = compute_event_hash(
        prev_hash=prev_hash,
        incident_id=incident_id,
        action_type=action_type,
        actor_id=actor_id,
        created_at=created_at,
        notes=notes,
    )
    return IncidentActionView(
        id=uuid4(),
        institution_id=institution_id,
        incident_id=incident_id,
        actor_id=actor_id,
        action_type=action_type,
        from_status=None,
        to_status="DETECTED",
        notes=notes,
        prev_hash=prev_hash,
        event_sha256=event_sha256,
        created_at=created_at,
    )


def test_compute_event_hash_deterministic() -> None:
    incident_id = uuid4()
    actor_id = uuid4()
    t0 = datetime(2026, 10, 23, 12, 0, 0, tzinfo=UTC)

    h1 = compute_event_hash(
        prev_hash=GENESIS_PREV_HASH,
        incident_id=incident_id,
        action_type="CREATE",
        actor_id=actor_id,
        created_at=t0,
        notes="First note",
    )
    h2 = compute_event_hash(
        prev_hash=GENESIS_PREV_HASH,
        incident_id=incident_id,
        action_type="CREATE",
        actor_id=actor_id,
        created_at=t0,
        notes="First note",
    )
    assert h1 == h2
    assert len(h1) == 64

    # Any change modifies the hash
    h3 = compute_event_hash(
        prev_hash=GENESIS_PREV_HASH,
        incident_id=incident_id,
        action_type="CREATE",
        actor_id=actor_id,
        created_at=t0,
        notes="Different note",
    )
    assert h1 != h3


def test_valid_chain_verification() -> None:
    institution_id = uuid4()
    incident_id = uuid4()
    actor_id = uuid4()
    t0 = datetime(2026, 10, 23, 12, 0, 0, tzinfo=UTC)

    a0 = make_action(
        institution_id, incident_id, GENESIS_PREV_HASH, "CREATE", actor_id, t0, "Initial"
    )
    t1 = t0 + timedelta(minutes=5)
    a1 = make_action(
        institution_id, incident_id, a0.event_sha256, "STATUS_CHANGE", actor_id, t1, "Review begun"
    )
    t2 = t1 + timedelta(minutes=10)
    a2 = make_action(
        institution_id, incident_id, a1.event_sha256, "ADD_NOTE", actor_id, t2, "Additional note"
    )

    # Verify chain logic using verify_chain algorithm
    actions = [a0, a1, a2]
    expected_prev = GENESIS_PREV_HASH
    for action in actions:
        assert action.prev_hash == expected_prev
        computed = compute_event_hash(
            prev_hash=action.prev_hash,
            incident_id=incident_id,
            action_type=action.action_type,
            actor_id=action.actor_id,
            created_at=action.created_at,
            notes=action.notes,
        )
        assert computed == action.event_sha256
        expected_prev = action.event_sha256


def test_tampered_notes_detected() -> None:
    institution_id = uuid4()
    incident_id = uuid4()
    actor_id = uuid4()
    t0 = datetime(2026, 10, 23, 12, 0, 0, tzinfo=UTC)

    a0 = make_action(
        institution_id, incident_id, GENESIS_PREV_HASH, "CREATE", actor_id, t0, "Original note"
    )

    # Malicious modification of the note
    tampered_a0 = a0.model_copy(update={"notes": "Forged exoneration note"})

    computed = compute_event_hash(
        prev_hash=tampered_a0.prev_hash,
        incident_id=incident_id,
        action_type=tampered_a0.action_type,
        actor_id=tampered_a0.actor_id,
        created_at=tampered_a0.created_at,
        notes=tampered_a0.notes,
    )
    assert computed != tampered_a0.event_sha256


def test_tampered_timestamp_detected() -> None:
    institution_id = uuid4()
    incident_id = uuid4()
    actor_id = uuid4()
    t0 = datetime(2026, 10, 23, 12, 0, 0, tzinfo=UTC)

    a0 = make_action(
        institution_id, incident_id, GENESIS_PREV_HASH, "CREATE", actor_id, t0, "Original note"
    )

    tampered_time = t0 + timedelta(seconds=1)
    tampered_a0 = a0.model_copy(update={"created_at": tampered_time})

    computed = compute_event_hash(
        prev_hash=tampered_a0.prev_hash,
        incident_id=incident_id,
        action_type=tampered_a0.action_type,
        actor_id=tampered_a0.actor_id,
        created_at=tampered_a0.created_at,
        notes=tampered_a0.notes,
    )
    assert computed != tampered_a0.event_sha256


def test_broken_prev_hash_detected() -> None:
    institution_id = uuid4()
    incident_id = uuid4()
    actor_id = uuid4()
    t0 = datetime(2026, 10, 23, 12, 0, 0, tzinfo=UTC)

    a0 = make_action(
        institution_id, incident_id, GENESIS_PREV_HASH, "CREATE", actor_id, t0, "Genesis"
    )
    t1 = t0 + timedelta(minutes=5)
    # Give a1 an invalid prev_hash
    a1 = make_action(
        institution_id, incident_id, "f" * 64, "ADD_NOTE", actor_id, t1, "Invalid prev hash"
    )

    assert a1.prev_hash != a0.event_sha256
