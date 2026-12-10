"""Universal Multi-LMS Architecture module."""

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
    LMSUserMapping,
    LTILaunchPayload,
)
from neuroproctor.modules.lms.service import LMSService

__all__ = [
    "BaseLMSConnector",
    "BlackboardConnector",
    "BrightspaceConnector",
    "CanvasConnector",
    "LMSConnectionConfig",
    "LMSProviderType",
    "LMSService",
    "LMSSyncSummary",
    "LMSUserMapping",
    "LTILaunchPayload",
    "MoodleConnector",
]
