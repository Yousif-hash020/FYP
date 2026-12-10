"""Demo University module for synthetic testing and evaluation."""

from neuroproctor.modules.demo_university.generator import (
    INSTITUTION_ID,
    INSTITUTION_NAME,
    DemoDataGenerator,
)
from neuroproctor.modules.demo_university.models import (
    DemoAdministrator,
    DemoAIEvent,
    DemoCourse,
    DemoExam,
    DemoInvigilator,
    DemoKnowledgeDoc,
    DemoReport,
    DemoSession,
    DemoStudent,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.store import DemoUniversityStore

__all__ = [
    "INSTITUTION_ID",
    "INSTITUTION_NAME",
    "DatabaseManager",
    "DemoAdministrator",
    "DemoAIEvent",
    "DemoCourse",
    "DemoDataGenerator",
    "DemoExam",
    "DemoInvigilator",
    "DemoKnowledgeDoc",
    "DemoReport",
    "DemoSession",
    "DemoStudent",
    "DemoUniversityStore",
]
