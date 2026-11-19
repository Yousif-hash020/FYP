"""Pinned SCRFD-10G research adapter; PyTorch CUDA with native CPU fallback.

Decode follows deepinsight/insightface SCRFD. Pretrained weights are restricted
to noncommercial research. This module does not download weights or qualify use.
"""

import time

import cv2
import numpy as np

from neuroproctor_face.detection import checked, tensor_array, validate_rgb
from neuroproctor_face.onnx_subset import graph_message

SCRFD_SHA = "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91"


def load_scrfd_graph(path):
    import torch
    from torch import nn
    from torch.nn import functional as F

    graph = graph_message(checked(path, SCRFD_SHA, 16923827))
    allowed = {
        "Conv",
        "Relu",
        "Add",
        "Transpose",
        "Reshape",
        "Shape",
        "Gather",
        "Unsqueeze",
        "AveragePool",
        "Mul",
        "Sigmoid",
        "Slice",
        "Concat",
        "Resize",
        "MaxPool",
    }
    if len(graph.node) != 158 or {n.op_type for n in graph.node} != allowed:
        raise ValueError("Pinned SCRFD graph structure changed")

    class Graph(nn.Module):
        def __init__(self):
            super().__init__()
            self.constants, self.arrays = {}, {}
            for i, v in enumerate(graph.initializer):
                value = tensor_array(v)
                if v.data_type == 7:
                    self.arrays[v.name] = value
                else:
                    key = f"constant_{i}"
                    self.register_buffer(key, torch.from_numpy(value))
                    self.constants[v.name] = key
            self.nodes = []
            for n in graph.node:
                attr = {}
                for a in n.attribute:
                    if a.name in {"pads", "strides", "dilations", "kernel_shape", "perm", "axes"}:
                        attr[a.name] = tuple(a.ints)
                    elif a.name in {"group", "ceil_mode", "axis"}:
                        attr[a.name] = int(a.i)
                    elif a.name in {"mode", "coordinate_transformation_mode", "nearest_mode"}:
                        attr[a.name] = a.s.decode()
                self.nodes.append((n.op_type, tuple(n.input), n.output[0], attr))
            self.output_names = tuple(v.name for v in graph.output)
            self.input_name = graph.input[0].name

        def forward(self, frame):
            values = {k: getattr(self, v) for k, v in self.constants.items()}
            values.update(self.arrays)
            values[self.input_name] = frame
            for kind, inputs, output, a in self.nodes:
                x = values[inputs[0]]
                if kind == "Conv":
                    value = F.conv2d(
                        x,
                        values[inputs[1]],
                        values[inputs[2]] if len(inputs) > 2 else None,
                        stride=a["strides"],
                        padding=a["pads"][:2],
                        dilation=a["dilations"],
                        groups=a["group"],
                    )
                elif kind == "Relu":
                    value = F.relu(x)
                elif kind in {"MaxPool", "AveragePool"}:
                    fn = F.max_pool2d if kind == "MaxPool" else F.avg_pool2d
                    value = fn(
                        x,
                        a["kernel_shape"],
                        a["strides"],
                        padding=a["pads"][:2],
                        ceil_mode=bool(a["ceil_mode"]),
                    )
                elif kind == "Add":
                    value = x + values[inputs[1]]
                elif kind == "Mul":
                    value = x * values[inputs[1]]
                elif kind == "Transpose":
                    value = x.permute(a["perm"])
                elif kind == "Reshape":
                    value = x.reshape(tuple(int(v) for v in values[inputs[1]]))
                elif kind == "Shape":
                    # Static input profiles only. The compiled graph freezes these shapes.
                    value = np.array([int(v) for v in x.shape], dtype=np.int64)
                elif kind == "Gather":
                    value = np.take(x, values[inputs[1]], axis=a["axis"])
                elif kind == "Unsqueeze":
                    value = np.expand_dims(x, a["axes"])
                elif kind == "Slice":
                    begin, end = int(values[inputs[1]][0]), int(values[inputs[2]][0])
                    value = x[begin:end]
                elif kind == "Concat":
                    value = np.concatenate([values[v] for v in inputs], axis=a["axis"])
                elif kind == "Resize":
                    if (a["mode"], a["coordinate_transformation_mode"], a["nearest_mode"]) != (
                        "nearest",
                        "asymmetric",
                        "floor",
                    ):
                        raise ValueError("Unsupported pinned resize")
                    value = F.interpolate(
                        x, size=tuple(int(v) for v in values[inputs[3]][2:]), mode="nearest"
                    )
                else:
                    value = torch.sigmoid(x)
                values[output] = value
            return tuple(values[k] for k in self.output_names)

    return Graph().eval()


class SCRFDDetector:
    """Top-left letterbox RGB, (pixel-127.5)/128, two anchors per stride."""

    def __init__(
        self,
        path,
        *,
        input_size=640,
        threshold=0.5,
        maximum_detections=32,
        device="cuda",
        compiled=True,
        allow_cpu_fallback=True,
    ):
        if (
            input_size not in {640, 960}
            or not 0.05 <= threshold <= 0.99
            or type(maximum_detections) is not int
            or not 1 <= maximum_detections <= 1000
            or device not in {"cuda", "cpu"}
        ):
            raise ValueError("Invalid SCRFD configuration")
        checked(path, SCRFD_SHA, 16923827)
        self.path, self.size, self.threshold = str(path), input_size, threshold
        self.maximum_detections, self.device = maximum_detections, device
        self.allow_cpu_fallback, self.fallbacks = allow_cpu_fallback, 0
        self.model_id = "scrfd-10g-noncommercial:" + SCRFD_SHA
        self.last_timings_ms = {}
        if device == "opencv":
            self.model = cv2.dnn.readNetFromONNX(str(path))
        else:
            import torch

            if device == "cuda" and not torch.cuda.is_available():
                if not allow_cpu_fallback:
                    raise RuntimeError("CUDA unavailable")
                self.device, self.fallbacks = "cpu", 1
            self.model = load_scrfd_graph(path)
            try:
                self.model.to(self.device)
                if compiled:
                    with torch.inference_mode():
                        example = torch.zeros((1, 3, self.size, self.size), device=self.device)
                        # Keep weights as module buffers. freeze() embeds CUDA
                        # tensors in process-global JIT code, retaining VRAM
                        # after a worker closes its model instance.
                        self.model = torch.jit.trace(self.model, example).eval()
            except torch.cuda.OutOfMemoryError:
                if not allow_cpu_fallback:
                    raise
                self._fallback()

    def _fallback(self):
        import torch

        self.model = None
        torch.cuda.empty_cache()
        self.model = load_scrfd_graph(self.path).cpu().float()
        self.device, self.fallbacks = "cpu", self.fallbacks + 1

    def _outputs(self, image):
        data = ((image.transpose(2, 0, 1).astype(np.float32) - 127.5) / 128)[None]
        if self.device == "opencv":
            self.model.setInput(data)
            return self.model.forward(
                ["448", "471", "494", "451", "474", "497", "454", "477", "500"]
            )
        import torch

        with torch.inference_mode():
            tensor = torch.from_numpy(data).to(self.device)
            try:
                outputs = self.model(tensor)
            except torch.cuda.OutOfMemoryError:
                if self.device != "cuda" or not self.allow_cpu_fallback:
                    raise
                tensor = None
                self._fallback()
                outputs = self.model(torch.from_numpy(data))
        return [v.cpu().numpy() for v in outputs]

    def detect(self, rgb):
        validate_rgb(rgb)
        began = time.perf_counter()
        height, width = rgb.shape[:2]
        scale = min(self.size / height, self.size / width)
        nw, nh = round(width * scale), round(height * scale)
        image = np.zeros((self.size, self.size, 3), np.uint8)
        image[:nh, :nw] = cv2.resize(rgb, (nw, nh))
        prepared = time.perf_counter()
        out = self._outputs(image)
        inferred = time.perf_counter()
        # Explicit names preserve the publisher score/box/keypoint head order.
        candidates = []
        for i, stride in enumerate((8, 16, 32)):
            scores = np.asarray(out[i]).reshape(-1)
            distances = np.asarray(out[i + 3]).reshape(-1, 4) * stride
            keypoints = np.asarray(out[i + 6]).reshape(-1, 5, 2) * stride
            for index in np.flatnonzero(scores >= self.threshold):
                row, col = divmod(int(index) // 2, self.size // stride)
                cx, cy = col * stride, row * stride
                left, top, right, bottom = distances[index]
                candidates.append(
                    [
                        cx - left,
                        cy - top,
                        left + right,
                        top + bottom,
                        *(keypoints[index] + (cx, cy)).ravel(),
                        scores[index],
                    ]
                )
        result = []
        if candidates:
            array = np.array(candidates)
            keep = cv2.dnn.NMSBoxes(
                array[:, :4].tolist(), array[:, -1].tolist(), self.threshold, 0.4, top_k=5000
            )
            for face in array[np.asarray(keep).reshape(-1)]:
                x, y, w, h = face[:4]
                box = np.array([x, y, x + w, y + h]) / scale
                box[[0, 2]] = np.clip(box[[0, 2]], 0, width)
                box[[1, 3]] = np.clip(box[[1, 3]], 0, height)
                if not np.isfinite(face).all() or min(box[2:] - box[:2]) < 4:
                    continue
                result.append(
                    {
                        "bbox": box.tolist(),
                        "confidence": float(face[-1]),
                        "keypoints": (face[4:14].reshape(5, 2) / scale).tolist(),
                    }
                )
        result.sort(key=lambda r: -r["confidence"])
        self.last_timings_ms = {
            "preprocessing": (prepared - began) * 1000,
            "inference_and_device_transfer": (inferred - prepared) * 1000,
            "python_postprocessing": (time.perf_counter() - inferred) * 1000,
        }
        return result[: self.maximum_detections]

    def close(self):
        if self.model is None:
            return
        if self.device != "opencv":
            import torch

            self.model.cpu()
            self.model = None
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
