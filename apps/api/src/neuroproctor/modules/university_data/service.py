"""University Data Service.

Provides secure read and synchronization access between the isolated University
Student Database and NeuroProctor's operational components without leaking raw biometric embeddings.
"""

from __future__ import annotations

from datetime import UTC, datetime
import logging
from typing import Any, Dict, List, Optional
import numpy as np
from sqlalchemy import select

from neuroproctor.modules.university_data.database import UniversityDatabaseManager
from neuroproctor.modules.university_data.models import (
    UniversityBatch,
    UniversityFaceTemplate,
    UniversityProgram,
    UniversitySection,
    UniversityStudent,
    UniversityStudentPhoto,
)

logger = logging.getLogger("neuroproctor.university_service")


class UniversityDataService:
    def __init__(self, db_manager: Optional[UniversityDatabaseManager] = None) -> None:
        self.db_manager = db_manager or UniversityDatabaseManager.get_instance()

    def list_batches(self) -> List[Dict[str, Any]]:
        with self.db_manager.session() as session:
            batches = session.execute(
                select(UniversityBatch)
                .where(UniversityBatch.is_active == True)
                .order_by(UniversityBatch.batch_code.asc())
            ).scalars().all()
            return [
                {
                    "id": b.id,
                    "batch_code": b.batch_code,
                    "name": b.name,
                    "academic_year": b.academic_year,
                }
                for b in batches
            ]

    def list_programs(self) -> List[Dict[str, Any]]:
        with self.db_manager.session() as session:
            programs = session.execute(
                select(UniversityProgram)
                .where(UniversityProgram.is_active == True)
                .order_by(UniversityProgram.program_code.asc())
            ).scalars().all()
            return [
                {
                    "id": p.id,
                    "program_code": p.program_code,
                    "name": p.name,
                    "department": p.department,
                }
                for p in programs
            ]

    def list_sections(
        self, batch_code: Optional[str] = None, program_code: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        with self.db_manager.session() as session:
            stmt = select(UniversitySection, UniversityBatch.batch_code, UniversityProgram.program_code).join(
                UniversityBatch, UniversitySection.batch_id == UniversityBatch.id
            ).join(
                UniversityProgram, UniversitySection.program_id == UniversityProgram.id
            ).where(UniversitySection.is_active == True)

            if batch_code:
                stmt = stmt.where(UniversityBatch.batch_code == batch_code.strip())
            if program_code:
                stmt = stmt.where(UniversityProgram.program_code == program_code.strip())

            results = session.execute(stmt).all()
            return [
                {
                    "id": sec.id,
                    "section_code": sec.section_code,
                    "batch_code": b_code,
                    "program_code": p_code,
                }
                for sec, b_code, p_code in results
            ]

    def get_roster(
        self, batch_code: str, program_code: str, section_code: str
    ) -> Dict[str, Any]:
        with self.db_manager.session() as session:
            batch = session.execute(
                select(UniversityBatch).where(UniversityBatch.batch_code == batch_code.strip())
            ).scalar_one_or_none()
            if not batch:
                return {
                    "batch_code": batch_code,
                    "program_code": program_code,
                    "section_code": section_code,
                    "total_students": 0,
                    "face_enrolled_count": 0,
                    "pending_count": 0,
                    "students": [],
                }

            program = session.execute(
                select(UniversityProgram).where(UniversityProgram.program_code == program_code.strip())
            ).scalar_one_or_none()
            if not program:
                return {
                    "batch_code": batch_code,
                    "program_code": program_code,
                    "section_code": section_code,
                    "total_students": 0,
                    "face_enrolled_count": 0,
                    "pending_count": 0,
                    "students": [],
                }

            section = session.execute(
                select(UniversitySection).where(
                    UniversitySection.batch_id == batch.id,
                    UniversitySection.program_id == program.id,
                    UniversitySection.section_code == section_code.strip(),
                )
            ).scalar_one_or_none()
            if not section:
                return {
                    "batch_code": batch_code,
                    "program_code": program_code,
                    "section_code": section_code,
                    "total_students": 0,
                    "face_enrolled_count": 0,
                    "pending_count": 0,
                    "students": [],
                }

            students = session.execute(
                select(UniversityStudent)
                .where(UniversityStudent.section_id == section.id)
                .order_by(UniversityStudent.roll_number.asc())
            ).scalars().all()

            student_list = []
            enrolled_count = 0

            for st in students:
                photos = session.execute(
                    select(UniversityStudentPhoto).where(UniversityStudentPhoto.student_id == st.id)
                ).scalars().all()

                templates = session.execute(
                    select(UniversityFaceTemplate).where(UniversityFaceTemplate.student_id == st.id)
                ).scalars().all()

                is_enrolled = len(templates) > 0
                if is_enrolled:
                    enrolled_count += 1

                student_list.append(
                    {
                        "id": st.id,
                        "roll_number": st.roll_number,
                        "full_name": st.full_name,
                        "email": st.email,
                        "enrollment_status": st.enrollment_status,
                        "face_enrolled": is_enrolled,
                        "template_count": len(templates),
                        "photo_count": len(photos),
                        "has_primary_frontal": any(p.is_primary for p in photos),
                    }
                )

            return {
                "batch_code": batch_code,
                "program_code": program_code,
                "section_code": section_code,
                "total_students": len(student_list),
                "face_enrolled_count": enrolled_count,
                "pending_count": len(student_list) - enrolled_count,
                "students": student_list,
            }

    def get_enrolled_templates_for_students(
        self, student_ids_or_rolls: List[str]
    ) -> Dict[str, np.ndarray]:
        """Internal service method: retrieves ArcFace embeddings for AI verification engine.

        Returns:
            Dict mapping roll_number -> 512-dim L2-normalized float32 numpy vector.
            Raw embeddings are strictly kept on the backend.
        """
        result: Dict[str, np.ndarray] = {}
        with self.db_manager.session() as session:
            for identifier in student_ids_or_rolls:
                # Can be roll_number or student UUID
                st = session.execute(
                    select(UniversityStudent).where(
                        (UniversityStudent.roll_number == identifier)
                        | (UniversityStudent.id == identifier)
                    )
                ).scalar_one_or_none()
                if not st:
                    continue

                # Prefer primary template, fallback to any active template
                template_row = session.execute(
                    select(UniversityFaceTemplate)
                    .where(
                        UniversityFaceTemplate.student_id == st.id,
                        UniversityFaceTemplate.template_status == "ACTIVE",
                    )
                ).scalar_one_or_none()

                if not template_row:
                    template_row = session.execute(
                        select(UniversityFaceTemplate)
                        .where(UniversityFaceTemplate.student_id == st.id)
                    ).scalar_one_or_none()

                if template_row and template_row.embedding_data:
                    emb = np.frombuffer(template_row.embedding_data, dtype=np.float32)
                    result[st.roll_number] = emb
                    # Also map UUID for convenience
                    result[str(st.id)] = emb

        return result


    def sync_students_to_operational(
        self, institution_id: Any, student_ids: List[Any], op_session: Any
    ) -> None:
        """Synchronizes University Student records into operational DemoStudentRow on demand.

        Maintains stable UUIDs, roll numbers, and institutional ownership without
        duplication or photo/template mixing.
        """
        import uuid as uuid_pkg
        from neuroproctor.modules.demo_university.models import DemoStudentRow

        # Normalize IDs to string and UUID
        str_ids = [str(sid).strip() for sid in student_ids if sid]
        if not str_ids:
            return

        with self.db_manager.session() as u_session:
            u_students = u_session.execute(
                select(UniversityStudent, UniversityProgram.department, UniversityProgram.program_code)
                .join(UniversityProgram, UniversityStudent.program_id == UniversityProgram.id)
                .where(UniversityStudent.id.in_(str_ids))
            ).all()

            for st, dept, prog_code in u_students:
                u_uuid = uuid_pkg.UUID(str(st.id))
                existing = op_session.scalar(
                    select(DemoStudentRow).where(
                        DemoStudentRow.id == u_uuid,
                        DemoStudentRow.institution_id == institution_id,
                    )
                )
                if not existing:
                    # Also check by student_number to avoid unique violation if any
                    existing_by_num = op_session.scalar(
                        select(DemoStudentRow).where(
                            DemoStudentRow.student_number == st.roll_number,
                            DemoStudentRow.institution_id == institution_id,
                        )
                    )
                    if existing_by_num:
                        existing_by_num.full_name = st.full_name
                        existing_by_num.email = st.email
                    else:
                        new_row = DemoStudentRow(
                            id=u_uuid,
                            institution_id=institution_id,
                            student_number=st.roll_number,
                            full_name=st.full_name,
                            email=st.email,
                            department=dept or "Computer Science",
                            program=prog_code or "BCS",
                            year_of_study=2,
                            biometric_enrolled=True,
                            compliance_rating=0.99,
                            enrolled_at=datetime.now(UTC),
                            is_demo=False,
                        )
                        op_session.add(new_row)
            op_session.flush()
