"""Bounded phone pilot with validation and atomic recovery; no test access or promotion.

The original wall deadline also counts downtime, so resuming cannot replenish the
approved compute budget. Software fixtures are never independent model evidence.
"""

import argparse
import json
import math
import os
import time
from pathlib import Path
from types import MethodType

from phone_training.checkpoint import load, save
from phone_training.data import audit_records, canonical_hash, digest, safe_path
from phone_training.execution_budget import authorize, execution_limits
from phone_training.metrics import evaluate
from phone_training.model_factory import build_detector, validate_profile
from phone_training.negative_loss import explicit_negative_loss, validate_weight
from phone_training.provenance import snapshot
from phone_training.selection import require_reviewed


def validate_config(config):
    validate_profile(config)
    validate_weight(config.get("negative_loss_weight", 1.0))
    bounds = {
        "batch_size": (2, 4),
        "image_size": (256, 512),
        "gradient_accumulation": (1, 8),
        "max_steps": (1, 200),
        "epochs": (1, 3),
        "max_wall_seconds": (1, 600),
        "gpu_memory_budget_mib": (256, 3072),
        "checkpoint_every_steps": (1, 50),
        "train_limit": (4, 256),
        "validation_limit": (2, 64),
        "early_stopping_patience": (1, 3),
    }
    bounds.update(execution_limits(config))
    for key, (low, high) in bounds.items():
        value = config[key]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Invalid or unapproved {key}")
    if config["test_access"] is not False or config["device"] != "cuda":
        raise ValueError("This approved pilot is CUDA and validation-only")
    if config["num_workers"] != 0 or config["mixed_precision"] is not False:
        raise ValueError("Initial pilot uses zero loader workers and FP32")
    for key, high in (
        ("learning_rate", 0.1),
        ("momentum", 1.0),
        ("weight_decay", 0.1),
        ("brightness_jitter", 0.3),
        ("horizontal_flip_probability", 1.0),
        ("score_threshold", 1.0),
        ("iou_threshold", 1.0),
    ):
        value = config[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= high:
            raise ValueError(f"Invalid {key}")
    if config["learning_rate"] == 0 or config["iou_threshold"] == 0:
        raise ValueError("Learning rate and IoU threshold must be positive")
    if config["task"] != "person_objects" or config["labels"] != ["mobile_phone"]:
        raise ValueError("This pilot is scoped to mobile phones")
    if type(config.get("require_annotation_review", False)) is not bool:
        raise ValueError("Annotation review requirement must be boolean")
    if config.get("require_annotation_review", False):
        for key, lower, upper in (
            ("minimum_reviewed_train_images", 192, 256),
            ("minimum_reviewed_validation_images", 48, 64),
        ):
            if type(config.get(key)) is not int or not lower <= config[key] <= upper:
                raise ValueError("Expanded experiment must preserve approved dataset minimums")


def validate_dataset(config, dataset):
    if dataset["audit_sha256"] != canonical_hash(dataset["audit"]):
        raise ValueError("Dataset audit binding mismatch")
    accepted, _ = audit_records(dataset["samples"])
    if len(accepted) != len(dataset["samples"]):
        raise ValueError("Dataset fails current geometry/rights/leakage audit")
    if config.get("require_annotation_review", False):
        development = [r for r in dataset["samples"] if r["split"] in ("train", "validation")]
        require_reviewed(development, dataset.get("annotation_reviews", []))
        for split, key in (
            ("train", "minimum_reviewed_train_images"),
            ("validation", "minimum_reviewed_validation_images"),
        ):
            rows = [r for r in development if r["split"] == split]
            if len(rows) < config[key] or {r["presence"] for r in rows} != {True, False}:
                raise ValueError("Reviewed dataset is below the approved minimum")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--weights-sha256", required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--budget", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    validate_config(config)
    authorization = authorize(
        config,
        budget_path=args.budget,
        config_path=args.config,
        dataset_path=args.dataset,
        weights_path=args.weights,
        run_path=args.run,
    )
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    validate_dataset(config, dataset)
    if digest(args.weights) != args.weights_sha256:
        raise ValueError("Pretrained weight digest mismatch")
    # Never reinterpret a local pilot as registry/evaluation evidence.
    if args.run.exists() and not args.resume:
        raise ValueError("Run directory already exists; use explicit --resume")
    if args.resume and not (args.run / "latest.json").exists():
        raise ValueError("No complete checkpoint to resume")
    args.run.mkdir(parents=True, exist_ok=True)
    source_binding = snapshot(args.run, args.config, args.dataset, resume=args.resume)
    if authorization is not None:
        marker = args.run / "authorization.json"
        if args.resume:
            if json.loads(marker.read_text(encoding="utf-8")) != authorization:
                raise ValueError("Run authorization changed since checkpoint")
        else:
            marker.write_text(json.dumps(authorization, indent=2), encoding="utf-8")
    run_start_wall = time.time()
    import torch
    from PIL import Image
    from safetensors.torch import save_file
    from torchvision.transforms.functional import pil_to_tensor

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA not available")
    free, total = torch.cuda.mem_get_info()
    if free < (config["gpu_memory_budget_mib"] + 256) * 1024**2:
        raise RuntimeError("Defer training: GPU has insufficient free memory")
    torch.set_num_threads(2)
    torch.manual_seed(config["seed"])
    torch.cuda.set_per_process_memory_fraction(config["gpu_memory_budget_mib"] * 1024**2 / total)
    torch.cuda.reset_peak_memory_stats()
    # COCO's phone head is retained for transfer learning; evaluation filters label77.
    # No automatic model URL download and no untrusted executable deserialization.
    model = build_detector(config)
    model.load_state_dict(torch.load(args.weights, map_location="cpu", weights_only=True))
    original_loss = model.compute_loss

    def loss_with_negatives(self, targets, head_outputs, anchors, matched_idxs):
        losses = original_loss(targets, head_outputs, anchors, matched_idxs)
        losses["classification"] += explicit_negative_loss(
            head_outputs["cls_logits"], targets, weight=config.get("negative_loss_weight", 1.0)
        )
        return losses

    model.compute_loss = MethodType(loss_with_negatives, model)
    model.cuda()
    optimizer = torch.optim.SGD(
        model.parameters(),
        lr=config["learning_rate"],
        momentum=config["momentum"],
        weight_decay=config["weight_decay"],
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config["max_steps"])
    training = [r for r in dataset["samples"] if r["split"] == "train"][: config["train_limit"]]
    validation = [r for r in dataset["samples"] if r["split"] == "validation"][
        : config["validation_limit"]
    ]
    if len(training) < 4 or not validation:
        raise ValueError("Insufficient audited development data")

    def batch(records, augment=False):
        images, targets = [], []
        for row in records:
            path = safe_path(args.root, row["relative_path"])
            if digest(path) != row["sha256"]:
                raise ValueError("Dataset content changed")
            with Image.open(path) as opened:
                image = pil_to_tensor(opened.convert("RGB")).float() / 255
            height, width = image.shape[-2:]
            boxes = torch.tensor(row["boxes"], dtype=torch.float32).reshape(-1, 4)
            boxes *= torch.tensor([width, height, width, height])
            if augment and torch.rand(()).item() < config["horizontal_flip_probability"]:
                image = image.flip(-1)
                boxes[:, [0, 2]] = width - boxes[:, [2, 0]]
            if augment:
                amount = config["brightness_jitter"]
                factor = 1 + (torch.rand(()).item() * 2 - 1) * amount
                image = (image * factor).clamp(0, 1)
            images.append(image.cuda())
            targets.append(
                {
                    "boxes": boxes.cuda(),
                    "labels": torch.full((len(boxes),), 77, dtype=torch.int64, device="cuda"),
                }
            )
        return images, targets

    bindings = {
        "source_provenance": source_binding,
        "config": canonical_hash(config),
        "dataset": digest(args.dataset),
        "framework": torch.__version__,
        "pretrained": args.weights_sha256,
    }
    if authorization is not None:
        bindings["execution_budget"] = canonical_hash(authorization)
    progress = {
        "steps": 0,
        "epoch": 0,
        "offset": 0,
        "order": [],
        "history": [],
        "validation": [],
        "best_ap50": -1.0,
        "bad_epochs": 0,
        "budget_start_wall": run_start_wall,
    }
    if args.resume:
        restored = load(args.run, bindings=bindings)
        model.load_state_dict(restored["model"])
        optimizer.load_state_dict(restored["optimizer"])
        scheduler.load_state_dict(restored["scheduler"])
        progress = restored["progress"]
        torch.set_rng_state(restored["rng_cpu"])
        torch.cuda.set_rng_state_all(restored["rng_cuda"])
    spent = time.time() - progress["budget_start_wall"]
    if spent < 0 or spent >= config["max_wall_seconds"] or progress["steps"] >= config["max_steps"]:
        raise ValueError("Original pilot budget exhausted or clock moved backwards")
    started = time.monotonic()

    def elapsed():
        return spent + time.monotonic() - started

    def expired():
        return elapsed() >= config["max_wall_seconds"] or progress["steps"] >= config["max_steps"]

    def checkpoint():
        return save(
            args.run,
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "progress": progress,
                "rng_cpu": torch.get_rng_state(),
                "rng_cuda": torch.cuda.get_rng_state_all(),
            },
            bindings=bindings,
        )

    def validate():
        model.eval()
        samples = []
        latencies = []
        with torch.inference_mode():
            for row in validation:
                if elapsed() >= config["max_wall_seconds"]:
                    return None  # Never report partial validation as a complete score.
                images, targets = batch([row])
                torch.cuda.synchronize()
                tick = time.perf_counter()
                prediction = model(images)[0]
                torch.cuda.synchronize()
                latencies.append(time.perf_counter() - tick)
                keep = prediction["labels"] == 77
                boxes = prediction["boxes"][keep].cpu().tolist()
                scores = prediction["scores"][keep].cpu().tolist()
                samples.append(
                    {
                        "id": row["id"],
                        "boxes": targets[0]["boxes"].cpu().tolist(),
                        "predictions": [
                            {"box": box, "score": score}
                            for box, score in zip(boxes, scores, strict=True)
                        ],
                    }
                )
        result = evaluate(
            samples,
            score_threshold=config["score_threshold"],
            iou_threshold=config["iou_threshold"],
        )
        result.update(
            {"epoch": progress["epoch"], "latency_seconds_mean": sum(latencies) / len(latencies)}
        )
        (args.run / f"validation-epoch-{progress['epoch']}.json").write_text(
            json.dumps({"metrics": result, "samples": samples}, indent=2), encoding="utf-8"
        )
        return result

    reason = "EPOCH_LIMIT"
    checkpoint()
    try:
        while progress["epoch"] < config["epochs"]:
            if not progress["order"]:
                progress["order"] = torch.randperm(len(training)).tolist()
            order = progress["order"]
            model.train()
            while progress["offset"] < len(order):
                if expired():
                    reason = "APPROVED_BUDGET_REACHED"
                    break
                begin = progress["offset"]
                end = min(
                    begin + config["batch_size"] * config["gradient_accumulation"], len(order)
                )
                groups = [
                    order[i : min(i + config["batch_size"], end)]
                    for i in range(begin, end, config["batch_size"])
                ]
                groups = [group for group in groups if len(group) >= 2]
                if not groups:
                    progress["offset"] = end
                    break
                optimizer.zero_grad(set_to_none=True)
                total_loss = 0.0
                for indices in groups:
                    images, targets = batch([training[i] for i in indices], augment=True)
                    loss = sum(model(images, targets).values())
                    if not math.isfinite(loss.item()):
                        raise RuntimeError("Nonfinite training loss")
                    (loss / len(groups)).backward()
                    total_loss += loss.item() / len(groups)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 10, error_if_nonfinite=True)
                optimizer.step()
                scheduler.step()
                progress["offset"] = end
                progress["steps"] += 1
                entry = {
                    "epoch": progress["epoch"],
                    "step": progress["steps"],
                    "loss": total_loss,
                    "elapsed_seconds": elapsed(),
                }
                progress["history"].append(entry)
                print(json.dumps(entry), flush=True)
                if progress["steps"] % config["checkpoint_every_steps"] == 0:
                    checkpoint()
            if reason == "APPROVED_BUDGET_REACHED":
                break
            result = validate()
            if result is None:
                reason = "VALIDATION_BUDGET_REACHED"
                break
            progress["validation"].append(result)
            if result["ap50"] is not None and result["ap50"] > progress["best_ap50"]:
                progress["best_ap50"] = result["ap50"]
                progress["bad_epochs"] = 0
                save_file(
                    {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()},
                    str(args.run / "best.pending.safetensors"),
                )
                os.replace(args.run / "best.pending.safetensors", args.run / "best.safetensors")
            else:
                progress["bad_epochs"] += 1
            progress["epoch"] += 1
            progress["offset"] = 0
            progress["order"] = []
            checkpoint()
            if progress["bad_epochs"] >= config["early_stopping_patience"]:
                reason = "EARLY_STOPPING"
                break
    except (RuntimeError, ValueError) as exc:
        reason = "FAILED_" + type(exc).__name__
        (args.run / "failure.txt").write_text(str(exc), encoding="utf-8")
        # Recover from the last complete optimizer-boundary checkpoint, not partial gradients.
    else:
        checkpoint()
    report = {
        "run_status": "FAILED" if reason.startswith("FAILED") else "COMPLETED",
        "state": "EXPERIMENTAL" if progress["steps"] else "NOT_TRAINED",
        "stop_reason": reason,
        "elapsed_seconds": elapsed(),
        "peak_gpu_bytes": torch.cuda.max_memory_allocated(),
        "progress": progress,
        "bindings": bindings,
        "independent_evaluation": "NOT_RUN",
        "model_acceptance": "NOT_EVALUATED",
        "resume_supported": True,
        "resume_deadline_unix": progress["budget_start_wall"] + config["max_wall_seconds"],
    }
    (args.run / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if reason.startswith("FAILED"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
