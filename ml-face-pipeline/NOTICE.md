# Third-party provenance

MiniFASNet architecture in `src/neuroproctor_face/third_party/minifas.py` is an unmodified copy of `src/model_lib/MiniFASNet.py` from [minivision-ai/Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing), revision `b6d5f04ad78778917853b25c778acef6d5626d15`. The complete upstream Apache License 2.0 is retained as `third_party/MINIFAS_LICENSE` and included in the built wheel. Upstream attribution and authorship are retained; no qualification claim is inherited from the publisher.

The YuNet ONNX weights and their original MIT license remain in ignored local storage. License text is also preserved in `model_cards/licenses/YUNET_LICENSE`. OpenCV Zoo revision is `48b10fa505aeb51fbd127fc60a5c660040e823b7`. The PyTorch executor is independently written for this exact, checksum-pinned graph; it is not a general ONNX implementation.

The existing dlib predictor and Sania demonstration videos remain in their original staging paths. No copy of the predictor, videos or Sania application code is distributed in the wheel. The pinned Sania tree has no LICENSE file; the predictor's 300-W training-data terms and demo redistribution rights require resolution before redistribution or examination use. A README license claim alone does not resolve these restrictions.

No overarching third-party license is granted to the repository's own code by this notice. Model, dataset, software and biometric-processing rights require separate review.

SFace weights are now verified locally at .local/sface.onnx, from the same pinned OpenCV Zoo revision. Their original Apache License 2.0 is retained at model_cards/licenses/SFACE_LICENSE. No weights, images or embeddings are included in the source wheel. V1 failed its FAR screen. The distinct v2 cohort meets empirical FAR/TAR targets but remains SECURITY_REVIEW_REQUIRED; see independent-v2/VERIFICATION_SECURITY.md.


2D-FAN architecture is copied from face-alignment608505febb47082eb83c2e54254294b3044d976f; original BSD3 attribution and full FAN_LICENSE are retained in third_party and in the wheel.6DRepNet deploy topology and L2CS heads follow the pinned authors; original MIT HEAD_LICENSE and L2CS_LICENSE accompany the wheel. SCRFD graph execution/decoding is independently implemented against the exact pinned graph; pretrained InsightFace weights are noncommercial research only. No weights are redistributed. Model/dataset rights and mirror provenance limitations are recorded in reports/independent-v2/MODEL_PROVENANCE.md.
