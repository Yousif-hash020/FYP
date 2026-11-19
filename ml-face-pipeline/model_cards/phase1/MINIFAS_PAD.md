# MiniFASNetV2 PAD research model card

Pinned publisher `b6d5f04ad78778917853b25c778acef6d5626d15`, SHA `a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0`, 1,849,453 bytes, Apache-2.0, exact architecture source and license retained. Restricted weights-only loading. Crop scale 2.7, BGR 80x80, float 0..255 without /255; class 1 publisher bona-fide. Returns raw non-bona-fide score, never calibrated confidence or liveness/impersonation decision.

Actual CPU/CUDA execution passed; v2 CPU/CUDA P50 9.215/9.319 ms. CPU recommended for batch-one diagnostics based on both runs. No bona-fide/print/display/replay ground truth was acquired, no tested attack types or APCER/BPCER/ACER. A crop from a screen demo is not a verified physical attack trial. No training. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED, application disabled. [Details](../reports/ANTI_SPOOFING_EVALUATION.md).
