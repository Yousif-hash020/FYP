"""Deterministic temporal sliding-window engine for proctoring monitoring rules.

Enforces:
- Multi-frame confirmation windows (eliminating single-frame transient anomalies)
- Chronology verification, sorting, and deduplication
- Explicit stream interruption detection (technical continuity gap, not candidate misconduct)
- Alert storm mitigation via configurable per-rule cooldowns
- Honest phone attribution (always preserving UNKNOWN_OWNERSHIP)
- Explainable natural-language review rationale (never automated disciplinary determinations)
"""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from neuroproctor.modules.observations.contracts import Capability, FrameObservation
from neuroproctor.modules.temporal.contracts import (
    RuleType,
    TemporalMonitoringPolicy,
    TemporalRuleConfig,
    TemporalSignal,
)


def _pts_to_seconds(pts_delta: int, num: int, den: int) -> float:
    if den == 0:
        return 0.0
    return float(pts_delta) * float(num) / float(den)


def _seconds_to_pts(seconds: float, num: int, den: int) -> int:
    if num == 0:
        return 0
    return int(seconds * float(den) / float(num))


class TemporalRuleEngine:
    """Pure, deterministic temporal window aggregator and rule evaluator."""

    def __init__(self, policy: TemporalMonitoringPolicy) -> None:
        self.policy = policy
        self._rules_by_type: dict[RuleType, TemporalRuleConfig] = {
            r.rule_type: r for r in policy.rules if r.enabled
        }

    def evaluate(
        self,
        *,
        institution_id: UUID,
        attempt_id: UUID,
        exam_id: UUID,
        frames: list[FrameObservation],
    ) -> list[TemporalSignal]:
        if not frames:
            return []

        # 1. Chronology normalization: sort by PTS and deduplicate
        sorted_frames = sorted(frames, key=lambda f: f.pts)
        deduped_frames: list[FrameObservation] = []
        last_seen_pts: int | None = None
        for f in sorted_frames:
            if last_seen_pts is not None and f.pts == last_seen_pts:
                # Deduplicate identical timestamp
                continue
            deduped_frames.append(f)
            last_seen_pts = f.pts

        if not deduped_frames:
            return []

        signals: list[TemporalSignal] = []

        # 2. Stream Interruption Detection (gaps between frames exceeding gap_tolerance_seconds)
        gap_rule = self._rules_by_type.get("STREAM_INTERRUPTION")
        if gap_rule and gap_rule.enabled:
            signals.extend(
                self._detect_stream_interruptions(
                    institution_id=institution_id,
                    attempt_id=attempt_id,
                    exam_id=exam_id,
                    frames=deduped_frames,
                    gap_rule=gap_rule,
                )
            )

        # 3. Rule Evaluation for visual proctoring events
        rule_types: tuple[RuleType, ...] = (
            "MULTIPLE_PERSONS",
            "CANDIDATE_ABSENT",
            "SUSTAINED_GAZE_AWAY",
            "PHONE_DETECTED",
        )
        for rule_type in rule_types:
            rule = self._rules_by_type.get(rule_type)
            if not rule or not rule.enabled:
                continue
            rule_signals = self._evaluate_rule_runs(
                rule_type=rule_type,
                rule=rule,
                institution_id=institution_id,
                attempt_id=attempt_id,
                exam_id=exam_id,
                frames=deduped_frames,
            )
            signals.extend(rule_signals)

        signals.sort(key=lambda s: s.start_pts)
        return signals

    def _detect_stream_interruptions(
        self,
        *,
        institution_id: UUID,
        attempt_id: UUID,
        exam_id: UUID,
        frames: list[FrameObservation],
        gap_rule: TemporalRuleConfig,
    ) -> list[TemporalSignal]:
        interruptions: list[TemporalSignal] = []
        last_emitted_pts: int | None = None

        for i in range(1, len(frames)):
            prev_f = frames[i - 1]
            curr_f = frames[i]
            tb_num = curr_f.timebase_num or 1
            tb_den = curr_f.timebase_den or 1000
            gap_seconds = _pts_to_seconds(curr_f.pts - prev_f.pts, tb_num, tb_den)

            if gap_seconds >= self.policy.gap_tolerance_seconds:
                cooldown_pts = _seconds_to_pts(gap_rule.cooldown_seconds, tb_num, tb_den)
                is_suppressed = (
                    last_emitted_pts is not None and (prev_f.pts - last_emitted_pts) < cooldown_pts
                )

                signal = TemporalSignal(
                    id=uuid4(),
                    institution_id=institution_id,
                    attempt_id=attempt_id,
                    exam_id=exam_id,
                    rule_type="STREAM_INTERRUPTION",
                    severity=gap_rule.severity,
                    status="COOLDOWN_SUPPRESSED" if is_suppressed else "ACTIVE",
                    start_pts=prev_f.pts,
                    end_pts=curr_f.pts,
                    duration_seconds=round(gap_seconds, 4),
                    frame_count=1,
                    confidence=1.0,
                    explanation=(
                        f"Media stream gap of {gap_seconds:.2f}s detected between PTS "
                        f"{prev_f.pts} and {curr_f.pts}. Technical continuity interruption; "
                        "does not constitute candidate misconduct."
                    ),
                    details={
                        "gap_seconds": gap_seconds,
                        "tolerance_seconds": self.policy.gap_tolerance_seconds,
                        "prev_segment_id": str(prev_f.segment_id),
                        "curr_segment_id": str(curr_f.segment_id),
                    },
                    requires_human_review=True,
                )
                if not is_suppressed:
                    last_emitted_pts = curr_f.pts
                interruptions.append(signal)

        return interruptions

    def _frame_matches_rule(
        self, frame: FrameObservation, rule_type: RuleType
    ) -> tuple[bool, float, dict[str, Any]]:
        """Return whether usable inference satisfies the rule, its score and metadata."""
        if frame.status != "OBSERVED":
            return False, 0.0, {"quality": frame.status}
        capabilities: dict[RuleType, Capability] = {
            "MULTIPLE_PERSONS": "person",
            "CANDIDATE_ABSENT": "person",
            "PHONE_DETECTED": "phone",
            "SUSTAINED_GAZE_AWAY": "head_pose",
        }
        capability = capabilities.get(rule_type)
        if capability is None:
            return False, 0.0, {"quality": "CAPABILITY_UNAVAILABLE"}
        if frame.capabilities and frame.capabilities.get(capability) != "OBSERVED":
            return False, 0.0, {"quality": "CAPABILITY_UNAVAILABLE"}
        if rule_type == "MULTIPLE_PERSONS":
            matches = frame.person_count > 1 or len(frame.persons) > 1
            conf = max(0.0, 1.0 - frame.uncertainty) if matches else 0.0
            return matches, conf, {"person_count": frame.person_count}

        if rule_type == "CANDIDATE_ABSENT":
            primary_present = any(p.is_primary for p in frame.persons)
            # Object detection does not establish enrollment identity. An
            # unassigned primary track cannot by itself imply student absence.
            matches = frame.person_count == 0
            conf = max(0.0, 1.0 - frame.uncertainty) if matches else 0.0
            return (
                matches,
                conf,
                {"person_count": frame.person_count, "primary_present": primary_present},
            )

        if rule_type == "SUSTAINED_GAZE_AWAY":
            gaze = frame.pose.gaze if frame.pose else "FORWARD"
            yaw = frame.pose.yaw if frame.pose else 0.0
            pitch = frame.pose.pitch if frame.pose else 0.0
            is_diverted = (
                gaze in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "LOOKING_DOWN")
                or abs(yaw) >= 30.0
                or abs(pitch) >= 25.0
            )
            conf = frame.pose.confidence if (frame.pose and is_diverted) else 0.0
            return is_diverted, conf, {"gaze": gaze, "yaw": yaw, "pitch": pitch}

        if rule_type == "PHONE_DETECTED":
            phone_obj = next((o for o in frame.objects if o.label == "phone"), None)
            matches = phone_obj is not None
            conf = phone_obj.confidence if phone_obj else 0.0
            ownership = phone_obj.association.status if phone_obj else "UNKNOWN_OWNERSHIP"
            return matches, conf, {"ownership": ownership}

        return False, 0.0, {}

    def _evaluate_rule_runs(
        self,
        *,
        rule_type: RuleType,
        rule: TemporalRuleConfig,
        institution_id: UUID,
        attempt_id: UUID,
        exam_id: UUID,
        frames: list[FrameObservation],
    ) -> list[TemporalSignal]:
        signals: list[TemporalSignal] = []
        current_run: list[tuple[FrameObservation, float, dict[str, Any]]] = []
        last_emitted_end_pts: int | None = None

        def finalize_run(run: list[tuple[FrameObservation, float, dict[str, Any]]]) -> None:
            nonlocal last_emitted_end_pts
            if not run:
                return

            first_f = run[0][0]
            last_f = run[-1][0]
            tb_num = last_f.timebase_num or 1
            tb_den = last_f.timebase_den or 1000

            duration = _pts_to_seconds(last_f.pts - first_f.pts, tb_num, tb_den)
            count = len(run)
            confidences = [item[1] for item in run]
            mean_conf = sum(confidences) / len(confidences) if confidences else 0.0

            # Check minimum duration, frame count, and confidence thresholds
            if (
                duration >= rule.min_duration_seconds
                and count >= rule.min_frame_count
                and mean_conf >= rule.min_confidence
            ):
                cooldown_pts = _seconds_to_pts(rule.cooldown_seconds, tb_num, tb_den)
                is_suppressed = (
                    last_emitted_end_pts is not None
                    and (first_f.pts - last_emitted_end_pts) < cooldown_pts
                )

                explanation = self._build_explanation(rule_type, count, duration, mean_conf, run)
                signal = TemporalSignal(
                    id=uuid4(),
                    institution_id=institution_id,
                    attempt_id=attempt_id,
                    exam_id=exam_id,
                    rule_type=rule_type,
                    severity=rule.severity,
                    status="COOLDOWN_SUPPRESSED" if is_suppressed else "ACTIVE",
                    start_pts=first_f.pts,
                    end_pts=last_f.pts,
                    duration_seconds=round(duration, 4),
                    frame_count=count,
                    confidence=round(mean_conf, 4),
                    explanation=explanation,
                    details={
                        "rule_min_duration": rule.min_duration_seconds,
                        "rule_min_frames": rule.min_frame_count,
                        "sample_metadata": run[0][2],
                    },
                    requires_human_review=True,
                )
                if not is_suppressed:
                    last_emitted_end_pts = last_f.pts
                signals.append(signal)

        previous: FrameObservation | None = None
        for f in frames:
            if previous is not None and (
                f.segment_id != previous.segment_id
                or (f.timebase_num, f.timebase_den)
                != (previous.timebase_num, previous.timebase_den)
                or _pts_to_seconds(f.pts - previous.pts, f.timebase_num, f.timebase_den)
                >= self.policy.gap_tolerance_seconds
            ):
                # Missing video is not evidence of a continuously visible object.
                finalize_run(current_run)
                current_run = []
            matches, conf, meta = self._frame_matches_rule(f, rule_type)
            if matches and conf >= (
                rule.min_confidence * 0.8
            ):  # allow slight confidence buffer in run
                current_run.append((f, conf, meta))
            else:
                finalize_run(current_run)
                current_run = []
            previous = f

        finalize_run(current_run)
        return signals

    def _build_explanation(
        self,
        rule_type: RuleType,
        count: int,
        duration: float,
        confidence: float,
        run: list[tuple[FrameObservation, float, dict[str, Any]]],
    ) -> str:
        if rule_type == "MULTIPLE_PERSONS":
            return (
                f"Multiple persons observed across {count} frames over {duration:.2f}s "
                f"(mean confidence: {confidence:.2f}). Requires invigilator review."
            )
        if rule_type == "CANDIDATE_ABSENT":
            return (
                f"Candidate absence observed across {count} frames over {duration:.2f}s "
                f"(mean confidence: {confidence:.2f}). Requires invigilator review."
            )
        if rule_type == "SUSTAINED_GAZE_AWAY":
            last_meta = run[-1][2]
            gaze = last_meta.get("gaze", "UNKNOWN")
            return (
                f"Sustained diverted gaze ({gaze}) observed across {count} frames "
                f"over {duration:.2f}s "
                f"(mean confidence: {confidence:.2f}). Requires invigilator review."
            )
        if rule_type == "PHONE_DETECTED":
            return (
                f"Mobile phone observed across {count} frames over {duration:.2f}s "
                f"(ownership: UNKNOWN_OWNERSHIP, mean confidence: {confidence:.2f}). "
                "Requires invigilator review; ownership unverified."
            )
        return f"{rule_type} observed across {count} frames over {duration:.2f}s. Requires review."
