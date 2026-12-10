"""
NeuroProctor AI — Face Anti-Spoofing / Presentation Attack Detection (PAD).
Dual-Branch MobileNetV3 / MiniFASNet Architecture.
Backend: PyTorch on CUDA / CPU.
Features:
- Dual-Branch fusion: MiniFASNetV2 (80x80 micro-texture) + EfficientNet-B0 (224x224 contextual liveness)
- Target Attacks: Print, Video Replay, Paper Masks, 3D Silicone Masks
- Full backward compatibility with MiniFASNetV2 single-branch checkpoints
"""

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
from collections import OrderedDict
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as tv_models
from .model_paths import get_model_path


@dataclass
class PADResult:
    is_bona_fide: bool
    liveness_score: float      # [0, 1] probability of bona fide face
    spoof_score: float         # [0, 1] probability of spoof attack
    decision: str              # BONA_FIDE, SPOOF_SUSPECTED, UNCERTAIN
    threshold: float


class Conv_block(nn.Module):
    def __init__(
        self,
        in_c: int,
        out_c: int,
        kernel: int | tuple[int, int] = (1, 1),
        stride: int | tuple[int, int] = (1, 1),
        padding: int | tuple[int, int] = (0, 0),
        groups: int = 1,
    ) -> None:
        super().__init__()
        self.conv = nn.Conv2d(in_c, out_c, kernel_size=kernel, stride=stride, padding=padding, groups=groups, bias=False)
        self.bn = nn.BatchNorm2d(out_c)
        self.prelu = nn.PReLU(out_c)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out: torch.Tensor = self.prelu(self.bn(self.conv(x)))
        return out


class Linear_block(nn.Module):
    def __init__(
        self,
        in_c: int,
        out_c: int,
        kernel: int | tuple[int, int] = (1, 1),
        stride: int | tuple[int, int] = (1, 1),
        padding: int | tuple[int, int] = (0, 0),
        groups: int = 1,
    ) -> None:
        super().__init__()
        self.conv = nn.Conv2d(in_c, out_c, kernel_size=kernel, stride=stride, padding=padding, groups=groups, bias=False)
        self.bn = nn.BatchNorm2d(out_c)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out: torch.Tensor = self.bn(self.conv(x))
        return out


class Depth_Wise(nn.Module):
    def __init__(
        self,
        in_c: int,
        out_c: int,
        exp_c: int,
        kernel: int | tuple[int, int] = (3, 3),
        stride: int | tuple[int, int] = (2, 2),
        padding: int | tuple[int, int] = (1, 1),
    ) -> None:
        super().__init__()
        self.conv = Conv_block(in_c, exp_c, kernel=(1, 1), stride=(1, 1), padding=(0, 0))
        self.conv_dw = Conv_block(exp_c, exp_c, kernel=kernel, stride=stride, padding=padding, groups=exp_c)
        self.project = Linear_block(exp_c, out_c, kernel=(1, 1), stride=(1, 1), padding=(0, 0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out: torch.Tensor = self.project(self.conv_dw(self.conv(x)))
        return out


class ResidualBottleneck(nn.Module):
    def __init__(self, channels: int, exp_c: int) -> None:
        super().__init__()
        self.conv = Conv_block(channels, exp_c, kernel=(1, 1), stride=(1, 1), padding=(0, 0))
        self.conv_dw = Conv_block(exp_c, exp_c, kernel=(3, 3), stride=(1, 1), padding=(1, 1), groups=exp_c)
        self.project = Linear_block(exp_c, channels, kernel=(1, 1), stride=(1, 1), padding=(0, 0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out: torch.Tensor = x + self.project(self.conv_dw(self.conv(x)))
        return out


class MiniFASNetModel(nn.Module):
    """
    MiniFASNet V2 lightweight backbone for Presentation Attack Detection.
    Exact layer-shapes matching Silent-Face-Anti-Spoofing weights.
    """
    def __init__(self) -> None:
        super().__init__()
        self.conv1 = Conv_block(3, 32, kernel=(3, 3), stride=(2, 2), padding=(1, 1))
        self.conv2_dw = Conv_block(32, 32, kernel=(3, 3), stride=(1, 1), padding=(1, 1), groups=32)
        self.conv_23 = Depth_Wise(32, 64, exp_c=103, kernel=(3, 3), stride=(2, 2), padding=(1, 1))
        self.conv_3 = nn.ModuleDict({'model': nn.Sequential(
            ResidualBottleneck(64, 13),
            ResidualBottleneck(64, 13),
            ResidualBottleneck(64, 13),
            ResidualBottleneck(64, 13),
        )})
        self.conv_34 = Depth_Wise(64, 128, exp_c=231, kernel=(3, 3), stride=(2, 2), padding=(1, 1))
        self.conv_4 = nn.ModuleDict({'model': nn.Sequential(
            ResidualBottleneck(128, 231),
            ResidualBottleneck(128, 52),
            ResidualBottleneck(128, 26),
            ResidualBottleneck(128, 77),
            ResidualBottleneck(128, 26),
            ResidualBottleneck(128, 26),
        )})
        self.conv_45 = Depth_Wise(128, 128, exp_c=308, kernel=(3, 3), stride=(2, 2), padding=(1, 1))
        self.conv_5 = nn.ModuleDict({'model': nn.Sequential(
            ResidualBottleneck(128, 26),
            ResidualBottleneck(128, 26),
        )})
        self.conv_6_sep = Conv_block(128, 512, kernel=(1, 1), stride=(1, 1), padding=(0, 0))
        self.conv_6_dw = Linear_block(512, 512, kernel=(5, 5), stride=(1, 1), padding=(0, 0), groups=512)
        self.linear = nn.Linear(512, 128, bias=False)
        self.bn = nn.BatchNorm1d(128)
        self.prob = nn.Linear(128, 3, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.conv1(x)
        x = self.conv2_dw(x)
        x = self.conv_23(x)
        x = self.conv_3['model'](x)
        x = self.conv_34(x)
        x = self.conv_4['model'](x)
        x = self.conv_45(x)
        x = self.conv_5['model'](x)
        x = self.conv_6_sep(x)
        x = self.conv_6_dw(x)
        x = torch.flatten(x, 1)
        x = self.bn(self.linear(x))
        out: torch.Tensor = self.prob(x)
        return out


def MiniFASNetV2(*_args: object, **_kwargs: object) -> MiniFASNetModel:
    return MiniFASNetModel()


def crop_clamped_patch(
    img_bgr: np.ndarray,
    bbox: Sequence[float],
    scale: float,
    out_size: int,
    border_mode: int = cv2.BORDER_CONSTANT,
) -> np.ndarray:
    """Crops face region at scale factor without extreme aspect distortion."""
    h, w = img_bgr.shape[:2]
    x1, y1, x2, y2 = [float(v) for v in bbox]
    bw, bh = max(8.0, x2 - x1), max(8.0, y2 - y1)
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    nw, nh = bw * scale, bh * scale
    lx, ty = int(cx - nw / 2.0), int(cy - nh / 2.0)
    rx, by = int(cx + nw / 2.0), int(cy + nh / 2.0)

    if border_mode == cv2.BORDER_CONSTANT:
        cx1, cy1 = max(0, lx), max(0, ty)
        cx2, cy2 = min(w - 1, rx), min(h - 1, by)
        patch = img_bgr[cy1 : cy2 + 1, cx1 : cx2 + 1]
    else:
        tp, lp = max(0, -ty), max(0, -lx)
        bp, rp = max(0, by - h), max(0, rx - w)
        patch = img_bgr[max(0, ty) : min(h, by), max(0, lx) : min(w, rx)]
        if patch.size > 0 and (tp or bp or lp or rp):
            patch = cv2.copyMakeBorder(patch, tp, bp, lp, rp, border_mode)

    if patch.size == 0:
        patch = img_bgr
    return np.asarray(cv2.resize(patch, (out_size, out_size), interpolation=cv2.INTER_LINEAR))


def extract_minifas_embedding(m: MiniFASNetModel, x80: torch.Tensor) -> torch.Tensor:
    x = m.conv1(x80)
    x = m.conv2_dw(x)
    x = m.conv_23(x)
    x = m.conv_3["model"](x)
    x = m.conv_34(x)
    x = m.conv_4["model"](x)
    x = m.conv_45(x)
    x = m.conv_5["model"](x)
    x = m.conv_6_sep(x)
    x = m.conv_6_dw(x)
    x = torch.flatten(x, 1)
    emb: torch.Tensor = m.bn(m.linear(x))
    return emb


class DualBranchPADNet(nn.Module):
    """Dual-scale PAD classifier fusing MiniFASNetV2 (80x80) and EfficientNet-B0 (224x224)."""

    def __init__(self, pretrained_ctx: bool = False) -> None:
        super().__init__()
        self.minifas = MiniFASNetModel()
        weights = tv_models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained_ctx else None
        ctx = tv_models.efficientnet_b0(weights=weights)
        self.ctx_features = ctx.features
        self.ctx_pool = ctx.avgpool
        self.ctx_proj = nn.Sequential(
            nn.Flatten(),
            nn.Linear(1280, 128),
            nn.Hardswish(inplace=True),
            nn.Dropout(0.35),
        )
        self.fusion_head = nn.Sequential(
            nn.Linear(256, 64),
            nn.ReLU(inplace=True),
            nn.Dropout(0.35),
            nn.Linear(64, 2),
        )

    def load_minifas_init(self, minifas_ckpt: str) -> None:
        sd = torch.load(minifas_ckpt, map_location="cpu", weights_only=True)
        clean_sd = OrderedDict((k[7:] if k.startswith("module.") else k, v) for k, v in sd.items())
        self.minifas.load_state_dict(clean_sd, strict=True)

    def forward(self, x80: torch.Tensor, x224: torch.Tensor) -> torch.Tensor:
        f_tex = F.normalize(extract_minifas_embedding(self.minifas, x80), dim=1)
        f_ctx = F.normalize(self.ctx_proj(self.ctx_pool(self.ctx_features(x224))), dim=1)
        logits: torch.Tensor = self.fusion_head(torch.cat([f_tex, f_ctx], dim=1))
        return logits


class AntiSpoofingEngine:
    """Unified Presentation Attack Detection Engine."""

    def __init__(
        self,
        weights_path: Optional[str] = None,
        bona_fide_threshold: Optional[float] = None,
        device: Optional[str] = None,
    ):
        if weights_path is None:
            cand_dual = get_model_path("anti_spoofing/pad_dual_v4.pth")
            if cand_dual.exists():
                weights_path = str(cand_dual)
            else:
                weights_path = str(get_model_path("anti_spoofing/minifas-v2.pth"))

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"

        self.weights_path = str(weights_path)
        self.device = device
        self.score_history: List[float] = []

        ckpt = torch.load(self.weights_path, map_location="cpu", weights_only=True)
        self.model: nn.Module
        if isinstance(ckpt, dict) and "state_dict" in ckpt:
            self.is_dual_branch = True
            self.ctx_scale = float(ckpt.get("crop_ctx_scale", 1.45))
            default_th = float(ckpt.get("val_threshold", 0.57))
            self.bona_fide_threshold = float(default_th if bona_fide_threshold is None else bona_fide_threshold)
            self.model = DualBranchPADNet(pretrained_ctx=False)
            self.model.load_state_dict(ckpt["state_dict"], strict=True)
        else:
            self.is_dual_branch = False
            self.ctx_scale = 2.7
            self.bona_fide_threshold = float(0.60 if bona_fide_threshold is None else bona_fide_threshold)
            self.model = MiniFASNetModel()
            clean_sd = {k.replace("module.", ""): v for k, v in ckpt.items()}
            self.model.load_state_dict(clean_sd, strict=True)

        self.model.to(self.device).eval()
        self.bona_fide_threshold = round(float(self.bona_fide_threshold), 4)
        self._mean = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(3, 1, 1)
        self._std = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(3, 1, 1)

    def predict(
        self,
        frame: np.ndarray,
        bbox: Tuple[float, float, float, float],
    ) -> PADResult:
        """Runs presentation attack detection on face crop."""
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0 or frame.ndim != 3:
            return PADResult(
                is_bona_fide=True,
                liveness_score=0.5,
                spoof_score=0.5,
                decision="UNCERTAIN",
                threshold=self.bona_fide_threshold,
            )

        if self.is_dual_branch:
            p80 = crop_clamped_patch(frame, bbox, scale=2.7, out_size=80, border_mode=cv2.BORDER_REFLECT_101)
            p224 = crop_clamped_patch(frame, bbox, scale=self.ctx_scale, out_size=224, border_mode=cv2.BORDER_REFLECT_101)

            t80 = ((cv2.cvtColor(p80, cv2.COLOR_BGR2RGB).transpose(2, 0, 1).astype(np.float32) / 255.0) - self._mean) / self._std
            t224 = ((cv2.cvtColor(p224, cv2.COLOR_BGR2RGB).transpose(2, 0, 1).astype(np.float32) / 255.0) - self._mean) / self._std

            tensor80 = torch.from_numpy(t80).unsqueeze(0).to(self.device)
            tensor224 = torch.from_numpy(t224).unsqueeze(0).to(self.device)

            with torch.inference_mode():
                logits = self.model(tensor80, tensor224)
                probs = F.softmax(logits, dim=1).cpu().numpy()[0]

            liveness_score = float(probs[1])
            spoof_score = float(probs[0])
        else:
            p80 = crop_clamped_patch(frame, bbox, scale=2.7, out_size=80, border_mode=cv2.BORDER_REFLECT_101)
            t80 = ((cv2.cvtColor(p80, cv2.COLOR_BGR2RGB).transpose(2, 0, 1).astype(np.float32) / 255.0) - self._mean) / self._std
            tensor80 = torch.from_numpy(t80).unsqueeze(0).to(self.device)

            with torch.inference_mode():
                logits = self.model(tensor80)
                probs = F.softmax(logits, dim=1).cpu().numpy()[0]

            liveness_score = float(probs[1])
            spoof_score = float(probs[0] + probs[2])

        is_bona_fide = bool(liveness_score >= self.bona_fide_threshold)
        decision = "BONA_FIDE" if is_bona_fide else ("SPOOF_SUSPECTED" if spoof_score > 0.70 else "UNCERTAIN")

        return PADResult(
            is_bona_fide=is_bona_fide,
            liveness_score=round(liveness_score, 4),
            spoof_score=round(spoof_score, 4),
            decision=decision,
            threshold=self.bona_fide_threshold,
        )
