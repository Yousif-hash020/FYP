"""Optional API factory for the isolated native monitoring environment.

Requires the normal identity, SFU, private recorder and observation configuration.
No detector is loaded or enabled. Ordinary API deployments omit this adapter.
"""

from fastapi import FastAPI
from neuroproctor.main import create_app as api_factory

from monitoring.application import run_camera_job


def create_app() -> FastAPI:
    return api_factory(camera_job_runner=run_camera_job)
