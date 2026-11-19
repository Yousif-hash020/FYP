"""Pinned 2D-FAN4 native68 landmark adapter, publisher crop/heatmap geometry.

BSD-3-Clause architecture and coordinate formulas: Adrian Bulat, face-alignment
608505febb47082eb83c2e54254294b3044d976f. See bundled FAN_LICENSE.
No automatic detector, download or image retention.
"""

import cv2
import numpy as np
import torch

from neuroproctor_face.detection import checked, validate_rgb
from neuroproctor_face.learned import ResearchNetwork
from neuroproctor_face.third_party.fan import FAN

FAN_SHA = "11f355bf0693120222f5955ce3f9dc8fb5763ebb30a47d7906e509490d32e4aa"


def fan_geometry(box):
    box = np.asarray(box, float)
    if box.shape != (4,) or not np.isfinite(box).all() or min(box[2:] - box[:2]) < 32:
        return None
    w, h = box[2:] - box[:2]
    center = (box[:2] + box[2:]) / 2
    center[1] -= h * 0.12
    return center, float((w + h) / 195)


def fan_crop(rgb, center, scale):
    center = np.asarray(center, float)
    # Equivalent to the publisher's integer-truncated inverse transform at [1,1]
    # and [256,256]. Retain black border padding; never stretch a clipped box.
    side = 200 * scale
    ul = np.trunc(center + side * (np.array([1.0, 1.0]) / 256 - 0.5)).astype(int)
    br = np.trunc(center + side * 0.5).astype(int)
    w, h = br - ul
    if min(w, h) < 1 or max(w, h) > 8192:
        return None
    crop = np.zeros((h, w, 3), np.uint8)
    x1, y1 = np.maximum(ul, 0)
    x2, y2 = np.minimum(br, (rgb.shape[1], rgb.shape[0]))
    if x2 <= x1 or y2 <= y1:
        return None
    crop[y1 - ul[1] : y2 - ul[1], x1 - ul[0] : x2 - ul[0]] = rgb[y1:y2, x1:x2]
    return cv2.resize(crop, (256, 256))


def heatmap_points(heatmaps, center, scale):
    hm = np.asarray(heatmaps, float)
    if hm.shape != (68, 64, 64) or not np.isfinite(hm).all():
        return None
    flat = hm.reshape(68, -1)
    indices = flat.argmax(axis=1)
    if np.median(flat.max(axis=1)) <= 0:
        return None
    points = np.column_stack((indices % 64, indices // 64)).astype(float)
    for i, (x, y) in enumerate(points.astype(int)):
        if 0 < x < 63 and 0 < y < 63:
            points[i] += 0.25 * np.sign(
                [hm[i, y, x + 1] - hm[i, y, x - 1], hm[i, y + 1, x] - hm[i, y - 1, x]]
            )
    # Pixel centers, inverse heatmap affine, without discarding subpixel output.
    return (points + 0.5 - 32) * (200 * scale / 64) + np.asarray(center)


class FANLandmarks(ResearchNetwork):
    model_id = "2dfan4-native68:" + FAN_SHA

    def __init__(self, path, *, device="cuda"):
        checked(path, FAN_SHA, 95641761)
        self._setup(FAN(4), path, FAN_SHA, 95641761, device)

    def detect(self, rgb, box):
        validate_rgb(rgb)
        geometry = fan_geometry(box)
        if geometry is None:
            return None
        center, scale = geometry
        crop = fan_crop(rgb, center, scale)
        if crop is None:
            return None
        x = torch.from_numpy(crop.transpose(2, 0, 1).copy()).float()[None] / 255
        heatmaps = self.forward(x)[-1][0].cpu().numpy()
        return heatmap_points(heatmaps, center, scale)
