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
    assert profile.human_review_status == "NO FLAGGED EVENTS"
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
    assert profile.human_review_status == "REVIEW NEEDED"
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
    assert profile.human_review_status == "ALL OBSERVATIONS RESOLVED"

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
