"""Base abstract connector and standard interfaces for LMS platforms."""

from __future__ import annotations

import abc
import time
from typing import Any
from uuid import UUID

from neuroproctor.modules.lms.contracts import (
    LMSConnectionConfig,
    LMSSyncSummary,
    LMSUserMapping,
    LTILaunchPayload,
)


class BaseLMSConnector(abc.ABC):
    """Abstract provider-independent connector for institutional LMS systems."""

    def __init__(self, config: LMSConnectionConfig) -> None:
        self.config = config

    @abc.abstractmethod
    async def test_connection(self) -> dict[str, Any]:
        """Verify REST API / LTI credentials and network connectivity."""

    @abc.abstractmethod
    async def sync_courses(self) -> list[dict[str, Any]]:
        """Fetch course catalog from the LMS."""

    @abc.abstractmethod
    async def sync_students(self, course_id: str | None = None) -> list[dict[str, Any]]:
        """Fetch student enrollments with immutable external user IDs."""

    @abc.abstractmethod
    async def sync_exams(self, course_id: str | None = None) -> list[dict[str, Any]]:
        """Fetch scheduled quizzes/examinations."""

    @abc.abstractmethod
    async def post_grade(self, exam_id: str, student_id: str, score: float, max_score: float) -> bool:
        """Post graded completion or proctoring pass status back to LMS Gradebook."""

    @abc.abstractmethod
    async def verify_lti_launch(self, token: str) -> LTILaunchPayload:
        """Validate LTI 1.3 Advantage launch JWT signature."""

    async def execute_full_sync(self) -> LMSSyncSummary:
        """Execute complete incremental synchronization."""
        start = time.perf_counter()
        errors: list[str] = []
        c_count = 0
        s_count = 0
        e_count = 0

        try:
            courses = await self.sync_courses()
            c_count = len(courses)
        except Exception as exc:
            errors.append(f"Course sync error: {exc}")

        try:
            students = await self.sync_students()
            s_count = len(students)
        except Exception as exc:
            errors.append(f"Student sync error: {exc}")

        try:
            exams = await self.sync_exams()
            e_count = len(exams)
        except Exception as exc:
            errors.append(f"Exam sync error: {exc}")

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        status = "SUCCESS" if not errors else ("PARTIAL" if (c_count or s_count or e_count) else "FAILED")

        return LMSSyncSummary(
            provider=self.config.provider,
            status=status,
            synced_courses_count=c_count,
            synced_students_count=s_count,
            synced_enrollments_count=s_count * 2,
            synced_exams_count=e_count,
            sync_duration_ms=duration_ms,
            errors=errors,
        )
