# Independent-video GPU/CPU benchmark

Actual machine: ASUS TUF Gaming F15 FX506LI, i5-10300H, ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Neural weights were not trained or modified. All application flags remain unchanged.

Source: independent publisher `Example-Person08.mpg`, SHA `618d475f4b1e92bf52d6c4e6b45fa7180a9a5e55995ed50b50f3ac631ab17dd9`. 180 decoded/sampled frames, source24fps, no per-frame pose/gaze truth. Frames are held in CPU RAM and letterboxed to representative webcam sizes; throughput includes resize, validation, models, transfer and postprocessing, while disk/network decode/LiveKit latency is outside the timed loop. Monotonic 100ms synthetic benchmark timestamps and sampling disabled are used for the unpaced processing loop, not claimed as a native-media temporal accuracy test. First cold model call is included. FP32 only; previous FP16 trial was slower and is not promoted.

| Detector input | Frame input | Combined P50 ms | P95 ms | Wall FPS incl. resize | Actual device / fallback count |
| ---: | --- | ---: | ---: | ---: | --- |
| 320 | 640x480 | 16.240 | 21.971 | 48.53 | cuda / 0 |
| 320 | 1280x720 | 24.342 | 26.909 | 33.11 | cuda / 0 |
| 960 | 640x480 | 24.121 | 27.554 | 34.96 | cuda / 0 |
| 960 | 1280x720 | 33.979 | 39.772 | 25.09 | cuda / 0 |

At 960px, face detection still uses exact original weights and GPU execution. dlib landmarks, solvePnP and pupils are CPU stages. Per-module latency/counts and frame quality states are in `independent-v1/gpu-benchmark.json`; conditional stage timing must not be treated as every-frame availability. Higher input resolution raises face recall but costs latency and does not improve landmark NME.

Two isolated model/predictor instances, 60 frames each: aggregate 34.07 FPS, CUDA devices `['cuda', 'cuda']`, fallback counts `[0, 0]`. Scope/state checks pass. Aggregate throughput is not the rate per instance and does not establish 30-student capacity. Single-instance timing does not establish end-to-end service latency.

Peak sampled process RSS 1,336,717,312 bytes; whole-device NVML used memory 559,271,936 bytes; peak GPU utilization 50%, sampled100ms. These are not exclusive model VRAM. Process CPU 106.6% of one logical CPU. Torch allocation and startup counters are preserved per condition. A 15-second warm loop processed 564 repeated frames: sampled RSS first/last/peak `[1255149568, 1253842944, 1255886848]`, torch allocation `[1716224, 1705984, 1716224]`. No long-duration leak claim follows.

Optional module microbenchmarks use a public neutral reference: SFace CPU embedding P50/P95 35.414/40.497 ms; alignment 0.158/0.182. PAD CPU 11.786/14.793; CUDA 12.273/15.158. Twenty timed calls follow two excluded warmups/device. CPU remains reasonable for optional PAD batch1; timing does not qualify attacks. All jobs are bounded, original checkpoints preserved, shared drivers/frameworks/services unchanged.
