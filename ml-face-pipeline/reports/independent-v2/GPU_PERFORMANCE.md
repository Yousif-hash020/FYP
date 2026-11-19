# GPU and real-video performance

Actual GTX1650Ti4GiB, driver617.42, torch2.9.1+cu126, i5-10300H. No other GPU processes were stopped. Same authorized Person08 publisher video, SHA618d475f4b1e92bf52d6c4e6b45fa7180a9a5e55995ed50b50f3ac631ab17dd9,180 sampled decoded frames and640x480/1280x720 letterboxes as v1. Loop timing includes resize+preprocess+models, excludes decode/network/LiveKit. Unpaced synthetic100ms timestamps are not temporal-accuracy evidence. Cold first call included. GPU clocks/load can differ between runs.

| Profile | Resolution | WallFPS | CombinedP50ms | CombinedP95ms | Quality states |
| --- | --- | --- | --- | --- | --- |
| legacy | 640x480 | 76.29 | 10.19 | 14.87 | {'HEURISTIC_QUALITY_PASSED': 180} |
| legacy | 1280x720 | 52.32 | 15.44 | 19.24 | {'HEURISTIC_QUALITY_PASSED': 180} |
| scrfd_fan | 640x480 | 15.86 | 58.46 | 72.92 | {'HEURISTIC_QUALITY_PASSED': 180} |
| scrfd_fan | 1280x720 | 15.27 | 60.27 | 72.55 | {'HEURISTIC_QUALITY_PASSED': 180} |
| all_research | 640x480 | 9.71 | 98.23 | 109.25 | {'HEURISTIC_QUALITY_PASSED': 180} |
| all_research | 1280x720 | 8.85 | 106.43 | 122.83 | {'HEURISTIC_QUALITY_PASSED': 180} |

The pre-fix run's14.2FPS at720p skipped87/180 frames; it is preserved as gpu-benchmark-before-quality-fix.json and must not be advertised as full analysis throughput. Current results use fixed64x64 spatial-detail evaluation. Per-stage latency/sample counts, actual devices, loading time and GPU allocations are in gpu-benchmark.json. Detector-only960 performance is21.91FPS, including resize/decoding/NMS, not neural-forward-only132FPS. The previous132FPS claim used a different computational boundary and cannot be substituted here.

Peak sampled processRSS1.818GiB; whole-device usedVRAM1.356GiB includes unrelated processes and CUDA libraries. Peak sampled utilization69%; processCPU1.82core equivalents. Two scope-isolated streams share one serialized model instance: 8.93aggregateFPS,60 frames each. This is not per-streamFPS or30-student capacity. Fifteen-second warm memory trace is retained; no long-term leak claim. Torch/cuBLAS context workspace can persist after model teardown; registered instance weights are released. CUDA freeze() embedding retained SCRFD constants was replaced with traced buffers for worker cleanup.

Larger/stronger models materially improve accuracy but cost throughput. Recommend private offline diagnostics and a bounded latest-frame scheduler for any approved lab integration; do not assume the100ms sampler meets a real-time multi-student deadline. Neither source-video direction accuracy nor precise gaze is established by this benchmark.
