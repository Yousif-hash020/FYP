"""In-memory telemetry aggregation, percentile math, and alarm evaluation engine."""

from __future__ import annotations

import collections
import statistics
import time
import uuid
from datetime import UTC, datetime

from neuroproctor.modules.telemetry.models import (
    AiInferenceMetric,
    AlarmCode,
    AlarmRecord,
    AlarmSeverity,
    ApiLatencyMetric,
    AuthDenialMetric,
    DeepHealthReport,
    MediaQoSMetric,
    QueueMetric,
    RecorderFailureMetric,
    SubsystemHealth,
    SubsystemStatus,
    TelemetryReport,
)
from neuroproctor.modules.telemetry.ports import SubsystemProbePort

MAX_BUFFER_SIZE = 5000


class TelemetryEngine:
    """Thread-safe telemetry collector, percentile distribution calculator, and alarm engine."""

    def __init__(self) -> None:
        self._api_records: collections.deque[tuple[str, str, float, bool, float]] = (
            collections.deque(maxlen=MAX_BUFFER_SIZE)
        )
        self._ai_records: collections.deque[tuple[str, str, int, float, float, bool, float]] = (
            collections.deque(maxlen=MAX_BUFFER_SIZE)
        )
        self._media_records: collections.deque[tuple[str, str, float, float, float, float]] = (
            collections.deque(maxlen=MAX_BUFFER_SIZE)
        )
        self._queue_snapshots: dict[str, tuple[int, float, float, int, float]] = {}
        self._auth_denials: collections.deque[tuple[str, str, float]] = collections.deque(
            maxlen=MAX_BUFFER_SIZE
        )
        self._recorder_failures: collections.deque[tuple[str, bool, float]] = collections.deque(
            maxlen=MAX_BUFFER_SIZE
        )
        self._subsystem_probes: list[SubsystemProbePort] = []

    def register_probe(self, probe: SubsystemProbePort) -> None:
        self._subsystem_probes.append(probe)

    def record_api_call(
        self, endpoint: str, method: str, duration_ms: float, is_error: bool
    ) -> None:
        self._api_records.append((endpoint, method.upper(), duration_ms, is_error, time.time()))

    def record_ai_inference(
        self,
        pipeline_name: str,
        device: str,
        batch_size: int,
        duration_ms: float,
        queue_wait_ms: float,
        is_timeout: bool,
    ) -> None:
        self._ai_records.append(
            (
                pipeline_name,
                device.upper(),
                batch_size,
                duration_ms,
                queue_wait_ms,
                is_timeout,
                time.time(),
            )
        )

    def record_media_qos(
        self,
        room_id: str,
        attempt_id: str,
        packet_loss_pct: float,
        jitter_ms: float,
        bitrate_kbps: float,
    ) -> None:
        self._media_records.append(
            (room_id, attempt_id, packet_loss_pct, jitter_ms, bitrate_kbps, time.time())
        )

    def update_queue_metric(
        self,
        queue_name: str,
        depth: int,
        enqueued_rate: float,
        processing_ms: float,
        dead_letters: int,
    ) -> None:
        self._queue_snapshots[queue_name] = (
            depth,
            enqueued_rate,
            processing_ms,
            dead_letters,
            time.time(),
        )

    def record_auth_denial(self, reason: str, sample_endpoint: str) -> None:
        self._auth_denials.append((reason, sample_endpoint, time.time()))

    def record_recorder_failure(self, failure_type: str, recovered: bool) -> None:
        self._recorder_failures.append((failure_type, recovered, time.time()))

    @staticmethod
    def _compute_percentiles(values: list[float]) -> tuple[float, float, float, float]:
        if not values:
            return 0.0, 0.0, 0.0, 0.0
        sorted_vals = sorted(values)
        n = len(sorted_vals)

        def percentile(p: float) -> float:
            idx = int(round(p * (n - 1)))
            return sorted_vals[min(max(idx, 0), n - 1)]

        return (
            round(percentile(0.50), 2),
            round(percentile(0.90), 2),
            round(percentile(0.95), 2),
            round(percentile(0.99), 2),
        )

    def compile_api_metrics(self) -> list[ApiLatencyMetric]:
        grouped: dict[tuple[str, str], list[tuple[float, bool]]] = {}
        for endpoint, method, duration, is_error, _ in list(self._api_records):
            grouped.setdefault((endpoint, method), []).append((duration, is_error))

        results: list[ApiLatencyMetric] = []
        for (endpoint, method), entries in grouped.items():
            durations = [d for d, _ in entries]
            errors = sum(1 for _, err in entries if err)
            p50, p90, p95, p99 = self._compute_percentiles(durations)
            error_rate = round(errors / len(entries), 4) if entries else 0.0
            results.append(
                ApiLatencyMetric(
                    endpoint=endpoint,
                    method=method,
                    count=len(entries),
                    p50_ms=p50,
                    p90_ms=p90,
                    p95_ms=p95,
                    p99_ms=p99,
                    error_rate=error_rate,
                )
            )
        return results

    def compile_ai_metrics(self) -> list[AiInferenceMetric]:
        grouped: dict[tuple[str, str], list[tuple[int, float, float, bool]]] = {}
        for name, device, batch, dur, q_wait, timeout, _ in list(self._ai_records):
            grouped.setdefault((name, device), []).append((batch, dur, q_wait, timeout))

        results: list[AiInferenceMetric] = []
        for (name, device), entries in grouped.items():
            durations = [d for _, d, _, _ in entries]
            waits = [w for _, _, w, _ in entries]
            batches = [b for b, _, _, _ in entries]
            timeouts = sum(1 for _, _, _, t in entries if t)
            p50, p90, p95, p99 = self._compute_percentiles(durations)
            results.append(
                AiInferenceMetric(
                    pipeline_name=name,
                    device="GPU" if device == "GPU" else "CPU",
                    batch_size=int(statistics.mean(batches)) if batches else 1,
                    avg_duration_ms=round(statistics.mean(durations), 2) if durations else 0.0,
                    p95_duration_ms=p95,
                    queue_wait_ms=round(statistics.mean(waits), 2) if waits else 0.0,
                    timeouts=timeouts,
                )
            )
        return results

    def compile_media_qos_metrics(self) -> list[MediaQoSMetric]:
        grouped: dict[tuple[str, str], list[tuple[float, float, float]]] = {}
        for room, attempt, loss, jitter, bitrate, _ in list(self._media_records):
            grouped.setdefault((room, attempt), []).append((loss, jitter, bitrate))

        results: list[MediaQoSMetric] = []
        for (room, attempt), entries in grouped.items():
            losses = [loss for loss, _, _ in entries]
            jitters = [j for _, j, _ in entries]
            bitrates = [b for _, _, b in entries]
            avg_loss = statistics.mean(losses) if losses else 0.0
            avg_jitter = statistics.mean(jitters) if jitters else 0.0
            avg_bitrate = statistics.mean(bitrates) if bitrates else 0.0

            # Quality score 0.0 - 1.0 (degrades with loss and jitter)
            quality_score = max(0.0, min(1.0, 1.0 - (avg_loss / 20.0) - (avg_jitter / 200.0)))

            results.append(
                MediaQoSMetric(
                    room_id=room,
                    attempt_id=attempt,
                    packet_loss_pct=round(avg_loss, 2),
                    jitter_ms=round(avg_jitter, 2),
                    bitrate_kbps=round(avg_bitrate, 2),
                    quality_score=round(quality_score, 3),
                )
            )
        return results

    def compile_queue_metrics(self) -> list[QueueMetric]:
        return [
            QueueMetric(
                queue_name=name,
                depth=depth,
                enqueued_rate=round(rate, 2),
                processing_ms=round(proc, 2),
                dead_letters=dead,
            )
            for name, (depth, rate, proc, dead, _) in self._queue_snapshots.items()
        ]

    def compile_auth_denials(self) -> list[AuthDenialMetric]:
        counts: dict[str, list[tuple[str, float]]] = {}
        for reason, endpoint, ts in list(self._auth_denials):
            counts.setdefault(reason, []).append((endpoint, ts))

        return [
            AuthDenialMetric(
                reason=reason,
                count=len(entries),
                sample_endpoint=entries[-1][0],
                last_denied_at=datetime.fromtimestamp(entries[-1][1], tz=UTC),
            )
            for reason, entries in counts.items()
        ]

    def compile_recorder_failures(self) -> list[RecorderFailureMetric]:
        counts: dict[str, list[tuple[bool, float]]] = {}
        for ftype, rec, ts in list(self._recorder_failures):
            counts.setdefault(ftype, []).append((rec, ts))

        return [
            RecorderFailureMetric(
                failure_type=ftype,
                count=len(entries),
                last_failed_at=datetime.fromtimestamp(entries[-1][1], tz=UTC),
                recovered=entries[-1][0],
            )
            for ftype, entries in counts.items()
        ]

    def evaluate_alarms(self) -> list[AlarmRecord]:
        now = datetime.now(UTC)
        alarms: list[AlarmRecord] = []

        # 1. API Error Spike Alarm (> 5% error rate across endpoints)
        api_metrics = self.compile_api_metrics()
        for m in api_metrics:
            if m.count >= 5 and m.error_rate > 0.05:
                alarms.append(
                    AlarmRecord(
                        code=AlarmCode.ALARM_API_ERROR_SPIKE,
                        severity=AlarmSeverity.CRITICAL,
                        message=(
                            f"API error spike on {m.method} {m.endpoint}: error "
                            f"rate {m.error_rate * 100:.1f}% exceeds 5.0% threshold"
                        ),
                        triggered_at=now,
                        threshold=0.05,
                        current_value=m.error_rate,
                    )
                )

        # 2. API Latency P95 Alarm (> 500ms)
        for m in api_metrics:
            if m.count >= 5 and m.p95_ms > 500.0:
                alarms.append(
                    AlarmRecord(
                        code=AlarmCode.ALARM_API_LATENCY_P95,
                        severity=AlarmSeverity.WARNING,
                        message=(
                            f"High API latency on {m.method} {m.endpoint}: "
                            f"P95 of {m.p95_ms}ms exceeds 500ms threshold"
                        ),
                        triggered_at=now,
                        threshold=500.0,
                        current_value=m.p95_ms,
                    )
                )

        # 3. Auth Denial Spike (> 10 denials)
        denials = self.compile_auth_denials()
        total_denials = sum(d.count for d in denials)
        if total_denials > 10:
            alarms.append(
                AlarmRecord(
                    code=AlarmCode.ALARM_AUTH_DENIAL_SPIKE,
                    severity=AlarmSeverity.WARNING,
                    message=(
                        f"Authorization denial spike: {total_denials} "
                        f"denials recorded across recent window"
                    ),
                    triggered_at=now,
                    threshold=10.0,
                    current_value=float(total_denials),
                )
            )

        # 4. Queue Backpressure (> 100 depth)
        for q in self.compile_queue_metrics():
            if q.depth > 100:
                alarms.append(
                    AlarmRecord(
                        code=AlarmCode.ALARM_QUEUE_BACKPRESSURE,
                        severity=AlarmSeverity.CRITICAL,
                        message=(
                            f"Queue backlog on {q.queue_name}: depth "
                            f"{q.depth} exceeds 100-item backpressure threshold"
                        ),
                        triggered_at=now,
                        threshold=100.0,
                        current_value=float(q.depth),
                    )
                )

        # 5. Media QoS Degraded (> 5% packet loss)
        for qos in self.compile_media_qos_metrics():
            if qos.packet_loss_pct > 5.0:
                alarms.append(
                    AlarmRecord(
                        code=AlarmCode.ALARM_MEDIA_QOS_DEGRADED,
                        severity=AlarmSeverity.WARNING,
                        message=(
                            f"SFU media QoS degradation in room {qos.room_id}: "
                            f"{qos.packet_loss_pct}% packet loss exceeds 5% threshold"
                        ),
                        triggered_at=now,
                        threshold=5.0,
                        current_value=qos.packet_loss_pct,
                    )
                )

        # 6. Recorder Failure Alarm (> 0 unrecovered failures)
        recorders = self.compile_recorder_failures()
        unrecovered = sum(1 for r in recorders if not r.recovered)
        if unrecovered > 0:
            alarms.append(
                AlarmRecord(
                    code=AlarmCode.ALARM_RECORDER_FAILURE,
                    severity=AlarmSeverity.CRITICAL,
                    message=(
                        f"Evidence recording failure: {unrecovered} "
                        f"unrecovered storage or egress faults detected"
                    ),
                    triggered_at=now,
                    threshold=0.0,
                    current_value=float(unrecovered),
                )
            )

        return alarms

    def compile_telemetry_report(self, institution_id: uuid.UUID) -> TelemetryReport:
        now = datetime.now(UTC)
        start = datetime.fromtimestamp(now.timestamp() - 3600.0, tz=UTC)
        return TelemetryReport(
            institution_id=institution_id,
            period_start=start,
            period_end=now,
            api_latencies=self.compile_api_metrics(),
            ai_latencies=self.compile_ai_metrics(),
            media_qos=self.compile_media_qos_metrics(),
            queues=self.compile_queue_metrics(),
            auth_denials=self.compile_auth_denials(),
            recorder_failures=self.compile_recorder_failures(),
            active_alarms=self.evaluate_alarms(),
        )

    async def check_deep_health(self) -> DeepHealthReport:
        subsystem_statuses: list[SubsystemHealth] = []
        for probe in self._subsystem_probes:
            status = await probe.probe()
            subsystem_statuses.append(status)

        active_alarms = self.evaluate_alarms()
        has_critical = any(a.severity == AlarmSeverity.CRITICAL for a in active_alarms)
        has_unavailable = any(s.status == SubsystemStatus.UNAVAILABLE for s in subsystem_statuses)
        has_degraded = any(s.status == SubsystemStatus.DEGRADED for s in subsystem_statuses) or any(
            a.severity == AlarmSeverity.WARNING for a in active_alarms
        )

        overall: SubsystemStatus
        if has_critical or has_unavailable:
            overall = SubsystemStatus.UNAVAILABLE
        elif has_degraded:
            overall = SubsystemStatus.DEGRADED
        else:
            overall = SubsystemStatus.HEALTHY

        # Estimate capacity headroom percentage based on queue depths and API errors
        headroom = 100.0
        if active_alarms:
            headroom -= min(60.0, len(active_alarms) * 15.0)

        return DeepHealthReport(
            overall_status=overall,
            timestamp=datetime.now(UTC),
            subsystems=subsystem_statuses,
            active_alarms=active_alarms,
            capacity_headroom_pct=round(max(0.0, headroom), 1),
        )
