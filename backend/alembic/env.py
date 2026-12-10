"""Async migrations. Credentials are injected by the local operator, never logged."""

import asyncio
import os

from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from neuroproctor.common.database import Base
from neuroproctor.modules.alerts import models as alerts_models
from neuroproctor.modules.analysis import models as analysis_models
from neuroproctor.modules.appeals import models as appeals_models
from neuroproctor.modules.attempts import models as attempts_models
from neuroproctor.modules.authorization import models as authorization_models
from neuroproctor.modules.directory import models as directory_models
from neuroproctor.modules.enrollment import models as enrollment_models
from neuroproctor.modules.evidence import models as evidence_models
from neuroproctor.modules.exams import models as exams_models
from neuroproctor.modules.identity import (
    models as identity_models,  # noqa: F401 -- register identity tables
)
from neuroproctor.modules.incidents import models as incidents_models
from neuroproctor.modules.integrations import models as integrations_models
from neuroproctor.modules.intelligence import models as intelligence_models
from neuroproctor.modules.media import models as media_models
from neuroproctor.modules.observations import models as observation_models
from neuroproctor.modules.presentation_attack import models as pad_models
from neuroproctor.modules.reports import models as reports_models
from neuroproctor.modules.temporal import models as temporal_models
from neuroproctor.modules.verification import models as verification_models
from neuroproctor.modules.demo_university import models as demo_university_models

# Explicit domain registrations for the shared infrastructure metadata.
if not (
    demo_university_models.DemoStudentRow.metadata is Base.metadata
    and integrations_models.IntegrationConfigRow.metadata
    is intelligence_models.SessionSummaryCacheRow.metadata
    and intelligence_models.SessionSummaryCacheRow.metadata
    is reports_models.ReportExportRow.metadata
    and reports_models.ReportExportRow.metadata is appeals_models.ReviewDecisionRow.metadata
    and appeals_models.ReviewDecisionRow.metadata is alerts_models.InvigilatorAlertRow.metadata
    and alerts_models.InvigilatorAlertRow.metadata is incidents_models.IncidentRow.metadata
    and incidents_models.IncidentRow.metadata is temporal_models.TemporalPolicyRow.metadata
    and temporal_models.TemporalPolicyRow.metadata
    is observation_models.ObservationSessionRow.metadata
    and observation_models.ObservationSessionRow.metadata is pad_models.ChoiceRow.metadata
    and pad_models.ChoiceRow.metadata is verification_models.ScheduleRow.metadata
    and verification_models.ScheduleRow.metadata is enrollment_models.PolicyRow.metadata
    and enrollment_models.PolicyRow.metadata is analysis_models.ModelRow.metadata
    and authorization_models.PrincipalRow.metadata is directory_models.PersonRow.metadata
    and directory_models.PersonRow.metadata is exams_models.ExamRow.metadata
    and exams_models.ExamRow.metadata is attempts_models.AttemptRow.metadata
    and attempts_models.AttemptRow.metadata is media_models.RoomRow.metadata
    and media_models.RoomRow.metadata is evidence_models.RecordingRow.metadata
    and evidence_models.RecordingRow.metadata is analysis_models.ModelRow.metadata
):
    raise RuntimeError("Domain persistence metadata is inconsistent")


def configure(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def migrate() -> None:
    url = os.environ.get("NEUROPROCTOR_MIGRATION_DATABASE_URL")
    if not url:
        raise RuntimeError("Explicit migration credentials are required")
    if os.environ.get("NEUROPROCTOR_ENVIRONMENT", "development") not in {"development", "test"}:
        raise RuntimeError("This local migration entrypoint refuses deployed environments")
    if url.startswith("sqlite"):
        from sqlalchemy import create_engine
        sync_engine = create_engine(url, hide_parameters=True)
        try:
            with sync_engine.connect() as connection:
                configure(connection)
        finally:
            sync_engine.dispose()
    else:
        engine = create_async_engine(url, hide_parameters=True)
        try:
            async with engine.connect() as connection:
                await connection.run_sync(configure)
        finally:
            await engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline migration is not supported by this security rehearsal")
asyncio.run(migrate())
