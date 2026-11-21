import os, sys, cv2, json, sqlite3
import numpy as np
from pathlib import Path
from uuid import UUID

FYP_ROOT = Path(r"C:\Users\Hamza\Desktop\FYP")
sys.path.insert(0, str(FYP_ROOT / "apps" / "api" / "src"))
sys.path.insert(0, str(FYP_ROOT))

from ai.face_detection import FaceDetector
from ai.face_recognition import FaceVerificationEngine, align_face_112

models_dir = FYP_ROOT / "models"
detector = FaceDetector(str(models_dir / "face_detection" / "det_10g.onnx"))
verifier = FaceVerificationEngine(str(models_dir / "face_verification" / "w600k_r50.onnx"))

def get_embedding(img_path):
    img = cv2.imread(str(img_path))
    if img is None:
        return None
    dets = detector.detect(img)
    if not dets:
        return None
    det = dets[0]
    aligned = align_face_112(img, det.landmarks)
    emb = verifier.extract_embedding(aligned, input_color_format="BGR")
    return emb

p04_dir = FYP_ROOT / "ml-face-pipeline" / ".local" / "independent-v1" / "pointing04"
subjects = ["person01", "person02", "person03", "person04"]

ref_embs = {}
probe_embs = {}

for s in subjects:
    ref_f = p04_dir / f"{s}246+0+0.jpg"
    if ref_f.exists():
        emb = get_embedding(ref_f)
        if emb is not None:
            ref_embs[s] = emb

    # Probes with pose variations
    for variant in [f"{s}233-15+0.jpg", f"{s}247+0+15.jpg", f"{s}245+0-15.jpg", f"{s}220-30+0.jpg"]:
        p_path = p04_dir / variant
        if p_path.exists():
            emb = get_embedding(p_path)
            if emb is not None:
                probe_embs.setdefault(s, []).append((variant, emb))

print(f"Loaded {len(ref_embs)} reference identities and {sum(len(v) for v in probe_embs.values())} probe images.")

# Compute genuine (same-person) similarities
genuine_scores = []
for s, p_list in probe_embs.items():
    if s in ref_embs:
        r_emb = ref_embs[s]
        for name, p_emb in p_list:
            sim = float(np.dot(p_emb, r_emb))
            genuine_scores.append(sim)

# Compute impostor (different-person) similarities
impostor_scores = []
for s_probe, p_list in probe_embs.items():
    for s_ref, r_emb in ref_embs.items():
        if s_probe != s_ref:
            for name, p_emb in p_list:
                sim = float(np.dot(p_emb, r_emb))
                impostor_scores.append(sim)

genuine_arr = np.array(genuine_scores)
impostor_arr = np.array(impostor_scores)

print("\n" + "=" * 80)
print(" ARCFACE COSINE SIMILARITY EVALUATION (Labelled Benchmark Pairs)")
print("=" * 80)
print(f"Genuine Pairs:  {len(genuine_arr)} | Min: {genuine_arr.min():.3f}, Mean: {genuine_arr.mean():.3f}, Max: {genuine_arr.max():.3f}, Median: {np.median(genuine_arr):.3f}")
print(f"Impostor Pairs: {len(impostor_arr)} | Min: {impostor_arr.min():.3f}, Mean: {impostor_arr.mean():.3f}, Max: {impostor_arr.max():.3f}, Median: {np.median(impostor_arr):.3f}")

prod_thresh = 0.35
mismatch_thresh = 0.25

false_accepts = np.sum(impostor_arr >= prod_thresh)
false_rejects = np.sum(genuine_arr < prod_thresh)
far = false_accepts / len(impostor_arr) if len(impostor_arr) > 0 else 0.0
frr = false_rejects / len(genuine_arr) if len(genuine_arr) > 0 else 0.0

print(f"\nProduction Threshold Evaluation (PROD_THRESHOLD = {prod_thresh}):")
print(f"  - False Accept Rate (FAR): {far:.4f} ({false_accepts}/{len(impostor_arr)})")
print(f"  - False Reject Rate (FRR): {frr:.4f} ({false_rejects}/{len(genuine_arr)})")
print(f"  - True Accept Rate (TAR):  {1.0 - frr:.4f}")

impostor_mismatch_catches = np.sum(impostor_arr < mismatch_thresh)
print(f"\nMismatch Threshold Evaluation (MISMATCH_THRESHOLD = {mismatch_thresh}):")
print(f"  - Impostors Confirmed Mismatch (< {mismatch_thresh}): {impostor_mismatch_catches}/{len(impostor_arr)} ({impostor_mismatch_catches/len(impostor_arr)*100:.1f}%)")
inconclusive_impostors = np.sum((impostor_arr >= mismatch_thresh) & (impostor_arr < prod_thresh))
print(f"  - Impostors Inconclusive / Pending Review ({mismatch_thresh} <= sim < {prod_thresh}): {inconclusive_impostors}/{len(impostor_arr)} ({inconclusive_impostors/len(impostor_arr)*100:.1f}%)")

# Verify existing database template integrity
db_path = FYP_ROOT / "artifacts" / "neuroproctor_persistent.db"
conn = sqlite3.connect(str(db_path))
c = conn.cursor()
c.execute("SELECT student_number, full_name, biometric_enrolled, face_encoding FROM demo_students WHERE face_encoding IS NOT NULL")
rows = c.fetchall()
conn.close()

print(f"\nExisting Enrolled Students with Templates in DB: {len(rows)}")
for sn, name, bio, enc in rows:
    vec = json.loads(enc)
    norm = np.linalg.norm(vec)
    print(f"  - {sn}: {name} (Enrolled: {bool(bio)}, Dim: {len(vec)}, Norm: {norm:.4f})")
    assert len(vec) == 512, "Must be 512-d ArcFace vector"
    assert np.isclose(norm, 1.0, atol=1e-3), "Must be unit normalized"
print("  [PASS] Existing enrolled student templates remain pristine and validated.")
