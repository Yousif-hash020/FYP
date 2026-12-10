"""University Data and Facial Enrollment Module."""

from neuroproctor.modules.university_data.database import (
    UniversityDatabaseManager,
    get_university_db,
)
from neuroproctor.modules.university_data.models import (
    UniversityBase,
    UniversityBatch,
    UniversityEnrollmentAudit,
    UniversityFaceTemplate,
    UniversityProgram,
    UniversitySection,
    UniversityStudent,
    UniversityStudentPhoto,
)

__all__ = [
    "UniversityBase",
    "UniversityBatch",
    "UniversityDatabaseManager",
    "UniversityEnrollmentAudit",
    "UniversityFaceTemplate",
    "UniversityProgram",
    "UniversitySection",
    "UniversityStudent",
    "UniversityStudentPhoto",
    "get_university_db",
]
