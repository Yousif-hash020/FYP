# Model export manifest

Raw graphs, weights and exports remain in ignored local storage; the wheel carries source/licenses only. Every byte size and SHA256 is in [artifact inventory](../../model_cards/artifacts.json). Exact reload measurements are in [neural export evidence](neural-exports.json) and [SCRFD parity](scrfd-parity.json).

| Export | Fixed NCHW shape | CUDA reload max error | CPU portability max error |
| --- | --- | --- | --- |
| fan-native68-export | [1, 3, 256, 256] | 3.8743019104003906e-07 | 7.152557373046875e-07 |
| 6drepnet-export | [1, 3, 224, 224] | 0.0 | 7.599592208862305e-07 |
| l2cs-export | [1, 3, 448, 448] | 0.0 | 1.9073486328125e-05 |

FAN input is RGB float32 /255 and returns four native68 64x64 heatmaps; the adapter uses the last heatmap and original-pixel inverse crop geometry.6DRepNet input is RGB/ImageNet-normalized224 and returns a3x3 rotation matrix, not Euler angles. L2CS input is RGB/ImageNet-normalized448 and returns two90-bin logits; camera-axis conversion remains outside the exported graph. None emits a calibrated confidence, match verdict or examination decision.

SCRFD CUDA exports are fixed640/960 FP32 graphs with score/box/keypoint heads, normalized RGB (pixel-127.5)/128. Resizing, stride/anchor decoding, NMS and coordinate inversion remain in Python. Both match an independent CPU ONNX Runtime oracle and reload on CUDA. Their CPU portability has not been declared. For live native adapters, traced module buffers are used instead of frozen CUDA constants, allowing instance-weight cleanup. Export parity does not qualify task accuracy.

The original YuNet exports are retained. No training, FP16 conversion, TensorRT or ONNX re-export was performed. Native PyTorch CPU fallbacks remain available. No standalone exporter is an application integration or rights clearance.
