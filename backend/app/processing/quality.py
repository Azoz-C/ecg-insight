"""Compatibility imports for the retired quality module; no legacy penalty formula."""

from app.quality.features import quality_metrics, recording_quality

__all__ = ["quality_metrics", "recording_quality"]
