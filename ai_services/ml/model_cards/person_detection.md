# Person and multiple-person detection

Status: **ANNOTATION_METADATA_RECONCILED; NOT TRAINED OR ACCEPTED**, 2026-10-24.

Intended output: person boxes and reviewed single/multiple/no-person observations.
Detection does not establish identity or misconduct. No task-specific training,
image inference, independent evaluation, export or integration has occurred.

Current candidates: 192 publisher-train (128 MIAP positives / 64 verified-absence
candidates) and 64 publisher-validation (48 MIAP positives / 16 verified-absence
candidates). All 256 IDs and author proxies are distinct across splits and exclude
reserved phone IDs/authors. Verified subject/session separation remains unknown.

The separately approved MIAP train CSV downloaded 37,065,903 bytes within 40 MiB,
with pinned ETag and publisher MD5/SHA256 evidence. It contains 373,386 rows over
70,000 training images. Only 13 of 128 provisional positives were covered; 8 had changed
box counts. The revised plan retains 77 original IDs, including 64 absence cases;
all 192 original candidate outcomes remain in the ledger. The validation plan
is unchanged. Demographic attributes are not used as model data or labels.

The 256-case image-review metadata is frozen. No image pixels have been downloaded
or opened. Per-image rights, visual annotation review and image duplicate audits
are pending. No accepted person-count ground truth or detector quality metrics
exist. Independent representative webcam-video evaluation remains missing.

Five focused checks pass for the new reconciliation and authorization behavior;
these are engineering checks, not model quality evidence. No identity embeddings,
demographic classifier or student capture is introduced. The original COCO
detector is only a possible baseline and has not been evaluated for this task.

[Preparation](../../docs/ml/PERSON_DATA_PREPARATION.md),
[training reconciliation](../reports/person-train-reconciliation-20261024.json),
[completed metadata acquisition](../../docs/ml/PERSON_MIAP_ANNOTATION_FETCH.md).

## Prepared acquisition step

The 256-source HEAD preflight measured 79.12 MiB of image bodies. A 128 MiB transfer /
512 MiB disk proposal and approval-gated fetcher are prepared; no image bodies
downloaded. Five focused engineering checks pass. Publisher CC BY 2.0 attribution
claims are bound; original-source license verification remains unknown. This
prepared acquisition does not change model training or acceptance status.
[Acquisition plan](../../docs/ml/PERSON_IMAGE_ACQUISITION.md).


## Integration evidence update - 2026-10-28

256 approved Open Images development candidates acquired; 72 visually quarantined,
184 provisional. Per-source rights/exhaustive labels remain unresolved; no training
admission. Existing original COCO SSDLite weights (a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2)
ran on local GPU and CPU using person class 1. Twelve-frame functional warm rates
were 16.25 FPS GPU and 13.13 FPS CPU; no representative throughput or independent
accuracy is established. No person model training, acceptance or integration
enablement. Experimental gate now independently measured F1 >=0.80; final target
remains >=0.90 P/R/F1. Evidence under docs/ai/PERSON_DETECTION_RESULTS.md.
