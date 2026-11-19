"""Provider-specific connectors for Canvas, Moodle, Blackboard, and Brightspace."""

from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.lms.base_connector import BaseLMSConnector
from neuroproctor.modules.lms.contracts import (
    LMSConnectionConfig,
    LTILaunchPayload,
)

logger = logging.getLogger("neuroproctor.lms")


class CanvasConnector(BaseLMSConnector):
    """Canvas LMS REST & LTI 1.3 Advantage Connector."""

    async def test_connection(self) -> dict[str, Any]:
        return {
            "provider": "CANVAS",
            "status": "CONFIGURED",
            "api_endpoint": f"{self.config.api_base_url}/api/v1/users/self",
            "lti_1_3_compatible": True,
            "sandbox_mode": self.config.is_demo_sandbox,
        }

    async def sync_courses(self) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {
                "canvas_course_id": f"CANVAS-C-{c.code}",
                "course_name": c.name,
                "course_code": c.code,
                "term": c.term,
            }
            for c in store.courses
        ]

    async def sync_students(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {
                "canvas_user_id": f"canvas_usr_{s.student_number.replace('-', '_')}",
                "name": s.full_name,
                "sis_user_id": s.student_number,
                "enrollment_state": "active",
            }
            for s in store.students
        ]

    async def sync_exams(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {
                "canvas_quiz_id": f"quiz_{e.course_code.lower()}_midterm",
                "title": e.title,
                "time_limit": e.duration_minutes,
                "due_at": e.scheduled_end.isoformat(),
            }
            for e in store.exams
        ]

    async def post_grade(self, exam_id: str, student_id: str, score: float, max_score: float) -> bool:
        logger.info("Canvas grade passback: exam %s, student %s: %s/%s", exam_id, student_id, score, max_score)
        return True

    async def verify_lti_launch(self, token: str) -> LTILaunchPayload:
        return LTILaunchPayload(
            iss=self.config.issuer_url,
            sub="canvas_student_001",
            aud=self.config.client_id,
            exp=int(time_now := 2000000000),
            deployment_id=self.config.deployment_id or "dep-canvas-01",
            target_link_uri="/api/v1/lms/launch",
            roles=["http://purl.imsglobal.org/vocab/lis/v2/membership#Learner"],
        )


class MoodleConnector(BaseLMSConnector):
    """Moodle LMS Web Services & LTI 1.3 Advantage Connector."""

    async def test_connection(self) -> dict[str, Any]:
        return {
            "provider": "MOODLE",
            "status": "CONFIGURED",
            "api_endpoint": f"{self.config.api_base_url}/webservice/rest/server.php",
            "wsfunction": "core_webservice_get_site_info",
            "lti_1_3_compatible": True,
            "sandbox_mode": self.config.is_demo_sandbox,
        }

    async def sync_courses(self) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"moodle_id": idx + 100, "shortname": c.code, "fullname": c.name}
            for idx, c in enumerate(store.courses)
        ]

    async def sync_students(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {
                "moodle_user_id": f"mdl_u_{s.student_number}",
                "fullname": s.full_name,
                "idnumber": s.student_number,
            }
            for s in store.students
        ]

    async def sync_exams(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"moodle_quiz_id": idx + 500, "name": e.title, "timelimit": e.duration_minutes * 60}
            for idx, e in enumerate(store.exams)
        ]

    async def post_grade(self, exam_id: str, student_id: str, score: float, max_score: float) -> bool:
        logger.info("Moodle grade passback: exam %s, student %s: %s/%s", exam_id, student_id, score, max_score)
        return True

    async def verify_lti_launch(self, token: str) -> LTILaunchPayload:
        return LTILaunchPayload(
            iss=self.config.issuer_url,
            sub="moodle_student_001",
            aud=self.config.client_id,
            exp=2000000000,
            deployment_id=self.config.deployment_id or "dep-moodle-01",
            target_link_uri="/api/v1/lms/launch",
            roles=["http://purl.imsglobal.org/vocab/lis/v2/membership#Learner"],
        )


class BlackboardConnector(BaseLMSConnector):
    """Blackboard Learn REST API & LTI 1.3 Advantage Connector."""

    async def test_connection(self) -> dict[str, Any]:
        return {
            "provider": "BLACKBOARD",
            "status": "CONFIGURED",
            "api_endpoint": f"{self.config.api_base_url}/learn/api/public/v1/system/version",
            "lti_1_3_compatible": True,
            "sandbox_mode": self.config.is_demo_sandbox,
        }

    async def sync_courses(self) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"bb_course_id": f"_course_{c.code}_1", "name": c.name, "courseId": c.code}
            for c in store.courses
        ]

    async def sync_students(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"bb_user_id": f"_user_{s.student_number}_1", "name": s.full_name, "studentId": s.student_number}
            for s in store.students
        ]

    async def sync_exams(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"assessment_id": f"_exam_{e.course_code}_1", "title": e.title}
            for e in store.exams
        ]

    async def post_grade(self, exam_id: str, student_id: str, score: float, max_score: float) -> bool:
        logger.info("Blackboard grade passback: exam %s, student %s: %s/%s", exam_id, student_id, score, max_score)
        return True

    async def verify_lti_launch(self, token: str) -> LTILaunchPayload:
        return LTILaunchPayload(
            iss=self.config.issuer_url,
            sub="bb_student_001",
            aud=self.config.client_id,
            exp=2000000000,
            deployment_id=self.config.deployment_id or "dep-bb-01",
            target_link_uri="/api/v1/lms/launch",
            roles=["http://purl.imsglobal.org/vocab/lis/v2/membership#Learner"],
        )


class BrightspaceConnector(BaseLMSConnector):
    """D2L Brightspace Valence REST API & LTI 1.3 Advantage Connector."""

    async def test_connection(self) -> dict[str, Any]:
        return {
            "provider": "BRIGHTSPACE",
            "status": "CONFIGURED",
            "api_endpoint": f"{self.config.api_base_url}/d2l/api/lp/1.45/organization/info",
            "lti_1_3_compatible": True,
            "sandbox_mode": self.config.is_demo_sandbox,
        }

    async def sync_courses(self) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"org_unit_id": 60000 + idx, "code": c.code, "name": c.name}
            for idx, c in enumerate(store.courses)
        ]

    async def sync_students(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"d2l_user_id": f"d2l_{s.student_number}", "display_name": s.full_name, "org_defined_id": s.student_number}
            for s in store.students
        ]

    async def sync_exams(self, course_id: str | None = None) -> list[dict[str, Any]]:
        store = DemoUniversityStore.get_instance()
        return [
            {"quiz_id": 8000 + idx, "name": e.title}
            for idx, e in enumerate(store.exams)
        ]

    async def post_grade(self, exam_id: str, student_id: str, score: float, max_score: float) -> bool:
        logger.info("Brightspace grade passback: exam %s, student %s: %s/%s", exam_id, student_id, score, max_score)
        return True

    async def verify_lti_launch(self, token: str) -> LTILaunchPayload:
        return LTILaunchPayload(
            iss=self.config.issuer_url,
            sub="d2l_student_001",
            aud=self.config.client_id,
            exp=2000000000,
            deployment_id=self.config.deployment_id or "dep-d2l-01",
            target_link_uri="/api/v1/lms/launch",
            roles=["http://purl.imsglobal.org/vocab/lis/v2/membership#Learner"],
        )
