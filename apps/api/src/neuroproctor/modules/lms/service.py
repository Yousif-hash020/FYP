"""LMS Integration Service managing multi-tenant LMS connectors and synchronization."""

from __future__ import annotations

import logging
from uuid import UUID, uuid4

from neuroproctor.modules.demo_university.generator import INSTITUTION_ID
from neuroproctor.modules.lms.base_connector import BaseLMSConnector
from neuroproctor.modules.lms.connectors import (
    BlackboardConnector,
    BrightspaceConnector,
    CanvasConnector,
    MoodleConnector,
)
from neuroproctor.modules.lms.contracts import (
    LMSConnectionConfig,
    LMSProviderType,
    LMSSyncSummary,
)

logger = logging.getLogger("neuroproctor.lms")


class LMSService:
    """Manages LMS connectors and automated data synchronization across institutions."""

    def __init__(self) -> None:
        self.configs: dict[UUID, LMSConnectionConfig] = {}
        self._seed_default_configs()

    def _seed_default_configs(self) -> None:
        """Seed sandbox connector configs for Demo University."""
        providers: list[tuple[LMSProviderType, str, str]] = [
            ("CANVAS", "Demo University Canvas Instance", "https://canvas.demo.neuroproctor.edu"),
            ("MOODLE", "Demo University Moodle LMS", "https://moodle.demo.neuroproctor.edu"),
            ("BLACKBOARD", "Demo University Blackboard Learn", "https://blackboard.demo.neuroproctor.edu"),
            ("BRIGHTSPACE", "Demo University D2L Brightspace", "https://brightspace.demo.neuroproctor.edu"),
        ]

        for p, name, url in providers:
            cfg = LMSConnectionConfig(
                institution_id=INSTITUTION_ID,
                provider=p,
                display_name=name,
                issuer_url=f"{url}/lti",
                client_id=f"np-lti-{p.lower()}-client",
                deployment_id=f"np-dep-{p.lower()}-01",
                api_base_url=url,
                api_token_preview="np_sec_...9f2a",
                is_active=True if p == "CANVAS" else False,
                is_demo_sandbox=True,
            )
            self.configs[cfg.id] = cfg

    def list_configs(self, institution_id: UUID | None = None) -> list[LMSConnectionConfig]:
        if institution_id:
            return [c for c in self.configs.values() if c.institution_id == institution_id]
        return list(self.configs.values())

    def get_connector(self, config_id: UUID) -> BaseLMSConnector | None:
        cfg = self.configs.get(config_id)
        if not cfg:
            return None

        if cfg.provider == "CANVAS":
            return CanvasConnector(cfg)
        if cfg.provider == "MOODLE":
            return MoodleConnector(cfg)
        if cfg.provider == "BLACKBOARD":
            return BlackboardConnector(cfg)
        if cfg.provider == "BRIGHTSPACE":
            return BrightspaceConnector(cfg)

        return CanvasConnector(cfg)

    async def run_sync(self, config_id: UUID) -> LMSSyncSummary:
        connector = self.get_connector(config_id)
        if not connector:
            return LMSSyncSummary(
                provider="CANVAS",
                status="FAILED",
                errors=["Configuration ID not found"],
            )

        summary = await connector.execute_full_sync()
        if summary.status in ("SUCCESS", "PARTIAL"):
            self.configs[config_id].last_sync_at = summary.sync_timestamp

        return summary
