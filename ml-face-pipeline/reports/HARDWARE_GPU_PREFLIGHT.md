# Hardware and GPU preflight

Current independent phase: the same verified ASUS/GTX1650 Ti hardware is used. The new GPU/video/resource measurements are in GPU_PERFORMANCE_BENCHMARK.md. Only the HDF5 reader h5py was supplemented in owned .local/deps; drivers, CUDA/PyTorch and the API environment were unchanged. The preflight record below is retained from phase1.

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Windows 11 build 26300; Python 3.12.14 in the existing isolated staging runtime. Total system RAM is 34,188,738,560 bytes. NVIDIA reports 4096 MiB dedicated VRAM; torch reports 4,294,639,616 usable device bytes. At initial preflight 3935 MiB was free and utilization was 0%; before the final bounded run 3926 MiB was free and utilization was 0%. The existing CUDA 12.6 PyTorch executed real tensor/model operations successfully on driver 617.42. A standalone CUDA toolkit is not required by this measured wheel runtime.

Initial free storage: C: 68.00 GiB, D: 47.57 GiB. Exact observations are in [hardware-preflight.json](hardware-preflight.json). Existing API and model environments were inspected without modification; the API environment was used only for its Ruff tool. No framework, GPU driver or production dependency was installed.

dlib CUDA is false and OpenCV reports zero CUDA devices. Landmark prediction, geometric pose and pupil operations are CPU tasks. YuNet's exact pinned graph executes with torch on CUDA, with independently checked OpenCV numerical parity. PAD also executed on CUDA; neither a class name nor successful import is used as acceleration evidence.

Each benchmark is batch one, uses two CPU/OpenCV threads, checks at least 512 MiB free VRAM, limits torch allocation to 25% of this device and has a three-minute internal time cap. Startup and inference OOM use verified CPU reconstruction. The preflight did not detect another GPU job; no other process, service or application was stopped. No substantial training run was started.

Final benchmark resource samples: peak process RSS 1,429,553,152 bytes; peak whole-device NVML used memory 280,219,648 bytes; peak device utilization 25%. This is sampled process RAM and whole-device memory, not exclusive model VRAM. Post-run GPU utilization returned to 0%. Old ThinkPad hardware assumptions are not used.
