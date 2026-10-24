"""Deterministic Sandbox / Fake SIS and LMS provider implementation."""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.integrations.contracts import (
    ExternalPersonRecord,
    ExternalRosterRecord,
    ExternalScheduleRecord,
    IntegrationConfigView,
    ProviderType,
)
from neuroproctor.modules.integrations.ports import SISProviderPort


class SandboxSISProvider(SISProviderPort):
    """Deterministic fake provider for local testing, LTI 1.3 / Canvas / Moodle simulations."""

    def __init__(self, simulate_outage: bool = False, outage_error_code: int = 503) -> None:
        self.simulate_outage = simulate_outage
        self.outage_error_code = outage_error_code

    async def fetch_rosters(
        self,
        config: IntegrationConfigView,
    ) -> list[ExternalRosterRecord]:
        if self.simulate_outage:
            raise ApiError(
                "PROVIDER_OUTAGE",
                f"External {config.provider_type} SIS/LMS provider is temporarily unavailable",
                self.outage_error_code,
            )

        now = datetime.now(UTC)
        # Generate deterministic rosters with enrolled student records
        cs101_members = [
            ExternalPersonRecord(
                external_id="sis-stud-001",
                display_name="Alice Candidate",
                email="alice.candidate@univ.edu",
                reference="STU001",
                role="student",
            ),
            ExternalPersonRecord(
                external_id="sis-stud-002",
                display_name="Bob Examinee",
                email="bob.examinee@univ.edu",
                reference="STU002",
                role="student",
            ),
            ExternalPersonRecord(
                external_id="sis-prof-001",
                display_name="Dr. Charles Professor",
                email="charles.prof@univ.edu",
                reference="STAFF001",
                role="instructor",
            ),
        ]

        cs202_members = [
            ExternalPersonRecord(
                external_id="sis-stud-003",
                display_name="Diana Scholar",
                email="diana.scholar@univ.edu",
                reference="STU003",
                role="student",
            ),
            ExternalPersonRecord(
                external_id="sis-stud-004",
                display_name="Evan Learner",
                email="evan.learner@univ.edu",
                reference="STU004",
                role="student",
            ),
        ]

        return [
            ExternalRosterRecord(
                external_course_id="crs-cs101-2026",
                course_code="CS101",
                course_name="CS101: Introduction to Computer Science",
                members=cs101_members,
            ),
            ExternalRosterRecord(
                external_course_id="crs-cs202-2026",
                course_code="CS202",
                course_name="CS202: Data Structures and Algorithms",
                members=cs202_members,
            ),
        ]

    async def fetch_schedules(
        self,
        config: IntegrationConfigView,
    ) -> list[ExternalScheduleRecord]:
        if self.simulate_outage:
            raise ApiError(
                "PROVIDER_OUTAGE",
                f"External {config.provider_type} SIS/LMS provider is temporarily unavailable",
                self.outage_error_code,
            )

        now = datetime.now(UTC)
        start_time = now + timedelta(days=2)
        end_time = start_time + timedelta(hours=2)

        return [
            ExternalScheduleRecord(
                external_exam_id="sched-midterm-cs101",
                title="CS101 Midterm Examination 2026",
                course_code="CS101",
                start_at=start_time,
                end_at=end_time,
            ),
            ExternalScheduleRecord(
                external_exam_id="sched-midterm-cs202",
                title="CS202 Algorithms Final Assessment",
                course_code="CS202",
                start_at=start_time + timedelta(days=1),
                end_at=end_time + timedelta(days=1),
            ),
        ]

    def validate_webhook(
        self,
        config: IntegrationConfigView,
        raw_body: bytes,
        signature_header: str,
        timestamp_header: str,
    ) -> bool:
        try:
            timestamp = int(timestamp_header)
            current_time = int(time.time())
            # Enforce 5-minute replay window (300 seconds)
            if abs(current_time - timestamp) > 300:
                return False

            # Compute HMAC-SHA256 signature using config's client_id as key base
            expected_sig = hmac.new(
                key=config.client_id.encode("utf-8"),
                msg=f"{timestamp_header}.".encode("utf-8") + raw_body,
                digestmod=hashlib.sha256,
            ).hexdigest()

            return hmac.compare_digest(expected_sig, signature_header)
        except Exception:
            return False
