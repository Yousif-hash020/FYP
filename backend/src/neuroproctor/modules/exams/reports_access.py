"""Exam domain access adapter for reports and analytics."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.exams.models import EnrollmentRow, ExamRow, InvigilatorRow
from neuroproctor.modules.reports.ports import ExamReportContext, ExamReportsAccessPort


class SQLExamReportsAccess(ExamReportsAccessPort):
    """Provides exam metadata and staff assignment checks for reporting."""

    async def get_exam_context(
        self, tx: AuthorizationTransaction, exam_id: UUID
    ) -> ExamReportContext | None:
        exam = await tx.session.scalar(
            select(ExamRow).where(
                ExamRow.institution_id == tx.principal.institution_id,
                ExamRow.id == exam_id,
            )
        )
        if exam is None:
            return None

        total_enrolled = (
            await tx.session.scalar(
                select(func.count(EnrollmentRow.principal_id)).where(
                    EnrollmentRow.institution_id == tx.principal.institution_id,
                    EnrollmentRow.exam_id == exam_id,
                )
            )
            or 0
        )

        return ExamReportContext(
            exam_id=exam.id,
            title=exam.title,
            time_window_start=exam.start_at,
            time_window_end=exam.end_at,
            total_enrolled=total_enrolled,
        )

    async def is_principal_assigned_to_exam(
        self, tx: AuthorizationTransaction, exam_id: UUID, principal_id: UUID
    ) -> bool:
        assigned = await tx.session.scalar(
            select(InvigilatorRow.principal_id).where(
                InvigilatorRow.institution_id == tx.principal.institution_id,
                InvigilatorRow.exam_id == exam_id,
                InvigilatorRow.principal_id == principal_id,
            )
        )
        return assigned is not None
