"""Exam domain access adapter for SIS/LMS university integrations."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.exams.models import EnrollmentRow, ExamRow, PolicyRow
from neuroproctor.modules.integrations.contracts import ExternalScheduleRecord
from neuroproctor.modules.integrations.ports import ExamIntegrationPort, SyncedExamResult


class SQLExamIntegrationAccess(ExamIntegrationPort):
    """Provides exam scheduling and enrollment access for SIS/LMS integrations."""

    async def upsert_exam_schedule(
        self,
        tx: AuthorizationTransaction,
        schedule: ExternalScheduleRecord,
    ) -> SyncedExamResult:
        exam = await tx.session.scalar(
            select(ExamRow).where(
                ExamRow.institution_id == tx.principal.institution_id,
                ExamRow.course == schedule.course_code,
                ExamRow.title == schedule.title,
            )
        )

        if exam is not None:
            if exam.start_at != schedule.start_at or exam.end_at != schedule.end_at:
                exam.start_at = schedule.start_at
                exam.end_at = schedule.end_at
                exam.revision += 1
                await tx.session.flush()
            return SyncedExamResult(
                exam_id=exam.id,
                title=exam.title,
                course=exam.course,
                is_created=False,
            )

        exam_id = uuid4()
        # Default baseline monitoring policy for newly synchronized exam
        policy_dict = {
            "schema_version": "1.0",
            "camera_required": True,
            "screen_required": False,
            "live_requests_allowed": False,
            "recording_allowed": False,
            "recording_notice": None,
            "recording_retention_days": 7,
            "supervised_alternative": True,
            "allowed_tools": [],
            "coverage_notice": "Standard university academic integrity observation.",
        }

        policy_row = PolicyRow(
            institution_id=tx.principal.institution_id,
            exam_id=exam_id,
            version=1,
            policy=policy_dict,
        )
        tx.session.add(policy_row)

        new_exam = ExamRow(
            id=exam_id,
            institution_id=tx.principal.institution_id,
            title=schedule.title,
            course=schedule.course_code,
            start_at=schedule.start_at,
            end_at=schedule.end_at,
            status="draft",
            revision=1,
            policy_version=1,
        )
        tx.session.add(new_exam)
        await tx.session.flush()

        return SyncedExamResult(
            exam_id=new_exam.id,
            title=new_exam.title,
            course=new_exam.course,
            is_created=True,
        )

    async def enroll_principals_in_exam(
        self,
        tx: AuthorizationTransaction,
        exam_id: UUID,
        principal_ids: list[UUID],
    ) -> int:
        if not principal_ids:
            return 0

        existing_enrolled = set(
            await tx.session.scalars(
                select(EnrollmentRow.principal_id).where(
                    EnrollmentRow.institution_id == tx.principal.institution_id,
                    EnrollmentRow.exam_id == exam_id,
                )
            )
        )

        enrolled_count = 0
        for pid in principal_ids:
            if pid not in existing_enrolled:
                tx.session.add(
                    EnrollmentRow(
                        institution_id=tx.principal.institution_id,
                        exam_id=exam_id,
                        principal_id=pid,
                    )
                )
                enrolled_count += 1

        await tx.session.flush()
        return enrolled_count

    async def get_enrolled_principal_ids(
        self,
        tx: AuthorizationTransaction,
        exam_id: UUID,
    ) -> list[UUID]:
        return list(
            await tx.session.scalars(
                select(EnrollmentRow.principal_id).where(
                    EnrollmentRow.institution_id == tx.principal.institution_id,
                    EnrollmentRow.exam_id == exam_id,
                )
            )
        )
