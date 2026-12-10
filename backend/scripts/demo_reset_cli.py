"""Restricted development-only CLI operation for NeuroProctor Demo University reset.
Can only be executed locally from the terminal. Bypasses HTTP layer while maintaining
full database isolation, environment protection, and audit logging.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Ensure backend/src and ai_services are in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
API_SRC = str(PROJECT_ROOT / "src")
AI_ROOT = str(PROJECT_ROOT.parent / "ai_services")
if AI_ROOT not in sys.path:
    sys.path.insert(0, AI_ROOT)
if API_SRC not in sys.path:
    sys.path.insert(0, API_SRC)

from neuroproctor.common.config import get_settings
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.store import DemoUniversityStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("demo_reset_cli")


def execute_cli_reset(confirm: bool = False) -> dict:
    settings = get_settings()
    env = os.environ.get("NEUROPROCTOR_ENVIRONMENT", os.environ.get("APP_ENV", settings.environment)).lower()

    # 1. Environment Guard
    if env in ("production", "staging"):
        logger.error("SECURITY VIOLATION: Demo reset CLI is strictly forbidden in production/staging environments!")
        sys.exit(1)

    if not confirm:
        logger.error("Safety check: --confirm flag is required to execute demo reset.")
        sys.exit(2)

    db = DatabaseManager.get_instance()
    logger.info("Target database: %s", db.active_database_info)

    logger.warning("AUDIT SECURITY EVENT [CLI_DEMO_RESET]: Initiating authorized local CLI demo reset...")
    store = DemoUniversityStore.get_instance(db)
    stats = store.reset()

    logger.info("AUDIT SUCCESS [CLI_DEMO_RESET_COMPLETED]: Demo university reset successfully completed.")
    return {
        "status": "SUCCESS",
        "environment": env,
        "database": db.active_database_info,
        "stats": stats,
    }


def main():
    parser = argparse.ArgumentParser(description="NeuroProctor Restricted CLI Demo Reset")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Explicit confirmation required to reset demo records",
    )
    args = parser.parse_args()

    result = execute_cli_reset(confirm=args.confirm)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
