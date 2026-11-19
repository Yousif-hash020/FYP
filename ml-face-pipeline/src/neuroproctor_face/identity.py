"""Optional offline identity diagnostics. No enrollment lookup or match verdict."""

import cv2
import numpy as np

from neuroproctor_face.detection import checked, validate_rgb

SFACE_SHA = "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"


class SFaceEmbedding:
    """Available only when the exact official local artifact has been acquired."""

    model_id = "opencv-sface-2021dec:" + SFACE_SHA
    device = "cpu"

    def __init__(self, path, detector):
        checked(path, SFACE_SHA, 38696353)
        self.model = cv2.FaceRecognizerSF.create(str(path), "")
        self.detector = detector

    def embedding(self, rgb):
        validate_rgb(rgb)
        faces = self.detector.detect(rgb)
        if len(faces) != 1:
            raise ValueError("Single authorized face required for verification")
        face = faces[0]
        x1, y1, x2, y2 = face["bbox"]
        row = np.array(
            [x1, y1, x2 - x1, y2 - y1, *np.asarray(face["keypoints"]).ravel(), face["confidence"]],
            np.float32,
        )
        image = np.ascontiguousarray(rgb[:, :, ::-1])
        aligned = self.model.alignCrop(image, row)
        if aligned.shape != (112, 112, 3) or aligned.std() < 8:
            raise ValueError("Insufficient verification image quality")
        return self.model.feature(aligned).reshape(-1)


class FaceVerification:
    def __init__(self, backend=None, *, authorize=None):
        self.backend, self.authorize = backend, authorize

    def compare(self, scope, probe, reference_supplier):
        if self.authorize is None or self.authorize(scope) is not True:
            raise PermissionError("Current authorized reference scope required")
        if self.backend is None:
            return {"status": "MODEL_NOT_CONFIGURED", "similarity": None, "decision": None}
        first = second = None
        try:
            # Supplier belongs to enrollment ownership; the caller never supplies
            # a reference identifier from another tenant to this module.
            reference = reference_supplier(scope)
            validate_rgb(reference)
            validate_rgb(probe)
            first = np.array(self.backend.embedding(reference), dtype=float, copy=True).reshape(-1)
            second = np.array(self.backend.embedding(probe), dtype=float, copy=True).reshape(-1)
            if (
                first.size < 8
                or first.shape != second.shape
                or not np.isfinite(first).all()
                or not np.isfinite(second).all()
                or min(np.linalg.norm(first), np.linalg.norm(second)) < 1e-12
            ):
                raise ValueError("Invalid transient embeddings")
            similarity = float(
                np.clip(
                    np.dot(first, second) / (np.linalg.norm(first) * np.linalg.norm(second)), -1, 1
                )
            )
            if self.authorize(scope) is not True:
                raise PermissionError("Reference authority ended during comparison")
            return {
                "status": "UNCERTAIN_UNQUALIFIED_MODEL",
                "similarity": similarity,
                "decision": None,
                "threshold": None,
                "production_accepted": False,
            }
        finally:
            # Clear only our copies, never caller-owned images or vectors.
            for value in (first, second):
                if value is not None:
                    value.fill(0)
