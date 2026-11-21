import cv2, torch
import numpy as np
from pathlib import Path

FYP_ROOT = Path(r'C:\Users\Hamza\Desktop\FYP')
from ai.face_detection import FaceDetector
from ai.head_pose import HeadPoseEstimator
from ai.gaze_estimation import GazeEstimator

models_dir = FYP_ROOT / 'models'
detector = FaceDetector(str(models_dir / 'face_detection' / 'det_10g.onnx'))
head_pose = HeadPoseEstimator(str(models_dir / 'head_pose' / '6DRepNet_300W_LP_AFLW2000.pth'))
gaze = GazeEstimator(weights_path=str(models_dir / 'gaze' / 'l2cs_scrfd_ft.pth'))

def eval_image(img_path):
    img = cv2.imread(str(img_path))
    dets = detector.detect(img)
    if not dets:
        return 'NO_FACE', (0,0,0), 'NO_FACE', (0,0), 0.0
    det = dets[0]
    hp = head_pose.estimate(img, det.bbox)
    gz = gaze.estimate_from_frame(img, det.bbox, head_pose=hp)
    return hp.direction, (hp.pitch, hp.yaw, hp.roll), gz.direction, (gz.gaze_pitch, gz.gaze_yaw), gz.confidence

p04_dir = FYP_ROOT / 'ml-face-pipeline' / '.local' / 'independent-v1' / 'pointing04'
test_set = [
    ('STRAIGHT / SCREEN', p04_dir / 'person01246+0+0.jpg'),
    ('UP',                p04_dir / 'person01272+30+0.jpg'),
    ('DOWN',              p04_dir / 'person01220-30+0.jpg'),
    ('RIGHT',             p04_dir / 'person01249+0+45.jpg'),
    ('LEFT',              p04_dir / 'person01243+0-45.jpg'),
]

header = f"{'GROUND TRUTH':22s} | {'HP DIR':10s} | {'HP PITCH':8s} | {'HP YAW':8s} | {'GZ DIR':14s} | {'GZ PITCH':8s} | {'GZ YAW':8s} | {'CONF':5s}"
print(header)
print('-' * len(header))
for target, p in test_set:
    hp_dir, (hp_p, hp_y, hp_r), gz_dir, (gz_p, gz_y), conf = eval_image(p)
    print(f"{target:22s} | {hp_dir:10s} | {hp_p:8.1f} | {hp_y:8.1f} | {gz_dir:14s} | {gz_p:8.1f} | {gz_y:8.1f} | {conf:5.2f}")
