"""Rehearse migrations and real authorization checks in a disposable local database."""

from __future__ import annotations

import asyncio
import argparse
import os
import subprocess
import sys
import traceback
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from database_setup import configure_role, grant_runtime
from local_database import ROOT, alembic, database_url, local_environment, uv_executable


async def main(mode: str = "full", *, preserve: bool = False) -> int:
    values = local_environment()
    uv_bin = uv_executable()
    database = f"np_authz_test_{uuid4().hex}"
    operator_url = database_url(values, values["NEUROPROCTOR_POSTGRES_DB"])
    operator = create_async_engine(
        operator_url, isolation_level="AUTOCOMMIT", hide_parameters=True
    )
    admin_url = database_url(values, database)
    admin = create_async_engine(admin_url, hide_parameters=True)
    created = False
    try:
        async with operator.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{database}"'))
            created = True
        await configure_role(admin, values["NEUROPROCTOR_APP_DB_PASSWORD"])
        await asyncio.to_thread(alembic, admin_url, "upgrade", "head")
        diagnostic = mode == "capture-native-auto" and bool(
            os.environ.get("NP_NATIVE_SCENARIOS")
        )
        round_trip = not diagnostic and not preserve
        if round_trip:
            await asyncio.to_thread(alembic, admin_url, "downgrade", "base")
        async with admin.connect() as connection:
            count = await connection.scalar(
                text(
                    "SELECT count(*) FROM pg_tables WHERE schemaname='public' "
                    "AND (tablename LIKE 'authz_%' OR tablename LIKE 'directory_%' OR tablename LIKE 'exams_%' OR tablename LIKE 'attempts_%' OR tablename LIKE 'media_%' OR tablename LIKE 'evidence_%' OR tablename LIKE 'analysis_%' OR tablename LIKE 'enrollment_%' OR tablename LIKE 'verification_%' OR tablename LIKE 'pad_%' OR tablename LIKE 'observation_%' OR tablename LIKE 'temporal_%' OR tablename LIKE 'incident_%' OR tablename = 'incidents')"
                )
            )
            if count != 0 and round_trip:
                raise RuntimeError("Downgrade left module tables behind")
        if round_trip:
            await asyncio.to_thread(alembic, admin_url, "upgrade", "head")
        else:
            print(
                "Fresh synthetic database upgraded only; no downgrade or destructive cleanup"
            )
        await grant_runtime(admin)
        env = {
            **os.environ,
            "NP_TEST_LIVEKIT_KEY": values["NEUROPROCTOR_LIVEKIT_API_KEY"],
            "NP_TEST_LIVEKIT_SECRET": values["NEUROPROCTOR_LIVEKIT_API_SECRET"],
            "NP_TEST_ADMIN_DATABASE_URL": admin_url,
            "NP_TEST_RUNTIME_DATABASE_URL": database_url(
                values, database, runtime=True
            ),
        }
        if mode == "capture-manual":
            env["NP_CAPTURE_MANUAL"] = "true"
        command = [uv_bin, "run", "pytest", "integration_tests"]
        if mode == "alerts":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_alerts_database.py",
                "-s",
            ]
        if mode == "incidents":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_incidents_database.py",
                "-s",
            ]
        if mode == "temporal":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_temporal_database.py",
                "-s",
            ]
        if mode == "observation":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_observation_database.py",
                "-s",
            ]
        if mode == "camera-worker":
            # Explicitly run with the caller's isolated monitoring Python; the
            # normal API environment deliberately has no native CV/RTC runtime.
            command = [
                sys.executable,
                "-m",
                "pytest",
                "integration_tests/test_camera_worker_database.py",
                "-s",
                "--tb=short",
            ]
            env["PYTHONPATH"] = os.pathsep.join(
                str(ROOT / path) for path in ("ml", "apps/api/src", "apps/api")
            )
            env["NP_TEST_NATIVE_CAMERA_WORKER"] = "true"
        if mode == "camera-authority":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_camera_authority_database.py",
                "-s",
            ]
        if mode == "sprint25":
            command = [
                sys.executable,
                "-m",
                "pytest",
                "integration_tests/test_camera_authority_database.py",
                "integration_tests/test_camera_worker_database.py",
                "integration_tests/test_media_database.py",
                "integration_tests/test_observation_database.py",
                "integration_tests/test_temporal_database.py",
                "-s",
                "--tb=short",
            ]
            env["PYTHONPATH"] = os.pathsep.join(
                str(ROOT / path) for path in ("ml", "apps/api/src", "apps/api")
            )
            env["NP_TEST_NATIVE_CAMERA_WORKER"] = "true"
            env["NP_TEST_NATIVE_RTC_PORT"] = "7880"
            env["NP_TEST_CAMERA_WORKER_REPORT"] = str(
                ROOT
                / "ml/reports/sprint25-protected-native-camera-database-20261028.json"
            )
        if mode == "pad":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_pad_database.py",
                "-s",
            ]
        if mode == "video-only":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_video_only_database.py",
                "-s",
            ]
        if mode == "verification":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_verification_database.py",
                "-s",
            ]
        if mode == "enrollment":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_enrollment_database.py",
                "-s",
            ]
        if mode == "analysis":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_analysis_database.py",
                "-s",
            ]
        if mode == "evidence":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_evidence_database.py",
                "-s",
            ]
        if mode == "evidence-browser":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_evidence_browser.py",
                "-s",
            ]
        if mode == "media":
            command.extend(["-k", "media", "-s"])
        if mode == "media-browser":
            command.extend(["-k", "test_two_student_actual_sfu", "-s"])
        if mode == "capture-manual":
            command.extend(["-k", "test_two_student_actual_sfu and capture", "-s"])
        if mode == "capture-native-auto":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_capture_native_browser.py",
                "-s",
            ]
        if mode == "monitoring":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_media_browser.py",
                "-k",
                "monitoring",
                "-s",
            ]
        if mode == "monitoring-requests":
            command = [
                uv_bin,
                "run",
                "pytest",
                "integration_tests/test_live_requests_database.py",
                "-s",
            ]
        if mode == "load":
            command.extend(
                [
                    "-k",
                    "measured_authenticated_authorization_concurrency or "
                    "directory_update_race_and_measured_bounded_reads or "
                    "institution_upsert_revision_and_import_limit_with_safe_errors or "
                    "frozen_started_policy_and_measured_exam_reads or "
                    "attempt_rls_append_only_final_state_runtime_grants_and_measured_reads",
                ]
            )
        report = {
            "alerts": "api-alerts-integration.xml",
            "incidents": "api-incidents-integration.xml",
            "temporal": "api-temporal-integration.xml",
            "observation": "api-observation-integration.xml",
            "camera-worker": "api-camera-worker-integration.xml",
            "camera-authority": "api-camera-authority-integration.xml",
            "sprint25": "sprint25-postgresql-media-integration.xml",
            "pad": "api-pad-integration.xml",
            "video-only": "api-video-only-integration.xml",
            "verification": "api-verification-integration.xml",
            "enrollment": "api-enrollment-integration.xml",
            "analysis": "api-analysis-integration.xml",
            "full": "api-authorization-integration.xml",
            "evidence": "api-evidence-integration.xml",
            "evidence-browser": "api-evidence-browser-integration.xml",
            "load": "api-load-integration.xml",
            "media": "api-media-integration.xml",
            "media-browser": "api-media-browser-integration.xml",
            "capture-manual": "api-capture-manual-session.xml",
            "capture-native-auto": "api-capture-native-auto.xml",
            "monitoring": "api-monitoring-integration.xml",
            "monitoring-requests": "api-live-requests-integration.xml",
        }[mode]
        command.append("--junitxml=../../artifacts/test-results/" + report)
        completed = await asyncio.to_thread(
            subprocess.run,
            command,
            cwd=ROOT / "apps" / "api",
            env=env,
        )
        return completed.returncode
    finally:
        await admin.dispose()
        if created and not preserve:
            # Identifier is constructed only from the fixed prefix and uuid4 hex;
            # never delete the user's application DB or any preexisting resource.
            async with operator.connect() as connection:
                await connection.execute(
                    text(f'DROP DATABASE "{database}" WITH (FORCE)')
                )
            print(
                "Removed only the newly created synthetic authorization test database"
            )
        elif created:
            print(f"Preserved synthetic verification database: {database}")
        await operator.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=[
            "alerts",
            "incidents",
            "temporal",
            "observation",
            "camera-worker",
            "camera-authority",
            "sprint25",
            "pad",
            "video-only",
            "verification",
            "enrollment",
            "analysis",
            "evidence",
            "evidence-browser",
            "full",
            "load",
            "media",
            "media-browser",
            "capture-manual",
            "capture-native-auto",
            "monitoring",
            "monitoring-requests",
        ],
        default="full",
    )
    parser.add_argument(
        "--preserve",
        action="store_true",
        help="No downgrade or DROP; keep synthetic DB",
    )
    args = parser.parse_args()
    try:
        raise SystemExit(asyncio.run(main(args.mode, preserve=args.preserve)))
    except Exception as exc:
        traceback.print_exc()
        print(
            f"Authorization integration failed ({type(exc).__name__}); raw DB errors withheld",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
