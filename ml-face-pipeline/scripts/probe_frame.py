"""Single prerecorded-frame smoke probe; no local camera or saved face image."""

import json
from uuid import uuid4

import cv2
import torch
from bootstrap import ROOT

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.detection import DlibLandmarks, YuNetDetector

torch.set_num_threads(2)
torch.cuda.set_per_process_memory_fraction(0.25)
video = ROOT.parent / ".local_ai_staging/sania_surveillance/test_videos/headpose-detection.mp4"
capture = cv2.VideoCapture(str(video))
ok, image = capture.read()
capture.release()
assert ok
rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
detector = YuNetDetector(ROOT / ".local/yunet.onnx")
baseline = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv")
print(json.dumps({"gpu_faces": detector.detect(rgb), "opencv_faces": baseline.detect(rgb)}))
landmarks = DlibLandmarks(
    ROOT.parent
    / ".local_ai_staging/sania_surveillance/original_models/shape_predictor_68_face_landmarks.dat"
)
scope = SessionRef(uuid4(), uuid4(), uuid4())
pipeline = FacePipeline(detector, landmarks, authorize=lambda current: current == scope)
pipeline.request_calibration(scope)
for index in range(6):
    result = pipeline.process_frame(rgb, scope, index * 100)
print(json.dumps(result))
pipeline.close()
