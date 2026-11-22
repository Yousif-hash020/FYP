"""University Student Database API Router.

Exposes batches, programs, sections, and student roster metadata from the isolated
University Student Database. Raw biometric templates are strictly preserved on the backend
and never exposed through these endpoints.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.rbac import get_current_session
from neuroproctor.modules.identity.admin_models import AuthSessionRow
from neuroproctor.modules.university_data.service import UniversityDataService

logger = logging.getLogger("neuroproctor.university_router")

router = APIRouter(prefix="/api/v1/university", tags=["University Student Database"])

_service_instance: Optional[UniversityDataService] = None


def get_university_service() -> UniversityDataService:
    global _service_instance
    if _service_instance is None:
        _service_instance = UniversityDataService()
    return _service_instance


ServiceDep = Annotated[UniversityDataService, Depends(get_university_service)]
SessionDep = Annotated[Optional[AuthSessionRow], Depends(get_current_session)]


@router.get("/batches")
async def list_batches(
    service: ServiceDep,
    session: SessionDep = None,
) -> List[Dict[str, Any]]:
    """List all active university batches (e.g. SP23)."""
    return service.list_batches()


@router.get("/programs")
async def list_programs(
    service: ServiceDep,
    session: SessionDep = None,
) -> List[Dict[str, Any]]:
    """List all active university academic programs (e.g. BCS)."""
    return service.list_programs()


@router.get("/sections")
async def list_sections(
    service: ServiceDep,
    batch_code: Optional[str] = Query(default=None),
    program_code: Optional[str] = Query(default=None),
    session: SessionDep = None,
) -> List[Dict[str, Any]]:
    """List sections filtered by batch and/or program."""
    return service.list_sections(batch_code=batch_code, program_code=program_code)


@router.get("/roster")
async def get_roster(
    service: ServiceDep,
    batch: Optional[str] = Query(default=None),
    batch_code: Optional[str] = Query(default=None),
    program: Optional[str] = Query(default=None),
    program_code: Optional[str] = Query(default=None),
    section: Optional[str] = Query(default=None),
    section_code: Optional[str] = Query(default=None),
    session: SessionDep = None,
) -> Dict[str, Any]:
    """Retrieve full section student roster with facial profile readiness status."""
    resolved_batch = (batch_code or batch or "SP23").strip()
    resolved_program = (program_code or program or "BCS").strip()
    resolved_section = (section_code or section or "C").strip()

    return service.get_roster(
        batch_code=resolved_batch,
        program_code=resolved_program,
        section_code=resolved_section,
    )
