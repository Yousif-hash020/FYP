"""Isolated facial diagnostics. No application startup or model download on import."""

from neuroproctor_face.pipeline import FacePipeline, SessionRef

__all__ = ["FacePipeline", "SessionRef"]
