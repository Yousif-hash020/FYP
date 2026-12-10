"""Mathematical capacity and resource estimation model for bandwidth, CPU, GPU, and storage."""

from __future__ import annotations

import math

from neuroproctor.modules.telemetry.models import (
    CapacityEstimateRequest,
    CapacityEstimateResponse,
)

# Constants based on Part 5 development hardware and SFU / model specifications
DEDICATED_GPU_VRAM_MB = 4096.0  # Conservative dedicated GTX 1650 Ti budget from Part 5
GPU_BASE_CUDA_RUNTIME_MB = 600.0
GPU_DETECTOR_WEIGHTS_MB = 250.0
GPU_ACTIVATION_BUFFER_PER_BATCH_MB = 400.0
GPU_INFERENCE_TIME_MS = 35.0  # Measured average frame inference on GTX 1650 Ti

# Bitrate profiles in kbps
STREAM_PROFILES_KBPS = {
    "720p": {
        "video": 1500.0,
        "audio": 64.0,
        "screen": 400.0,
        "signaling": 15.0,
    },
    "480p": {
        "video": 500.0,
        "audio": 32.0,
        "screen": 300.0,
        "signaling": 15.0,
    },
    "360p": {
        "video": 250.0,
        "audio": 32.0,
        "screen": 200.0,
        "signaling": 15.0,
    },
}


class CapacityCalculator:
    """Calculates operational hardware, network, and storage capacity bounds."""

    @classmethod
    def estimate(cls, request: CapacityEstimateRequest) -> CapacityEstimateResponse:
        profile = STREAM_PROFILES_KBPS.get(request.video_quality, STREAM_PROFILES_KBPS["480p"])
        bottlenecks: list[str] = []
        recommendations: list[str] = []

        # 1. Network Bandwidth Calculation
        # Per student ingress (webcam + audio + screen share + signaling telemetry)
        per_student_ingress_kbps = (
            profile["video"] + profile["audio"] + profile["screen"] + profile["signaling"]
        )
        total_ingress_mbps = (request.candidate_count * per_student_ingress_kbps) / 1000.0

        # Egress to invigilator live monitoring consoles
        # Typically invigilators monitor up to 16-candidate video grids concurrently
        monitored_streams = min(request.candidate_count, request.concurrent_invigilators * 16)
        total_egress_mbps = (monitored_streams * profile["video"]) / 1000.0

        if total_ingress_mbps > 500.0:
            bottlenecks.append(
                f"Ingress network saturation risk: {total_ingress_mbps:.1f} "
                f"Mbps exceeds standard 500 Mbps uplink."
            )
            recommendations.append(
                "Consider downgrading to 360p or reducing screen share framerate to 2 FPS."
            )

        # 2. CPU Core Recommendation
        # Base web server (1.0 core) + SFU packet routing overhead (0.04 cores per 10
        # Mbps) + DB worker pool
        sfu_core_need = (total_ingress_mbps + total_egress_mbps) * 0.004
        api_core_need = request.candidate_count * 0.002
        cpu_cores = math.ceil(1.0 + sfu_core_need + api_core_need)

        # 3. GPU VRAM and Throughput Constraints (Part 5 Budget: 4096 MB Dedicated)
        batch_size = 2 if request.candidate_count > 20 else 1
        vram_required_mb = (
            GPU_BASE_CUDA_RUNTIME_MB
            + GPU_DETECTOR_WEIGHTS_MB
            + (GPU_ACTIVATION_BUFFER_PER_BATCH_MB * batch_size)
        )
        is_vram_compliant = vram_required_mb <= DEDICATED_GPU_VRAM_MB

        # Maximum sustained frame throughput on single GTX 1650 Ti:
        # 1000ms / 35ms = ~28.5 FPS.
        # At interval T seconds per student: max_candidates = floor(28.5 * interval_sec)
        sustained_fps = 1000.0 / GPU_INFERENCE_TIME_MS
        max_sustainable_gpu_candidates = math.floor(
            sustained_fps * request.ai_inference_interval_sec
        )

        if request.candidate_count > max_sustainable_gpu_candidates:
            bottlenecks.append(
                f"GPU throughput exceeded: {request.candidate_count} candidates requested, "
                "but single GTX 1650 Ti "
                f"sustains at most {max_sustainable_gpu_candidates} candidates "
                f"at {request.ai_inference_interval_sec}s cadence."
            )
            recommendations.append(
                f"Increase AI inference interval to "
                f"{math.ceil(request.candidate_count / sustained_fps)}s "
                "or route overflow to CPU workers."
            )

        # 4. Storage Consumption (Media Recordings + Telemetry + Biometrics)
        # Media recording bitrate in bytes per second:
        recording_bps = (profile["video"] + profile["audio"] + profile["screen"]) * 1000.0 / 8.0
        recording_gb_per_hour = (recording_bps * 3600.0) / (1024.0**3)
        total_media_storage_gb = (
            request.candidate_count * recording_gb_per_hour * request.exam_duration_hours
        )

        # Telemetry logs & signals: ~2.5 MB/hour per candidate
        telemetry_storage_gb = (
            request.candidate_count * 2.5 * request.exam_duration_hours
        ) / 1024.0

        # Biometric templates: ~50 KB per candidate
        biometric_storage_gb = (request.candidate_count * 0.05) / 1024.0

        total_storage_gb = round(
            total_media_storage_gb + telemetry_storage_gb + biometric_storage_gb, 2
        )

        if total_storage_gb > 120.0:  # Part 5 SSD Partition B free space: 120 GB
            bottlenecks.append(
                f"Local disk storage exceeded: {total_storage_gb:.1f} "
                f"GB exceeds available 120 GB SSD storage buffer."
            )
            recommendations.append(
                "Enable real-time S3 / MinIO offload or configure 30-day lifecycle retention purge."
            )

        return CapacityEstimateResponse(
            candidate_count=request.candidate_count,
            exam_duration_hours=request.exam_duration_hours,
            network_ingress_mbps=round(total_ingress_mbps, 2),
            network_egress_mbps=round(total_egress_mbps, 2),
            cpu_core_recommendation=float(cpu_cores),
            gpu_vram_mb_required=round(vram_required_mb, 1),
            gpu_vram_4gb_compliant=is_vram_compliant,
            gpu_max_sustainable_candidates=max_sustainable_gpu_candidates,
            storage_total_gb_required=total_storage_gb,
            bottlenecks=bottlenecks,
            recommendations=recommendations,
        )
