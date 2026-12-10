"""Provision the fixed least-privileged local runtime role and apply dev migrations."""

from __future__ import annotations

import asyncio
import sys
import traceback

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from local_database import alembic, database_url, local_environment


async def configure_role(engine: AsyncEngine, password: str) -> None:
    async with engine.begin() as connection:
        exists = await connection.scalar(
            text("SELECT 1 FROM pg_roles WHERE rolname='neuroproctor_app'")
        )
        verb = "ALTER" if exists else "CREATE"
        # PostgreSQL performs literal quoting. Only the fixed local role is modified;
        # the password never appears in command arguments or exception output.
        statement = await connection.scalar(
            text(
                f"SELECT format('{verb} ROLE neuroproctor_app LOGIN PASSWORD %L "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS', CAST(:password AS text))"
            ),
            {"password": password},
        )
        if not isinstance(statement, str):
            raise RuntimeError("Role provisioning did not return a command")
        await connection.execute(text(statement))


async def grant_runtime(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON observation_sessions, observation_frames TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, last_pts, frame_count, completed_at) ON observation_sessions TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON temporal_policies, temporal_signals TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(policy_data, updated_at) ON temporal_policies TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON incidents, incident_actions TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, legal_hold, updated_at, assigned_reviewer_id) ON incidents TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON invigilator_alerts TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, acknowledged_at, acknowledged_by) ON invigilator_alerts TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON review_decisions, student_counterevidence, incident_appeals TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, supervisory_reviewer_id, supervisory_verdict, supervisory_rationale, supervisory_decided_at, updated_at) "
                "ON incident_appeals TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON report_exports, report_download_audits TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, download_count) ON report_exports TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON session_summary_cache, question_answering_audits TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(generation_mode, cache_hash, summary_payload, is_invalidated, updated_at) "
                "ON session_summary_cache TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON integration_configs, integration_sync_audits TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(name, base_url, client_id, client_secret_hash, is_active, grade_passback_enabled, sync_schedule_cron, updated_at) "
                "ON integration_configs TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, records_processed, records_succeeded, records_failed, conflicts, error_details, completed_at) "
                "ON integration_sync_audits TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON privacy_policies, privacy_legal_holds, privacy_dsr_requests, privacy_destruction_logs "
                "TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(is_active) ON privacy_policies TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(is_active, released_at, released_by) ON privacy_legal_holds TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, rejection_reason, export_data, processed_by, completed_at) "
                "ON privacy_dsr_requests TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON telemetry_idempotency_records "
                "TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON telemetry_snapshots TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT SELECT, INSERT ON pad_choices,pad_receipts,pad_checks TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT UPDATE(revision,choice,choice_policy_version,choice_revision,choice_notice_sha256,"
                "choice_recorded_at,withdrawn_at,dispatch_count,last_checked_at) "
                "ON pad_choices TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON verification_schedules,verification_receipts,verification_checks "
                "TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(revision,choice,choice_policy_version,choice_revision,choice_notice_sha256,"
                "withdrawn_at,body,dispatch_count) ON verification_schedules TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON enrollment_policies, enrollment_records, "
                "enrollment_references, enrollment_events TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(revision,policy_id,choice,choice_expires_at,withdrawn_at,assistance_state,"
                "assistance_reason,assistance_requested_at,reference_generation) "
                "ON enrollment_records TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(state,nonce,ciphertext,ended_at) ON enrollment_references TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON analysis_models, analysis_gates, analysis_reports, "
                "analysis_decisions, analysis_bindings, analysis_deployments TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(model_revision, revision) ON analysis_bindings TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON evidence_recordings, evidence_segments, "
                "evidence_replay_grants, evidence_receipts TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT UPDATE(state, revision, legal_hold, started_at, ended_at, error_code, owner_session) "
                "ON evidence_recordings TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT USAGE ON SCHEMA public TO neuroproctor_app")
        )
        await connection.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
        await connection.execute(
            text(
                "GRANT SELECT ON authz_tenants, authz_principals, authz_assignments, authz_audit TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT UPDATE(id) ON authz_tenants TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT UPDATE(status, sessions_revoked_before_ms, sessions_epoch) "
                "ON authz_principals TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT INSERT ON authz_assignments, authz_audit TO neuroproctor_app")
        )
        await connection.execute(
            text("GRANT UPDATE(revoked) ON authz_assignments TO neuroproctor_app")
        )
        await connection.execute(
            text("GRANT INSERT ON authz_principals TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT, UPDATE ON directory_institutions, directory_people, "
                "directory_support, directory_rosters TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT, DELETE ON directory_roster_members TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT SELECT, INSERT ON directory_imports TO neuroproctor_app")
        )
        await connection.execute(
            text("GRANT SELECT, INSERT, UPDATE ON exams_exams TO neuroproctor_app")
        )
        await connection.execute(
            text("GRANT SELECT, INSERT ON exams_policies TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT, DELETE ON exams_enrollments, exams_invigilators TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT SELECT, INSERT ON attempts_attempts TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON media_rooms, media_grants TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT UPDATE(status) ON media_grants TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT UPDATE(state, resume_state, revision, lease_generation, device_id, "
                "session_fingerprint, path, alternative_approved, acknowledged_policy_version, "
                "started_at, ended_at, last_seen_at) ON attempts_attempts TO neuroproctor_app"
            )
        )
        await connection.execute(
            text(
                "GRANT SELECT, INSERT ON attempts_acknowledgements, attempts_events, attempts_receipts TO neuroproctor_app"
            )
        )
        await connection.execute(
            text("GRANT SELECT, INSERT ON attempts_live_requests TO neuroproctor_app")
        )
        await connection.execute(
            text(
                "GRANT UPDATE(acknowledged_at) ON attempts_live_requests TO neuroproctor_app"
            )
        )


async def setup() -> None:
    values = local_environment()
    url = database_url(values, values["NEUROPROCTOR_POSTGRES_DB"])
    engine = create_async_engine(url, hide_parameters=True)
    try:
        await configure_role(engine, values["NEUROPROCTOR_APP_DB_PASSWORD"])
        await asyncio.to_thread(alembic, url, "upgrade", "head")
        await grant_runtime(engine)
    finally:
        await engine.dispose()
    print("Local migrations and least-privileged runtime role configured")


if __name__ == "__main__":
    try:
        asyncio.run(setup())
    except Exception as exc:
        print(
            "Local database setup failed; credentials and raw database errors withheld",
            file=sys.stderr,
        )
        print(type(exc).__name__, file=sys.stderr)
        for frame in traceback.extract_tb(exc.__traceback__):
            print(f"{frame.filename}:{frame.lineno} ({frame.name})", file=sys.stderr)
        raise SystemExit(1) from None
