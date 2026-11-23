"""Focused integration and accuracy test for Candidate Risk Engine, Attribution, and Gaze Policies.

NP-INTELLIGENCE-01 Phase 10 & 13 Verification:
A. Normal writing behavior -> zero suspicion, not flagged.
B. Candidate looks left continuously -> qualifying reviewable gaze observation (+5 pts).
C. Candidate looks right repeatedly -> qualifying reviewable gaze observation (+5 pts).
D. SP23-BCS-158 verified -> event attributed to that candidate only.
E. Phone detected in candidate zone -> candidate-attributed (+20 pts).
F. Phone detected in room (unattributed) -> session-level, candidate score unchanged.
G. False positive dismissed -> score recalculates transparently.
"""

import pytest
import time
from uuid import uuid4
import numpy as np

from neuroproctor.modules.ai_orchestrator.risk_engine import (
    CandidateRiskEngine,
    ReliableAlertIngestionQueue,
    SCORING_POLICY_VERSION,
)


def test_candidate_risk_scoring_and_attribution():
    engine = CandidateRiskEngine()
    session_id = str(uuid4())
    roll_num = "SP23-BCS-158"
    student_uuid = str(uuid4())

    # 1. Register candidate
    engine.register_candidate(
        group_session_id=session_id,
        student_id=student_uuid,
        roll_number=roll_num,
        student_name="Hamza Riaz",
        identity_status="MATCH_VERIFIED",
        attendance_status="PRESENT",
        track_id=1,
    )

    # Initially zero flagged events
    profile = engine.get_candidate_profile(session_id, roll_num)
    assert profile.provisional_risk_score == 0
    assert profile.human_review_status == "LOW REVIEW PRIORITY"
    assert profile.review_priority_band == "Low Review Priority"
    assert profile.active_event_count == 0

    # 2. Candidate looks left sustained -> +5 points
    ev1_id = str(uuid4())
    engine.record_event(
        group_session_id=session_id,
        event_id=ev1_id,
        event_type="looking_left",
        severity="MEDIUM",
        student_id=student_uuid,
        roll_number=roll_num,
        track_id=1,
        duration_seconds=1.8,
        details="Sustained lateral left gaze (yaw: -28.4°)",
    )

    profile = engine.get_candidate_profile(session_id, roll_num)
    assert profile.provisional_risk_score == 5
    assert profile.active_event_count == 1
    assert profile.human_review_status == "OBSERVATIONS PENDING REVIEW"
    assert profile.review_priority_band == "Low Review Priority"
    assert profile.event_categories["gaze"] == 1

    # 3. Candidate associated phone -> +20 points
    ev2_id = str(uuid4())
    engine.record_event(
        group_session_id=session_id,
        event_id=ev2_id,
        event_type="phone_detected_candidate",
        severity="CRITICAL",
        student_id=student_uuid,
        roll_number=roll_num,
        track_id=1,
        details="Unauthorized phone in candidate zone",
    )

    profile = engine.get_candidate_profile(session_id, roll_num)
    assert profile.provisional_risk_score == 25  # 5 + 20 = 25
    assert profile.active_event_count == 2
    assert profile.review_priority_band == "Review Recommended"
    assert profile.event_categories["phone"] == 1

    # 4. Unattributed phone detected in room -> MUST NOT change candidate score!
    room_ev_id = str(uuid4())
    engine.record_event(
        group_session_id=session_id,
        event_id=room_ev_id,
        event_type="phone_detected_room",
        severity="HIGH",
        student_id=None,
        roll_number=None,
        track_id=None,
        details="Mobile phone detected in room aisle (unassigned)",
    )

    # Score of SP23-BCS-158 MUST REMAIN 25
    profile = engine.get_candidate_profile(session_id, roll_num)
    assert profile.provisional_risk_score == 25
    assert profile.active_event_count == 2

    # Verify unattributed room event is tracked at session level
    unattributed = engine.get_unattributed_events(session_id)
    assert len(unattributed) == 1
    assert unattributed[0]["event_id"] == room_ev_id

    # 5. Human review: dismiss ev1 (looking_left was false positive glare)
    engine.update_event_status(session_id, ev1_id, "DISMISSED")

    # Score MUST drop from 25 to 20!
    profile = engine.get_candidate_profile(session_id, roll_num)
    assert profile.provisional_risk_score == 20
    assert profile.active_event_count == 1
    assert profile.dismissed_event_count == 1

    # 6. Human review: resolve phone alert
    engine.update_event_status(session_id, ev2_id, "RESOLVED")
    profile = engine.get_candidate_profile(session_id, roll_num)
    assert profile.provisional_risk_score == 20  # Kept in score history until dismissed, but active count is 0
    assert profile.active_event_count == 0
    assert profile.resolved_event_count == 1
    assert profile.human_review_status == "RESOLVED (INVIGILATOR REVIEW)"

    # 7. Deduplication check: re-recording the same event_id does not double count
    engine.record_event(
        group_session_id=session_id,
        event_id=ev2_id,
        event_type="phone_detected_candidate",
        severity="CRITICAL",
        student_id=student_uuid,
        roll_number=roll_num,
        track_id=1,
    )
    profile = engine.get_candidate_profile(session_id, roll_num)
    assert len(profile.events) == 2  # exactly ev1 and ev2


def test_second_candidate_isolation():
    engine = CandidateRiskEngine()
    session_id = str(uuid4())

    # Candidate 1: SP23-BCS-158
    engine.register_candidate(session_id, "uuid-1", "SP23-BCS-158", "Hamza Riaz", track_id=1)
    # Candidate 2: SP23-BCS-156
    engine.register_candidate(session_id, "uuid-2", "SP23-BCS-156", "Ali Khan", track_id=2)

    # Flag candidate 1 with phone
    engine.record_event(
        group_session_id=session_id,
        event_id="ev-p1",
        event_type="phone_detected_candidate",
        severity="CRITICAL",
        student_id="uuid-1",
        roll_number="SP23-BCS-158",
        track_id=1,
    )

    # Flag candidate 2 with right gaze
    engine.record_event(
        group_session_id=session_id,
        event_id="ev-g2",
        event_type="looking_right",
        severity="MEDIUM",
        student_id="uuid-2",
        roll_number="SP23-BCS-156",
        track_id=2,
    )

    prof1 = engine.get_candidate_profile(session_id, "SP23-BCS-158")
    prof2 = engine.get_candidate_profile(session_id, "SP23-BCS-156")

    assert prof1.provisional_risk_score == 20
    assert prof1.event_categories["phone"] == 1
    assert prof1.event_categories["gaze"] == 0

    assert prof2.provisional_risk_score == 5
    assert prof2.event_categories["phone"] == 0
    assert prof2.event_categories["gaze"] == 1


def test_spatial_discontinuity_and_cache_invalidation():
    """Verify that tracking loss and spatial bounding box jumps invalidate identity cache."""
    from neuroproctor.modules.ai_orchestrator.inference_service import CentralFaceAIService

    # 1. Spatial discontinuity check: centroid shift > 75px
    prev_bbox = (100.0, 100.0, 200.0, 200.0)
    shifted_bbox = (250.0, 100.0, 350.0, 200.0)  # shift = 150px > 75px
    assert CentralFaceAIService._check_spatial_discontinuity(prev_bbox, shifted_bbox) is True

    # Small smooth movement (centroid shift = 10px, IoU ~ 0.82) -> continuous
    smooth_bbox = (110.0, 105.0, 210.0, 205.0)
    assert CentralFaceAIService._check_spatial_discontinuity(prev_bbox, smooth_bbox) is False

    # Scale jump (area ratio > 2.0 or < 0.5)
    tiny_bbox = (120.0, 120.0, 150.0, 150.0)  # area = 900 vs 10000 -> ratio < 0.5
    assert CentralFaceAIService._check_spatial_discontinuity(prev_bbox, tiny_bbox) is True


def test_shared_desk_ambiguous_phone_isolation():
    """Verify that a phone overlapping two candidate desks is relegated to room observation without penalizing candidates."""
    engine = CandidateRiskEngine()
    session_id = str(uuid4())

    # Two adjacent candidates at desk
    engine.register_candidate(session_id, "u-1", "SP23-BCS-101", "Student One", track_id=1)
    engine.register_candidate(session_id, "u-2", "SP23-BCS-102", "Student Two", track_id=2)

    # Phone is in shared zone -> marked unattributed (student_id = None)
    room_ev_id = str(uuid4())
    engine.record_event(
        group_session_id=session_id,
        event_id=room_ev_id,
        event_type="phone_detected_room",
        severity="HIGH",
        student_id=None,
        roll_number=None,
        track_id=None,
        details="Shared desk phone detected between candidates",
    )

    prof1 = engine.get_candidate_profile(session_id, "SP23-BCS-101")
    prof2 = engine.get_candidate_profile(session_id, "SP23-BCS-102")

    # Neither student should receive a score penalty
    assert prof1.provisional_risk_score == 0
    assert prof1.review_priority_band == "Low Review Priority"
    assert prof2.provisional_risk_score == 0
    assert prof2.review_priority_band == "Low Review Priority"

    unattributed = engine.get_unattributed_events(session_id)
    assert len(unattributed) == 1
    assert unattributed[0]["event_id"] == room_ev_id


def test_gaze_episode_deduplication():
    """Verify that continuous gaze lookaways trigger exactly one alert per episode."""
    engine = CandidateRiskEngine()
    session_id = str(uuid4())
    student_uuid = str(uuid4())
    roll_num = "SP23-BCS-158"

    engine.register_candidate(session_id, student_uuid, roll_num, track_id=1)

    ev_id = str(uuid4())
    # First continuous episode
    engine.record_event(
        group_session_id=session_id,
        event_id=ev_id,
        event_type="looking_left",
        severity="MEDIUM",
        student_id=student_uuid,
        roll_number=roll_num,
        track_id=1,
        duration_seconds=2.0,
    )

    # Re-recording same event_id or duplicate within episode
    engine.record_event(
        group_session_id=session_id,
        event_id=ev_id,
        event_type="looking_left",
        severity="MEDIUM",
        student_id=student_uuid,
        roll_number=roll_num,
        track_id=1,
        duration_seconds=5.0,
    )

    prof = engine.get_candidate_profile(session_id, roll_num)
    assert prof.provisional_risk_score == 5
    assert prof.active_event_count == 1

    # After returning to center and looking away in a new episode
    ev2_id = str(uuid4())
    # Advance time simulate new episode
    engine.record_event(
        group_session_id=session_id,
        event_id=ev2_id,
        event_type="looking_right",
        severity="MEDIUM",
        student_id=student_uuid,
        roll_number=roll_num,
        track_id=1,
        duration_seconds=1.8,
    )
    prof = engine.get_candidate_profile(session_id, roll_num)
    assert prof.provisional_risk_score == 10
    assert prof.active_event_count == 2


def test_database_risk_score_reconstruction_resilience():
    """Verify reconstruct_session_from_database safely hydrates without exceptions."""
    engine = CandidateRiskEngine()
    dummy_session = str(uuid4())
    # Safely reconstructs even if session not in DB
    engine.reconstruct_session_from_database(dummy_session)
    prof = engine.get_candidate_profile(dummy_session, "NONEXISTENT")
    assert prof.provisional_risk_score == 0
    assert prof.review_priority_band == "Insufficient Evidence / Not Assessable"


def test_database_risk_score_reconstruction_real_persistent_db():
    """Verify durable state recovery from authentic session GS-8D040E98 in persistent DB."""
    engine = CandidateRiskEngine()
    sid_str = "4d346cd45d034b66ad59b423665d7ec5"
    engine.reconstruct_session_from_database(sid_str)
    profiles = engine.get_session_profiles(sid_str)

    # 3 enrolled candidates in the persistent database
    assert len(profiles) == 3
    rolls = {p.roll_number for p in profiles}
    assert "SP23-BCS-158" in rolls
    assert "SP23-BCS-183" in rolls
    assert "SP23-BCS-156" in rolls

    # Candidate 158 is present
    p158 = next(p for p in profiles if p.roll_number == "SP23-BCS-158")
    assert p158.student_name == "Muhammade Yousaf"
    assert p158.human_review_status == "LOW REVIEW PRIORITY"

    # 6 historical alerts preserved as session observations
    unattributed = engine.get_unattributed_events(sid_str)
    assert len(unattributed) == 6
    types = {u["event_type"] for u in unattributed}
    assert "PHONE_DETECTED" in types
    assert "IDENTITY_MISMATCH" in types


def test_reliable_alert_ingestion_queue_spillover():
    """Verify that backpressure does not silently discard confirmed events, but buffers them in spillover."""
    queue = ReliableAlertIngestionQueue(maxsize=2)
    session_id = uuid4()

    # Create dummy items
    success1 = queue.enqueue(
        alert_repo=None,
        group_session_id=session_id,
        camera_source="laptop_webcam",
        exam_id=None,
        institution_id=None,
        student_id=None,
        alert_dict={"event_id": "ev-1", "severity": "HIGH"},
        base_event_type="phone_detected",
    )
    success2 = queue.enqueue(
        alert_repo=None,
        group_session_id=session_id,
        camera_source="laptop_webcam",
        exam_id=None,
        institution_id=None,
        student_id=None,
        alert_dict={"event_id": "ev-2", "severity": "HIGH"},
        base_event_type="phone_detected",
    )
    # 3rd item overflows queue maxsize=2
    success3 = queue.enqueue(
        alert_repo=None,
        group_session_id=session_id,
        camera_source="laptop_webcam",
        exam_id=None,
        institution_id=None,
        student_id=None,
        alert_dict={"event_id": "ev-3", "severity": "HIGH"},
        base_event_type="phone_detected",
    )

    assert success1 is True
    assert success2 is True
    assert success3 is True
    assert len(queue._spillover_buffer) == 1
    assert queue._spillover_buffer[0].alert_dict["event_id"] == "ev-3"
    assert queue.stats["total_dropped_overflow"] == 0


