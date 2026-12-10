import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from neuroproctor.common.body_limit import RequestBodyLimitMiddleware
from neuroproctor.common.config import Settings, get_settings
from neuroproctor.common.database import create_database
from neuroproctor.common.errors import (
    ApiError,
    api_error_handler,
    http_error_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from neuroproctor.common.middleware import RequestContextMiddleware
from neuroproctor.modules.ai_orchestrator.router import demo_router, router as ai_orchestrator_router
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.alerts.router import router as alert_router
from neuroproctor.modules.analysis.repository import ModelRegistry, SQLAcceptedModelCatalog
from neuroproctor.modules.analysis.router import router as models_router
from neuroproctor.modules.appeals.intelligence_access import SQLAppealsIntelligenceAccess
from neuroproctor.modules.appeals.reports_access import SQLAppealsReportsAccess
from neuroproctor.modules.appeals.repository import AppealsRepository
from neuroproctor.modules.appeals.router import router as appeals_router
from neuroproctor.modules.attempts.alert_access import SQLAttemptAlertAccess
from neuroproctor.modules.attempts.appeals_access import SQLAttemptAppealsAccess
from neuroproctor.modules.attempts.evidence_access import SQLAttemptEvidenceAccess
from neuroproctor.modules.attempts.incident_access import SQLAttemptIncidentAccess
from neuroproctor.modules.attempts.intelligence_access import SQLAttemptIntelligenceAccess
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.attempts.observation_access import SQLAttemptObservationAccess
from neuroproctor.modules.attempts.pad_access import SQLAttemptPadAccess
from neuroproctor.modules.attempts.privacy_access import SQLAttemptPrivacyAccess
from neuroproctor.modules.attempts.reports_access import SQLAttemptReportsAccess
from neuroproctor.modules.attempts.repository import SQLAttemptsRepository
from neuroproctor.modules.attempts.router import router as attempts_router
from neuroproctor.modules.attempts.scopes import SQLAttemptScopeResolver
from neuroproctor.modules.attempts.temporal_access import SQLAttemptTemporalAccess
from neuroproctor.modules.attempts.verification_access import SQLAttemptVerificationAccess
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    SQLAuthorizationRepository,
)
from neuroproctor.modules.authorization.router import router as authorization_router
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.directory.integration_access import SQLDirectoryIntegrationAccess
from neuroproctor.modules.directory.privacy_access import SQLDirectoryPrivacyAccess
from neuroproctor.modules.directory.repository import SQLDirectoryRepository
from neuroproctor.modules.directory.router import router as directory_router
from neuroproctor.modules.enrollment.access import SQLEnrollmentAccess
from neuroproctor.modules.enrollment.privacy_access import SQLEnrollmentPrivacyAccess
from neuroproctor.modules.enrollment.repository import EnrollmentRepository
from neuroproctor.modules.enrollment.router import router as enrollment_router
from neuroproctor.modules.enrollment.verification_access import SQLEnrollmentVerificationAccess
from neuroproctor.modules.evidence.repository import RecordingRepository
from neuroproctor.modules.evidence.router import router as evidence_router
from neuroproctor.modules.evidence.sealing import EvidenceSealer
from neuroproctor.modules.group_sessions.router import router as group_sessions_router
from neuroproctor.modules.university_data.router import router as university_router
from neuroproctor.modules.exams.alert_access import SQLExamAlertAccess
from neuroproctor.modules.exams.appeals_access import SQLExamAppealsAccess
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.exams.integration_access import SQLExamIntegrationAccess
from neuroproctor.modules.exams.reports_access import SQLExamReportsAccess
from neuroproctor.modules.exams.repository import SQLExamsRepository
from neuroproctor.modules.exams.router import router as exams_router
from neuroproctor.modules.exams.scopes import SQLExamScopeResolver
from neuroproctor.modules.identity.oidc import OIDCProviderClient
from neuroproctor.modules.identity.router import router as identity_router
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore, RedisIdentityStore
from neuroproctor.modules.incidents.appeals_access import SQLIncidentAppealsAccess
from neuroproctor.modules.incidents.intelligence_access import SQLIncidentIntelligenceAccess
from neuroproctor.modules.incidents.reports_access import SQLIncidentReportsAccess
from neuroproctor.modules.incidents.repository import IncidentRepository
from neuroproctor.modules.incidents.router import router as incident_router
from neuroproctor.modules.integrations.repository import IntegrationRepository
from neuroproctor.modules.integrations.router import router as integrations_router
from neuroproctor.modules.intelligence.repository import IntelligenceRepository
from neuroproctor.modules.intelligence.router import router as intelligence_router
from neuroproctor.modules.invigilators.router import router as invigilators_router
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.router import router as media_router
from neuroproctor.modules.media.signaling import SignalingGateway
from neuroproctor.modules.media.tokens import LiveKitSigner
from neuroproctor.modules.meta.router import router as meta_router
from neuroproctor.modules.observations.dispatch import CameraDispatcher, CameraJobRunner
from neuroproctor.modules.observations.repository import ObservationRepository
from neuroproctor.modules.observations.router import router as observations_router
from neuroproctor.modules.presentation_attack.repository import PadRepository
from neuroproctor.modules.presentation_attack.router import router as pad_router
from neuroproctor.modules.privacy.repository import PrivacyRepository
from neuroproctor.modules.privacy.router import router as privacy_router
from neuroproctor.modules.reports.repository import ReportRepository
from neuroproctor.modules.reports.router import router as reports_router
from neuroproctor.modules.telemetry.engine import TelemetryEngine
from neuroproctor.modules.telemetry.probes import (
    DatabaseSubsystemProbe,
    RedisSubsystemProbe,
    SFUSubsystemProbe,
    StorageSubsystemProbe,
)
from neuroproctor.modules.telemetry.repository import TelemetryRepository
from neuroproctor.modules.telemetry.router import router as telemetry_router
from neuroproctor.modules.temporal.repository import TemporalRepository
from neuroproctor.modules.temporal.router import router as temporal_router
from neuroproctor.modules.verification.repository import VerificationRepository
from neuroproctor.modules.verification.router import router as verification_router


def create_app(
    settings: Settings | None = None,
    identity_service: IdentityService | None = None,
    authorization_repository: AuthorizationRepository | None = None,
    camera_job_runner: CameraJobRunner | None = None,
) -> FastAPI:
    resolved = settings or get_settings()
    if camera_job_runner is not None and not (
        resolved.recording_enabled and resolved.media_enabled
    ):
        raise ValueError(
            "Camera dispatch requires configured identity, media and recording authority"
        )
    logging.basicConfig(level=resolved.log_level, format="%(message)s")
    closers: list[Callable[[], Awaitable[None]]] = []

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        del application
        expiry_task = None
        warmup_task = None
        try:
            async def _assignment_expiry_worker() -> None:
                while True:
                    try:
                        await asyncio.sleep(60)
                        from neuroproctor.modules.demo_university.persistence import DatabaseManager
                        from neuroproctor.modules.group_sessions.service import GroupSessionService
                        svc = GroupSessionService.get_instance()
                        with DatabaseManager.get_instance().session_scope() as s:
                            svc.reconcile_expired_assignments(s)
                    except asyncio.CancelledError:
                        break
                    except Exception as ex_exp:
                        logging.getLogger("neuroproctor.lifecycle").debug("Periodic assignment expiry check error: %s", ex_exp)

            async def _warmup_models_worker() -> None:
                try:
                    from neuroproctor.modules.ai_orchestrator.ai_client import check_ai_service_ready
                    for _ in range(3):
                        ai_ready = await check_ai_service_ready()
                        if ai_ready and ai_ready.get("status") == "READY":
                            logging.getLogger("neuroproctor.ai").info(
                                "Dedicated AI inference service on Port 8001 is READY. "
                                "Skipping backend in-process GPU model pre-warming to conserve VRAM."
                            )
                            return
                        await asyncio.sleep(1.0)

                    from neuroproctor.modules.ai_orchestrator.inference_service import CentralFaceAIService
                    ai_svc = CentralFaceAIService.get_instance()
                    await asyncio.to_thread(ai_svc.initialize_models)
                    logging.getLogger("neuroproctor.ai").info("All AI models and university biometric templates pre-warmed on CUDA (standalone mode).")
                except Exception as ex_warm:
                    logging.getLogger("neuroproctor.ai").debug("Startup model warmup note: %s", ex_warm)

            expiry_task = asyncio.create_task(_assignment_expiry_worker())
            warmup_task = asyncio.create_task(_warmup_models_worker())
            yield
        finally:
            if warmup_task is not None and not warmup_task.done():
                warmup_task.cancel()
            if expiry_task is not None:
                expiry_task.cancel()
                try:
                    await expiry_task
                except asyncio.CancelledError:
                    pass
            for close in reversed(closers):
                await close()

    app = FastAPI(
        lifespan=lifespan,
        title="NeuroProctor Enterprise API",
        version=resolved.release,
        docs_url="/docs" if resolved.expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if resolved.expose_docs else "/api/v1/openapi.json",
    )
    app.state.settings = resolved
    app.dependency_overrides[get_settings] = lambda: resolved
    model_catalog = None
    database = None
    if authorization_repository is None and resolved.authorization_database_url is not None:
        database = create_database(resolved.authorization_database_url.get_secret_value())
        closers.append(database.dispose)
        authorization_repository = SQLAuthorizationRepository(database)
        model_catalog = SQLAcceptedModelCatalog(database, resolved.model_attestation_key)
    if identity_service is None and resolved.oidc_issuer:
        store = (
            InMemoryIdentityStore()
            if resolved.environment in ("test", "development")
            else RedisIdentityStore.from_url(resolved.redis_url)
        )
        provider = OIDCProviderClient(resolved)
        closers.append(provider.close)
        if isinstance(store, RedisIdentityStore):
            closers.append(store.close)
        identity_service = IdentityService(
            store,
            provider,
            transaction_ttl=resolved.oidc_transaction_ttl_seconds,
            session_ttl=resolved.session_ttl_seconds,
            current_status=authorization_repository.identity_is_active
            if authorization_repository
            else None,
            issue_epoch=authorization_repository.identity_epoch
            if authorization_repository
            else None,
        )
    app.state.identity_service = identity_service
    app.state.authorization_repository = authorization_repository
    app.state.model_registry = (
        ModelRegistry(authorization_repository, resolved.model_attestation_key)
        if authorization_repository is not None
        else None
    )
    app.state.media_repository = None
    app.state.media_control = None
    app.state.media_gateway = None
    app.state.evidence_repository = None
    app.state.evidence_dispatcher = None
    if (
        resolved.recording_enabled
        and authorization_repository is not None
        and identity_service is not None
        and resolved.evidence_key is not None
    ):
        from pydantic import SecretBytes

        from neuroproctor.modules.evidence.dispatch import EvidenceDispatcher

        sealer = EvidenceSealer(
            SecretBytes(bytes.fromhex(resolved.evidence_key.get_secret_value()))
        )
        app.state.evidence_repository = RecordingRepository(
            authorization_repository,
            SQLAttemptEvidenceAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            sealer,
        )
        dispatcher = EvidenceDispatcher(resolved, sealer, authorization_repository)
        app.state.evidence_dispatcher = dispatcher
        closers.append(dispatcher.close)
    if (
        resolved.media_enabled
        and authorization_repository is not None
        and identity_service is not None
        and resolved.livekit_url
        and resolved.livekit_api_key
        and resolved.livekit_api_secret
        and resolved.media_guard_path
    ):
        signer = LiveKitSigner(resolved.livekit_api_key, resolved.livekit_api_secret)
        media_repo = SQLMediaRepository(
            authorization_repository,
            SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            signer,
        )
        control = LiveKitControl(resolved.livekit_url, signer)
        closers.append(control.close)
        app.state.media_repository, app.state.media_control = media_repo, control
        app.state.media_gateway = SignalingGateway(
            resolved.livekit_url,
            media_repo,
            control,
            identity_service,
            MediaLeaseStore(Path(resolved.media_guard_path)),
        )
    if isinstance(authorization_repository, SQLAuthorizationRepository):
        authorization_repository.scope_resolver = SQLAttemptScopeResolver(SQLExamScopeResolver())
    app.state.attempts_repository = (
        SQLAttemptsRepository(
            authorization_repository, SQLAttemptExamAccess(), SQLDirectoryEligibility()
        )
        if authorization_repository
        else None
    )
    app.state.exams_repository = (
        SQLExamsRepository(authorization_repository, SQLDirectoryEligibility())
        if authorization_repository
        else None
    )
    app.state.directory_repository = (
        SQLDirectoryRepository(authorization_repository) if authorization_repository else None
    )
    app.state.enrollment_repository = (
        EnrollmentRepository(
            authorization_repository, SQLEnrollmentAccess(SQLDirectoryEligibility())
        )
        if authorization_repository
        else None
    )
    app.state.verification_repository = (
        VerificationRepository(
            authorization_repository,
            SQLAttemptVerificationAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            SQLEnrollmentVerificationAccess(app.state.enrollment_repository),
            model_catalog,
        )
        if authorization_repository
        else None
    )
    app.state.pad_repository = (
        PadRepository(
            authorization_repository,
            SQLAttemptPadAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            model_catalog,
        )
        if authorization_repository
        else None
    )
    app.state.observation_repository = (
        ObservationRepository(
            authorization_repository,
            SQLAttemptObservationAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            model_catalog,
        )
        if authorization_repository
        else None
    )
    app.state.camera_authority = None
    app.state.camera_dispatcher = None
    if (
        identity_service is not None
        and app.state.media_gateway is not None
        and app.state.evidence_repository is not None
        and app.state.observation_repository is not None
    ):
        from neuroproctor.modules.observations.camera_authority import CameraAuthority

        camera_authority = CameraAuthority(
            identity_service,
            app.state.media_repository,
            app.state.media_control,
            app.state.media_gateway.leases,
            app.state.evidence_repository,
            app.state.observation_repository,
        )
        app.state.camera_authority = camera_authority
        closers.append(camera_authority.close)
        if camera_job_runner is not None:
            camera_dispatcher = CameraDispatcher(
                camera_authority,
                (resolved.livekit_url or "")
                .replace("http://", "ws://", 1)
                .replace("https://", "wss://", 1),
                camera_job_runner,
            )
            app.state.camera_dispatcher = camera_dispatcher
            closers.append(camera_dispatcher.close)
    elif camera_job_runner is not None:
        raise ValueError(
            "Camera dispatch requires configured identity, media and recording authority"
        )
    app.state.temporal_repository = (
        TemporalRepository(
            authorization_repository,
            SQLAttemptTemporalAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            app.state.observation_repository,
        )
        if authorization_repository and app.state.observation_repository
        else None
    )
    app.state.incident_repository = (
        IncidentRepository(
            authorization_repository,
            SQLAttemptIncidentAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
        )
        if authorization_repository
        else None
    )
    app.state.alert_repository = (
        AlertRepository(
            authorization_repository,
            SQLExamAlertAccess(),
            SQLAttemptAlertAccess(),
        )
        if authorization_repository
        else None
    )
    app.state.appeals_repository = (
        AppealsRepository(
            authorization_repository,
            SQLIncidentAppealsAccess(),
            SQLExamAppealsAccess(),
            SQLAttemptAppealsAccess(),
        )
        if authorization_repository
        else None
    )
    app.state.reports_repository = (
        ReportRepository(
            authorization_repository,
            SQLExamReportsAccess(),
            SQLAttemptReportsAccess(),
            SQLIncidentReportsAccess(),
            SQLAppealsReportsAccess(),
        )
        if authorization_repository
        else None
    )
    app.state.intelligence_repository = (
        IntelligenceRepository(
            authorization_repository,
            SQLAttemptIntelligenceAccess(),
            SQLIncidentIntelligenceAccess(),
            SQLAppealsIntelligenceAccess(),
        )
        if authorization_repository
        else None
    )
    app.state.integration_repository = (
        IntegrationRepository(
            authorization_repository,
            SQLDirectoryIntegrationAccess(),
            SQLExamIntegrationAccess(),
        )
        if authorization_repository
        else None
    )
    app.state.privacy_repository = (
        PrivacyRepository(
            authorization_repository,
            SQLDirectoryPrivacyAccess(getattr(authorization_repository, "session_factory", None)),
            SQLAttemptPrivacyAccess(getattr(authorization_repository, "session_factory", None)),
            SQLEnrollmentPrivacyAccess(getattr(authorization_repository, "session_factory", None)),
        )
        if authorization_repository
        else None
    )
    telemetry_engine = TelemetryEngine()
    if database is not None:
        telemetry_engine.register_probe(DatabaseSubsystemProbe(database))
    telemetry_engine.register_probe(StorageSubsystemProbe())
    telemetry_engine.register_probe(
        SFUSubsystemProbe(resolved.livekit_url if resolved.media_enabled else None)
    )
    telemetry_engine.register_probe(RedisSubsystemProbe(resolved.redis_url))
    app.state.telemetry_engine = telemetry_engine
    app.state.telemetry_repository = (
        TelemetryRepository(authorization_repository, telemetry_engine)
        if authorization_repository
        else None
    )
    app.add_middleware(RequestBodyLimitMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(meta_router)
    app.include_router(identity_router)
    app.include_router(authorization_router)
    app.include_router(directory_router)
    app.include_router(exams_router)
    app.include_router(attempts_router)
    app.include_router(media_router)
    app.include_router(evidence_router)
    app.include_router(models_router)
    app.include_router(enrollment_router)
    app.include_router(verification_router)
    app.include_router(pad_router)
    app.include_router(observations_router)
    app.include_router(temporal_router)
    app.include_router(incident_router)
    app.include_router(alert_router)
    app.include_router(appeals_router)
    app.include_router(reports_router)
    app.include_router(intelligence_router)
    app.include_router(integrations_router)
    app.include_router(privacy_router)
    app.include_router(telemetry_router)
    app.include_router(ai_orchestrator_router)
    app.include_router(demo_router)
    app.include_router(invigilators_router)
    app.include_router(group_sessions_router)
    app.include_router(university_router)
    return app


app = create_app()
