"""Construct the pinned detector with an explicit, reproducible anchor profile."""

DEFAULT_ANCHOR_SCALES = (0.2, 0.35, 0.5, 0.65, 0.8, 0.95, 1.0)
SMALL_FIRST_ANCHOR_SCALES = (0.05, 0.35, 0.5, 0.65, 0.8, 0.95, 1.0)


def validate_profile(config):
    if config.get("architecture") != "ssdlite320_mobilenet_v3_large":
        raise ValueError("Unsupported detector architecture")
    profile = config.get("anchor_profile", "torchvision_default")
    if not isinstance(profile, str) or profile not in (
        "torchvision_default",
        "small_first_v1",
    ):
        raise ValueError("Unsupported anchor profile")
    if profile == "small_first_v1" and config["image_size"] != 320:
        raise ValueError("Small-first anchor experiment is scoped to 320px")
    return profile


def build_detector(config):
    from torchvision.models.detection import ssdlite320_mobilenet_v3_large
    from torchvision.models.detection.anchor_utils import DefaultBoxGenerator

    profile = validate_profile(config)
    # No automatic backbone or detector checkpoint download.
    model = ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=91)
    if tuple(model.anchor_generator.scales) != DEFAULT_ANCHOR_SCALES:
        raise ValueError("Installed default anchor scales differ from the pinned experiment")
    if profile == "small_first_v1":
        generator = DefaultBoxGenerator(
            model.anchor_generator.aspect_ratios,
            scales=list(SMALL_FIRST_ANCHOR_SCALES),
        )
        if (
            generator.num_anchors_per_location()
            != model.anchor_generator.num_anchors_per_location()
        ):
            raise ValueError("Anchor profile changes the pretrained head dimensions")
        model.anchor_generator = generator
    model.transform.fixed_size = (config["image_size"], config["image_size"])
    return model
