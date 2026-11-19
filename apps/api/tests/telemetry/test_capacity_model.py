"""Tests for the capacity calculation model across bandwidth, CPU, GPU, and storage."""

from neuroproctor.modules.telemetry.capacity import CapacityCalculator
from neuroproctor.modules.telemetry.models import CapacityEstimateRequest


def test_capacity_model_small_cohort() -> None:
    req = CapacityEstimateRequest(
        candidate_count=10,
        exam_duration_hours=2.0,
        video_quality="480p",
        ai_inference_interval_sec=2.0,
        concurrent_invigilators=1,
    )
    res = CapacityCalculator.estimate(req)

    assert res.candidate_count == 10
    # Ingress = 10 * (500 + 32 + 300 + 15) kbps = 8470 kbps = 8.47 Mbps
    assert res.network_ingress_mbps == 8.47
    # Egress = 10 * 500 kbps = 5.0 Mbps
    assert res.network_egress_mbps == 5.0
    # Dedicated GPU: batch size 1 fits within 4096MB
    assert res.gpu_vram_4gb_compliant is True
    assert res.gpu_vram_mb_required <= 4096.0
    # Sustained candidates at 2.0s cadence: floor(28.5 * 2) = 57 candidates
    assert res.gpu_max_sustainable_candidates == 57
    assert len(res.bottlenecks) == 0


def test_capacity_model_gpu_bottleneck_warning() -> None:
    # 80 candidates at 2.0s cadence exceeds single GPU throughput of 57 candidates
    req = CapacityEstimateRequest(
        candidate_count=80,
        exam_duration_hours=2.0,
        video_quality="480p",
        ai_inference_interval_sec=2.0,
        concurrent_invigilators=2,
    )
    res = CapacityCalculator.estimate(req)

    assert res.candidate_count == 80
    assert any("GPU throughput exceeded" in b for b in res.bottlenecks)
    assert any("Increase AI inference interval" in r for r in res.recommendations)


def test_capacity_model_storage_estimates_by_quality() -> None:
    # Compare storage across 720p vs 360p for 50 candidates over 3 hours
    res_720 = CapacityCalculator.estimate(
        CapacityEstimateRequest(
            candidate_count=50,
            exam_duration_hours=3.0,
            video_quality="720p",
        )
    )
    res_360 = CapacityCalculator.estimate(
        CapacityEstimateRequest(
            candidate_count=50,
            exam_duration_hours=3.0,
            video_quality="360p",
        )
    )

    assert res_720.storage_total_gb_required > res_360.storage_total_gb_required
    assert res_720.network_ingress_mbps > res_360.network_ingress_mbps
