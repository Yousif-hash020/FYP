"""YouTube-style Video Segment Indexing and Timecode Mapping."""

from __future__ import annotations

import math
from datetime import timedelta
from typing import Any
from uuid import UUID

from neuroproctor.modules.demo_university.models import DemoAIEvent, DemoSession
from neuroproctor.modules.session_intelligence.contracts import VideoSegmentSummary


def format_timecode(seconds: float) -> str:
    """Converts seconds into HH:MM:SS format."""
    total_secs = int(max(0.0, seconds))
    hours = total_secs // 3600
    minutes = (total_secs % 3600) // 60
    secs = total_secs % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def parse_timecode(timecode: str) -> float:
    """Converts HH:MM:SS or MM:SS to seconds."""
    parts = timecode.strip().split(":")
    if len(parts) == 3:
        return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return float(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


class VideoSegmentIndexer:
    """Segments examination recordings and links computer vision telemetry."""

    def __init__(self, segment_duration_seconds: float = 30.0) -> None:
        self.segment_duration = segment_duration_seconds

    def build_video_timeline(
        self,
        session: DemoSession,
        events: list[DemoAIEvent],
    ) -> list[VideoSegmentSummary]:
        """Builds a contiguous sequence of time-indexed video segment summaries."""
        total_duration = max(session.duration_seconds, session.video_duration_seconds, 60.0)
        num_segments = math.ceil(total_duration / self.segment_duration)

        # Bucket events by segment index
        events_by_seg: dict[int, list[DemoAIEvent]] = {}
        for ev in events:
            seg_idx = int(ev.timestamp_offset_seconds // self.segment_duration)
            events_by_seg.setdefault(seg_idx, []).append(ev)

        timeline: list[VideoSegmentSummary] = []

        for seg_idx in range(num_segments):
            start_s = seg_idx * self.segment_duration
            end_s = min(total_duration, (seg_idx + 1) * self.segment_duration)
            seg_events = events_by_seg.get(seg_idx, [])

            event_ids = [e.event_code for e in seg_events]
            event_cats = list({e.category for e in seg_events})

            # Determine visual summary and activity level
            crit = [e for e in seg_events if e.severity in ("HIGH", "CRITICAL")]
            med = [e for e in seg_events if e.severity == "MEDIUM"]

            if crit:
                activity = "ANOMALY"
                visual = f"Critical anomaly detected: {', '.join(e.description for e in crit)}."
            elif med:
                activity = "SUSPICIOUS"
                visual = f"Suspicious movement/gaze logged: {', '.join(e.description for e in med)}."
            elif seg_events:
                activity = "NORMAL"
                visual = f"Candidate actively engaged in examination: {len(seg_events)} telemetry check(s) passed."
            else:
                activity = "NORMAL"
                visual = "Stable video feed, candidate working on exam screen."

            timeline.append(
                VideoSegmentSummary(
                    segment_index=seg_idx,
                    start_seconds=start_s,
                    end_seconds=end_s,
                    start_timecode=format_timecode(start_s),
                    end_timecode=format_timecode(end_s),
                    event_ids=event_ids,
                    event_categories=event_cats,
                    visual_summary=visual,
                    activity_level=activity,
                )
            )

        return timeline
