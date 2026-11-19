# YuNet 2023mar diagnostic model card

Official OpenCV Zoo revision `48b10fa505aeb51fbd127fc60a5c660040e823b7`, SHA `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`, MIT weights. Native model and exact-weight CUDA executor use BGR letterbox 320, float 0..255; score .7/NMS .3; outputs original pixel xyxy/5-keypoint coordinates and uncalibrated detection score. One pass is shared by core downstream modules. Face count is not person count.

Real CPU/eager CUDA/TorchScript CUDA inference and selected-frame numerical parity passed. FP32 CUDA v2 P50/P95 7.638/7.775 ms; 131.51 inverse-mean FPS. FP16 was slower and not selected. Frozen export reload parity passed on CUDA; CPU uses native reconstruction. No neural training here.

Only 11 reused count-labeled frames and 140 unlabeled demo video frames are available. No IoU ground truth/AP/independent F1 or demographic/small/occlusion validation. Status FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. Follow the [evaluation](../reports/FACE_DETECTION_EVALUATION.md) and [manifest](artifacts.json).
