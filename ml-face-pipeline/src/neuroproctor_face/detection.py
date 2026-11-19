"""Pinned YuNet CPU/CUDA execution and independent existing dlib baseline."""

import hashlib
import time
from pathlib import Path

import cv2
import numpy as np

from neuroproctor_face.onnx_subset import graph_message

YUNET_SHA = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
LANDMARK_SHA = "fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f"


def checked(path, sha, size=None):
    path = Path(path)
    if (
        not path.is_file()
        or path.is_symlink()
        or (size is not None and path.stat().st_size != size)
    ):
        raise ValueError("Missing or unrecognized local model")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("Model checksum mismatch")
    return data


def validate_rgb(frame):
    if (
        not isinstance(frame, np.ndarray)
        or frame.dtype != np.uint8
        or frame.ndim != 3
        or frame.shape[2] != 3
        or not 32 <= frame.shape[0] <= 2160
        or not 32 <= frame.shape[1] <= 3840
    ):
        raise ValueError("Expected bounded uint8 RGB HWC frame")


def tensor_array(item):
    dtype = {1: np.dtype("<f4"), 7: np.dtype("<i8")}.get(item.data_type)
    if dtype is None:
        raise ValueError("Unsupported pinned tensor encoding")
    if item.raw_data:
        values = np.frombuffer(item.raw_data, dtype=dtype).copy()
    else:
        values = np.array(item.float_data if item.data_type == 1 else item.int64_data, dtype=dtype)
    return values.reshape(tuple(item.dims))


def load_torch_graph(path):
    import torch
    from torch import nn
    from torch.nn import functional as F

    graph = graph_message(checked(path, YUNET_SHA, 232589))
    constants = {v.name: tensor_array(v) for v in graph.initializer}
    allowed = {"Conv", "Relu", "MaxPool", "Resize", "Add", "Transpose", "Reshape", "Sigmoid"}
    if len(graph.node) != 106 or set(n.op_type for n in graph.node) != allowed:
        raise ValueError("Pinned YuNet graph structure changed")

    class Graph(nn.Module):
        def __init__(self):
            super().__init__()
            self.constants = {}
            for index, (name, value) in enumerate(constants.items()):
                key = "constant_" + str(index)
                self.register_buffer(key, torch.from_numpy(value))
                self.constants[name] = key
            self.nodes = []
            for node in graph.node:
                attrs = {}
                for a in node.attribute:
                    if a.name in {"pads", "strides", "dilations", "kernel_shape", "perm"}:
                        attrs[a.name] = tuple(a.ints)
                    elif a.name in {"group", "ceil_mode"}:
                        attrs[a.name] = int(a.i)
                    elif a.name in {"mode", "coordinate_transformation_mode", "nearest_mode"}:
                        attrs[a.name] = a.s.decode()
                if node.op_type == "Reshape":
                    attrs["shape"] = tuple(int(x) for x in constants[node.input[1]])
                if node.op_type == "Resize":
                    if (
                        attrs["mode"] != "nearest"
                        or attrs["coordinate_transformation_mode"] != "asymmetric"
                        or attrs["nearest_mode"] != "floor"
                    ):
                        raise ValueError("Unsupported resize semantics")
                    attrs["scale"] = tuple(float(x) for x in constants[node.input[2]][2:])
                self.nodes.append((node.op_type, tuple(node.input), node.output[0], attrs))
            self.output_names = tuple(v.name for v in graph.output)
            self.input_name = graph.input[0].name

        def forward(self, frame):
            values = {name: getattr(self, key) for name, key in self.constants.items()}
            values[self.input_name] = frame
            for kind, inputs, output, attr in self.nodes:
                x = values[inputs[0]]
                if kind == "Conv":
                    pads = attr.get("pads", (0, 0, 0, 0))
                    if pads[:2] != pads[2:]:
                        raise ValueError("Asymmetric convolution unsupported")
                    value = F.conv2d(
                        x,
                        values[inputs[1]],
                        values[inputs[2]] if len(inputs) > 2 else None,
                        stride=attr.get("strides", (1, 1)),
                        padding=pads[:2],
                        dilation=attr.get("dilations", (1, 1)),
                        groups=attr.get("group", 1),
                    )
                elif kind == "Relu":
                    value = F.relu(x)
                elif kind == "MaxPool":
                    value = F.max_pool2d(
                        x,
                        attr["kernel_shape"],
                        attr["strides"],
                        padding=attr["pads"][:2],
                        ceil_mode=bool(attr["ceil_mode"]),
                    )
                elif kind == "Resize":
                    value = F.interpolate(x, scale_factor=attr["scale"], mode="nearest")
                elif kind == "Add":
                    value = x + values[inputs[1]]
                elif kind == "Transpose":
                    value = x.permute(attr["perm"])
                elif kind == "Reshape":
                    value = x.reshape(attr["shape"])
                else:
                    value = torch.sigmoid(x)
                values[output] = value
            return tuple(values[name] for name in self.output_names)

    return Graph().eval()


class YuNetDetector:
    """BGR letterbox 320/640/960; returns original RGB-frame pixel boxes/keypoints."""

    def __init__(
        self,
        path,
        *,
        device="cuda",
        threshold=0.7,
        half=False,
        allow_cpu_fallback=True,
        compiled=False,
        input_size=320,
        maximum_detections=32,
    ):
        if (
            device not in {"cuda", "cpu", "opencv"}
            or not 0.05 <= threshold <= 0.99
            or input_size not in {320, 640, 960}
            or type(maximum_detections) is not int
            or not 1 <= maximum_detections <= 1000
        ):
            raise ValueError("Invalid face detector configuration")
        checked(path, YUNET_SHA, 232589)
        self.path, self.threshold, self.device = str(path), threshold, device
        self.size = input_size
        self.maximum_detections = maximum_detections
        self.allow_cpu_fallback, self.fallbacks, self.half = allow_cpu_fallback, 0, half
        self.last_timings_ms = {}
        self.model_id = "opencv-yunet-2023mar:" + YUNET_SHA
        if device == "opencv":
            self.model = cv2.FaceDetectorYN.create(
                str(path), "", (self.size, self.size), threshold, 0.3, 5000
            )
        else:
            import torch

            if device == "cuda" and not torch.cuda.is_available():
                if not allow_cpu_fallback:
                    raise RuntimeError("CUDA face detector unavailable")
                self.device, self.fallbacks = "cpu", 1
            self.model = load_torch_graph(path)
            self.output_names = self.model.output_names
            try:
                self.model.to(self.device)
                if half and self.device == "cuda":
                    self.model.half()
                if compiled:
                    dtype = torch.float16 if half and self.device == "cuda" else torch.float32
                    with torch.inference_mode():
                        example = torch.zeros(
                            (1, 3, self.size, self.size), device=self.device, dtype=dtype
                        )
                        self.model = torch.jit.freeze(torch.jit.trace(self.model, example).eval())
            except torch.cuda.OutOfMemoryError:
                if not allow_cpu_fallback:
                    raise
                # Frozen CUDA graphs may embed device constants; reconstruct from verified weights.
                self.model = None
                self.device, self.fallbacks = "cpu", self.fallbacks + 1
                self.half = False
                torch.cuda.empty_cache()
                self.model = load_torch_graph(path).cpu().float()

    def _outputs(self, image):
        import torch

        with torch.inference_mode():
            try:
                tensor = (
                    torch.from_numpy(image.transpose(2, 0, 1).copy()).unsqueeze(0).to(self.device)
                )
                tensor = tensor.half() if self.half and self.device == "cuda" else tensor.float()
                outputs = self.model(tensor)
            except torch.cuda.OutOfMemoryError:
                if self.device != "cuda" or not self.allow_cpu_fallback:
                    raise
                self.model = load_torch_graph(self.path).cpu().float()
                self.device, self.half = "cpu", False
                self.fallbacks += 1
                tensor = None
                torch.cuda.empty_cache()
                outputs = self.model(
                    torch.from_numpy(image.transpose(2, 0, 1).copy()).unsqueeze(0).float()
                )
        return {
            name: value.float().cpu().numpy().reshape(-1, value.shape[-1])
            for name, value in zip(self.output_names, outputs, strict=True)
        }

    def detect(self, rgb):
        began = time.perf_counter()
        validate_rgb(rgb)
        height, width = rgb.shape[:2]
        scale = min(self.size / width, self.size / height)
        nw, nh = round(width * scale), round(height * scale)
        left, top = (self.size - nw) // 2, (self.size - nh) // 2
        image = np.zeros((self.size, self.size, 3), np.uint8)
        image[top : top + nh, left : left + nw] = cv2.resize(rgb[:, :, ::-1], (nw, nh))
        prepared = time.perf_counter()
        if self.device == "opencv":
            _, faces = self.model.detect(image)
            faces = np.empty((0, 15)) if faces is None else faces
            inferred = time.perf_counter()
        else:
            out = self._outputs(image)
            inferred = time.perf_counter()
            candidates = []
            for stride in (8, 16, 32):
                scores = np.sqrt(
                    np.clip(out[f"cls_{stride}"][:, 0], 0, 1)
                    * np.clip(out[f"obj_{stride}"][:, 0], 0, 1)
                )
                selected = np.flatnonzero(scores >= self.threshold)
                for index in selected:
                    row, col = divmod(int(index), self.size // stride)
                    box = out[f"bbox_{stride}"][index]
                    cx, cy = (np.array([col, row]) + box[:2]) * stride
                    w, h = np.exp(np.clip(box[2:], -10, 10)) * stride
                    keypoints = out[f"kps_{stride}"][index].reshape(5, 2)
                    keypoints = (keypoints + (col, row)) * stride
                    candidates.append(
                        [cx - w / 2, cy - h / 2, w, h, *keypoints.ravel(), scores[index]]
                    )
            if candidates:
                array = np.array(candidates)
                selected = cv2.dnn.NMSBoxes(
                    array[:, :4].tolist(), array[:, -1].tolist(), self.threshold, 0.3, top_k=5000
                )
                faces = array[np.asarray(selected).ravel()]
            else:
                faces = np.empty((0, 15))
        result = []
        for face in faces:
            x, y, w, h = face[:4]
            box = np.array([x, y, x + w, y + h], float)
            box = (box - (left, top, left, top)) / scale
            box[[0, 2]] = np.clip(box[[0, 2]], 0, width)
            box[[1, 3]] = np.clip(box[[1, 3]], 0, height)
            if not np.isfinite(face).all() or min(box[2:] - box[:2]) < 4:
                continue
            result.append(
                {
                    "bbox": box.tolist(),
                    "confidence": float(face[-1]),
                    "keypoints": ((face[4:14].reshape(5, 2) - (left, top)) / scale).tolist(),
                }
            )
        result = sorted(result, key=lambda item: item["confidence"], reverse=True)[
            : self.maximum_detections
        ]
        self.last_timings_ms = {
            "preprocessing": (prepared - began) * 1000,
            "inference_and_device_transfer": (inferred - prepared) * 1000,
            "python_postprocessing": (time.perf_counter() - inferred) * 1000,
        }
        # FaceDetectorYN includes its own internal decoding/NMS in the inference stage.
        return result

    def close(self):
        if self.device != "opencv":
            import torch

            self.model.cpu()
            self.model = None
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


class DlibDetector:
    model_id = "dlib-hog-20.0.1"
    device = "cpu"

    def __init__(self):
        import dlib

        self.model = dlib.get_frontal_face_detector()

    def detect(self, rgb):
        validate_rgb(rgb)
        boxes, margins, _ = self.model.run(np.ascontiguousarray(rgb), 0, 0)
        h, w = rgb.shape[:2]
        return [
            {
                "bbox": [
                    max(0, b.left()),
                    max(0, b.top()),
                    min(w, b.right() + 1),
                    min(h, b.bottom() + 1),
                ],
                "confidence": None,
                "decision_margin": float(m),
            }
            for b, m in zip(boxes, margins, strict=True)
        ]


class DlibLandmarks:
    model_id = "dlib-68:" + LANDMARK_SHA
    device = "cpu"

    def __init__(self, path):
        import dlib

        checked(path, LANDMARK_SHA, 99_693_937)
        self.predictor = dlib.shape_predictor(str(path))

    def detect(self, rgb, box):
        import dlib

        x1, y1, x2, y2 = (int(v) for v in box)
        if min(x2 - x1, y2 - y1) < 32:
            return None
        shape = self.predictor(np.ascontiguousarray(rgb), dlib.rectangle(x1, y1, x2 - 1, y2 - 1))
        if shape.num_parts != 68:
            return None
        points = np.array([(shape.part(i).x, shape.part(i).y) for i in range(68)], float)
        if (
            not np.isfinite(points).all()
            or (points < 0).any()
            or (points[:, 0] >= rgb.shape[1]).any()
            or (points[:, 1] >= rgb.shape[0]).any()
        ):
            return None
        return points
