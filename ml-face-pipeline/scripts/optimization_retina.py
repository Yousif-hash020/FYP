"""One licensed RetinaFace R34 development comparison, never opens final images."""

import sys
import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from optimization_head import LOCAL, ROOT, V2, read, save

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.detection import validate_rgb


class RetinaDetector:
    def __init__(self):
        source = LOCAL / "retina-source"
        sys.path.insert(0, str(source))
        from config import cfg_re34
        from layers.functions.prior_box import PriorBox
        from models.retinaface import RetinaFace
        from utils.box_utils import decode, decode_landmarks

        self.decode, self.decode_landmarks = decode, decode_landmarks
        self.config = {**cfg_re34, "pretrain": False}
        self.model = RetinaFace(self.config)
        state = torch.load(LOCAL / "retinaface_r34.pth", map_location="cpu", weights_only=True)
        self.model.load_state_dict(state, strict=True)
        self.model.eval().cuda()
        self.priors = PriorBox(self.config, (960, 960)).generate_anchors().cuda()

    def detect(self, rgb):
        validate_rgb(rgb)
        height, width = rgb.shape[:2]
        scale = min(960 / width, 960 / height)
        image = np.zeros((960, 960, 3), dtype=np.float32)
        image[: round(height * scale), : round(width * scale)] = cv2.resize(
            rgb[:, :, ::-1], (round(width * scale), round(height * scale))
        )
        image -= (104, 117, 123)
        tensor = torch.from_numpy(image.transpose(2, 0, 1).copy()[None]).cuda()
        with torch.inference_mode():
            loc, conf, landmarks = self.model(tensor)
            boxes = (
                self.decode(loc[0], self.priors, self.config["variance"]).cpu().numpy()
                * 960
                / scale
            )
            points = (
                self.decode_landmarks(landmarks[0], self.priors, self.config["variance"])
                .cpu()
                .numpy()
                * 960
                / scale
            )
            scores = conf[0, :, 1].cpu().numpy()
        indexes = np.flatnonzero(scores >= 0.05)
        indexes = indexes[np.argsort(scores[indexes])[::-1][:5000]]
        boxes, points, scores = boxes[indexes], points[indexes], scores[indexes]
        xywh = boxes.copy()
        xywh[:, 2:] -= xywh[:, :2]
        keep = np.asarray(cv2.dnn.NMSBoxes(xywh.tolist(), scores.tolist(), 0.05, 0.4)).reshape(-1)[
            :512
        ]
        result = []
        for i in keep:
            box = boxes[i].copy()
            box[[0, 2]] = np.clip(box[[0, 2]], 0, width)
            box[[1, 3]] = np.clip(box[[1, 3]], 0, height)
            if np.isfinite(box).all() and min(box[2:] - box[:2]) >= 4:
                result.append(
                    {
                        "bbox": box.tolist(),
                        "confidence": float(scores[i]),
                        "keypoints": points[i].reshape(5, 2).tolist(),
                    }
                )
        return result

    def close(self):
        self.model.cpu()
        self.model, self.priors = None, None
        torch.cuda.empty_cache()


def main():
    if torch.cuda.mem_get_info()[0] < 1536 * 1024**2:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    plan = read(ROOT / "reports/independent-v2/wider-selection.json")
    files = {r["id"]: r for r in read(ROOT / "reports/independent-v2/wider-files.json")}
    rows = [r for r in plan["records"] if r["split"] == "development"]
    truth, predictions, latency = {}, {}, []
    torch.cuda.reset_peak_memory_stats()
    monitor = Monitor()
    model = RetinaDetector()
    try:
        for row in rows:
            valid, ignored = [], []
            for b in row["boxes_xywh_attributes"]:
                x, y, w, h = b[:4]
                if min(w, h) > 0:
                    (ignored if b[7] else valid).append([x, y, x + w, y + h])
            truth[row["id"]] = {"valid": valid, "ignore": ignored}
            rgb = cv2.cvtColor(cv2.imread(str(V2 / files[row["id"]]["path"])), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            predictions[row["id"]] = model.detect(rgb)
            latency.append((time.perf_counter() - tick) * 1000)
        metrics = {
            str(t): detection_metrics(truth, predictions, threshold=t)
            for t in [0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
        }
        best = max(metrics, key=lambda k: metrics[k]["f1"])
        save(
            "retina-development.json",
            {
                "artifact": read(LOCAL / "retina-artifact.json"),
                "images": len(rows),
                "configuration": {"input_size": 960, "maximum_detections": 512, "nms_iou": 0.4},
                "metrics": metrics,
                "best_threshold": float(best),
                "best_F1": metrics[best]["f1"],
                "latency": stats(latency),
                "resources": monitor.close(),
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "actual_device": "cuda",
                "compatible_output_keys": ["bbox", "confidence", "keypoints"],
                "application_enabled": False,
            },
        )
        print(
            {
                "development_images": len(rows),
                "best_threshold": best,
                "best_F1": metrics[best]["f1"],
            },
            flush=True,
        )
    finally:
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    main()
