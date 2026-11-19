"""Tests for telemetry collection, percentile latency distributions, and threshold alarms."""

import pytest

from neuroproctor.modules.telemetry.engine import TelemetryEngine
from neuroproctor.modules.telemetry.models import (
    AlarmCode,
    AlarmSeverity,
    SubsystemHealth,
    SubsystemStatus,
)
from neuroproctor.modules.telemetry.ports import SubsystemProbePort


class MockProbe(SubsystemProbePort):
    def __init__(self, name: str, status: SubsystemStatus) -> None:
        self._name = name
        self._status = status

    async def probe(self) -> SubsystemHealth:
        return SubsystemHealth(
            name=self._name,
            status=self._status,
            latency_ms=1.5,
            message="Mock probe result",
        )


def test_percentile_calculations() -> None:
    engine = TelemetryEngine()
    # Record 100 sample calls from 1ms to 100ms
    for i in range(1, 101):
        engine.record_api_call("/api/v1/exams", "GET", float(i), is_error=False)

    metrics = engine.compile_api_metrics()
    assert len(metrics) == 1
    m = metrics[0]
    assert m.count == 100
    assert m.p50_ms == 50.0 or m.p50_ms == 51.0
    assert m.p90_ms == 90.0 or m.p90_ms == 91.0
    assert m.p95_ms == 95.0 or m.p95_ms == 96.0
    assert m.p99_ms == 99.0 or m.p99_ms == 100.0
    assert m.error_rate == 0.0


def test_alarm_triggered_on_high_error_rate() -> None:
    engine = TelemetryEngine()
    # 10 requests, 2 errors (20% error rate, exceeds 5% threshold)
    for _ in range(8):
        engine.record_api_call("/api/v1/auth/session", "GET", 20.0, is_error=False)
    for _ in range(2):
        engine.record_api_call("/api/v1/auth/session", "GET", 25.0, is_error=True)

    alarms = engine.evaluate_alarms()
    spike_alarms = [a for a in alarms if a.code == AlarmCode.ALARM_API_ERROR_SPIKE]
    assert len(spike_alarms) == 1
    assert spike_alarms[0].severity == AlarmSeverity.CRITICAL
    assert spike_alarms[0].current_value == 0.2


def test_alarm_triggered_on_high_p95_latency() -> None:
    engine = TelemetryEngine()
    # 10 requests, with high durations
    for _ in range(10):
        engine.record_api_call("/api/v1/reports", "GET", 650.0, is_error=False)

    alarms = engine.evaluate_alarms()
    lat_alarms = [a for a in alarms if a.code == AlarmCode.ALARM_API_LATENCY_P95]
    assert len(lat_alarms) == 1
    assert lat_alarms[0].severity == AlarmSeverity.WARNING
    assert lat_alarms[0].current_value == 650.0


def test_alarm_triggered_on_queue_backpressure() -> None:
    engine = TelemetryEngine()
    engine.update_queue_metric(
        "analysis_worker_queue", depth=150, enqueued_rate=5.0, processing_ms=45.0, dead_letters=0
    )

    alarms = engine.evaluate_alarms()
    q_alarms = [a for a in alarms if a.code == AlarmCode.ALARM_QUEUE_BACKPRESSURE]
    assert len(q_alarms) == 1
    assert q_alarms[0].severity == AlarmSeverity.CRITICAL


def test_alarm_triggered_on_media_qos_degradation() -> None:
    engine = TelemetryEngine()
    engine.record_media_qos(
        "room-123", "attempt-456", packet_loss_pct=8.5, jitter_ms=45.0, bitrate_kbps=450.0
    )

    alarms = engine.evaluate_alarms()
    qos_alarms = [a for a in alarms if a.code == AlarmCode.ALARM_MEDIA_QOS_DEGRADED]
    assert len(qos_alarms) == 1
    assert qos_alarms[0].current_value == 8.5


@pytest.mark.anyio
async def test_deep_health_check_aggregation() -> None:
    engine = TelemetryEngine()
    engine.register_probe(MockProbe("Database", SubsystemStatus.HEALTHY))
    engine.register_probe(MockProbe("Storage", SubsystemStatus.HEALTHY))

    report = await engine.check_deep_health()
    assert report.overall_status == SubsystemStatus.HEALTHY
    assert len(report.subsystems) == 2
    assert report.capacity_headroom_pct == 100.0

    # Add degraded probe
    engine.register_probe(MockProbe("SFU", SubsystemStatus.DEGRADED))
    report_deg = await engine.check_deep_health()
    assert report_deg.overall_status == SubsystemStatus.DEGRADED
