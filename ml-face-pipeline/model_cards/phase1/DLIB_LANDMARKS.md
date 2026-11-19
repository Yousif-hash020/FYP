# dlib 68 landmark diagnostic model card

Original predictor SHA `fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f`, 99,693,937 bytes, dlib 20.0.1 CPU. Input is one detected face in original unmirrored RGB coordinates; returns 68 xy points or unavailable. Per-frame landmarks are reused by head/eyes, never cached across students. Predictor and media not redistributed; 300-W training-data restrictions/source rights need resolution.

Actual model loading/finite/shape/bounds tests and 124 valid sampled video outputs passed. CPU-only, no landmark GPU claim. No independent coordinate labels, normalized landmark error or anatomical accuracy measured; no alternative model benchmark. No retraining. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/FACIAL_LANDMARK_EVALUATION.md).
