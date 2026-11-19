# GPU and CPU performance benchmark

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Source: [final v2 JSON](evaluation-v2.json); [earlier v1](evaluation-v1.json) is preserved. Single laptop, batch one, two CPU/OpenCV threads, 11 selected 1024x656 source frames, 320x320 detector input, fixed score/NMS. Two warmups per detector are excluded. Latency includes resize/color conversion, device transfer, inference, output transfer and decoding/NMS. GPU output `.cpu()` synchronizes work. OpenCV's forward stage includes its internal NMS; PyTorch's decoding/NMS is in Python postprocessing, so stage times have different boundaries.

| Detector/backend | Actual device | P50 ms | P95 ms | 1000 / mean ms FPS | Startup ms | Peak process torch CUDA bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| opencv_cpu | cpu | 9.984 | 10.799 | 98.07 | 6.90 | 0 |
| torch_cpu | cpu | 15.850 | 16.562 | 62.92 | 4.05 | 0 |
| torch_cuda | cuda | 8.527 | 9.030 | 117.41 | 7.36 | 27,828,736 |
| script_cuda | cuda | 7.638 | 7.775 | 131.51 | 421.94 | 30,423,552 |
| script_cuda_fp16 | cuda | 10.140 | 12.221 | 95.69 | 2067.65 | 15,792,640 |
| dlib_hog_cpu | cpu | 71.903 | 72.793 | 13.88 | 270.64 | 387,584 |

GPU FP32 TorchScript improves inverse-mean detector throughput by 1.34x over OpenCV CPU in v2; v1 improvement was 1.15x. Absolute rates vary materially between runs and are not a service SLA. v1 FP32 GPU/CPU rates were 79.68/69.19 FPS. Every v2 CUDA mode and video reports actual CUDA with zero fallback. FP16 is slower and moves boxes up to 3.067 pixels; retain FP32. FP32 maximum OpenCV box difference is <0.00005 pixels on these samples. This is numerical parity, not independent accuracy parity across a representative set.

FP32 CUDA stage P50: preprocessing 3.198 ms; inference plus transfers 4.047; Python postprocessing 0.364. Startup omits the first actual model invocation; the video path includes its first cold/JIT invocation. Do not combine warm detector latency with cold video timing without this distinction.

Combined face/landmarks/head/eye pipeline, 70 sampled frames per clip: head P50/P95 21.166/27.779 ms, inverse-mean 36.66 FPS; gaze 22.188/23.921 ms, 46.03 FPS. File seek/decode/JSON overhead is outside these timings. Whole per-clip processing wall time gives only 11.53 and 13.48 sampled frames/sec including repeated file seeks. These are prerecorded samples, not paced full-frame live streams or multi-student capacity tests.

Landmark, pose, eye and actual PAD timings are in their module reports. Face embedding latency is unmeasured because its weights are absent. Whole benchmark wall time 20.09 sec; process CPU usage 268.1% of one logical CPU (~33.5% of eight logical CPUs). Peak sampled process RSS 1,429,553,152 bytes; whole-device NVML used memory 280,219,648 bytes and GPU utilization 25%, sampled every 100 ms. Torch's allocation counter excludes context/reserved/other-library memory. The HOG row's residual CUDA bytes belong to the process from previous modes; HOG itself is CPU-only.

RSS after head/gaze video: 1,380,306,944/1,382,383,616 bytes. Model loading/JIT/caches affect first/last/peak readings; this short sequential run cannot establish long-duration leak freedom. Session/model cleanup and bounded capacity have automated tests. No 30-stream, TensorRT, ONNX Runtime CUDA, deployment throughput or long soak result is claimed. No driver/framework changes or training.
