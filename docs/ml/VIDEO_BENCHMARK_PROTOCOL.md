# Phone-presence video benchmark workflow

Current state: **engineering scorer implemented; real video not evaluated**.
No eligible licensed, grouped raw-video corpus is present. No new media downloads,
training, capture, model inference or registry integration occurred in this step.
The preferred experimental model remains the expanded weight1 checkpoint.

## Source survey

The metadata-only survey is recorded in
`ml/reports/webcam-source-survey-20261024.json`, including unresolved fields.

| Primary source | Confirmed description | Current decision |
|---|---|---|
| [MSU OEP](https://www.cvlab.cse.msu.edu/project-OEP.html) | University indexed page describes webcam/wearable-camera exam data from24 subjects. Live fetches timed out. | Follow up official access and terms. Raw release, phone labels and grouping not inspected. |
| [Roboflow Online Proctoring System v1](https://universe.roboflow.com/online-exam-cheating-detection-kvdul/online-proctoring-system-x27ou-e7abr/dataset/1) | Publisher lists CC-BY-4.0 and phone/object annotations. Overview/version/description show10,213/25,173/15,489 images. | Development-image lead. Counts may describe different inventories; unique source sessions, original rights and raw video remain unverified. |
| [FPI-Det](https://github.com/KvCgRv/FPI-Det) | Author describes22,879 surveillance-view images and declares MIT for the dataset; license file says Software. | Possible distant-phone development data. Verify original competition/image terms and groups. Not established webcam-video evidence. |
| [Mendeley39xs8th543 v1](https://data.mendeley.com/datasets/39xs8th543/1) | Publisher describes5,500 structured feature records and says raw imagery/video were not retained. | Exclude from visual-model training and raw-video evaluation. |
| [Zenodo18467740](https://zenodo.org/records/18467740) | Listed files are6 output images and2 CSVs. | Exclude from raw-video acceptance corpus. |
| [Proctor Net article](https://www.sciencedirect.com/science/article/pii/S0263224122014622) | Original article describes a custom Proctor Dataset. | Literature lead; public raw release, licensing and phone annotations not verified. |

These are source descriptions, not claims that a dataset passed admission. No
remote model APIs were invoked, credentials requested, source owners contacted,
archives downloaded or public media uploaded. Audio-related material is excluded
from the ML workstream. The source survey is not a blanket claim that no suitable
dataset exists.

## Executable saved-prediction scorer

`ml/phone_training/video_benchmark.py` scores uniformly sampled, explicitly mapped
mobile-phone predictions. It does not decode video, verify media bytes, run a
model, capture a webcam, write incidents or grant independent acceptance. Real
video needs rights evidence fields; those declarations do not themselves verify
source permissions. Source/media/annotation verification remains a prerequisite
for an independent benchmark.

The frozen engineering policy is
`ml/configs/phone-video-benchmark-policy-v1.json`:

- Frame grid every500ms, beginning at0, strictly before clip end.
- Phone score threshold0.5; frame box IoU0.5.
- Two consecutive phone-positive frames confirm an event. Frame observations
  cover half-open500ms cells; the last cell is clipped to video end.
- An event records estimated start, end and causal confirmation time. Gaps split
  events; isolated positive frames do not meet the two-frame persistence rule.
- Chronological alerts match one unmatched ground-truth phone interval using
  maximum temporal IoU, requiring0.5. Extra fragments are false-positive events.
- False alerts per exam hour use all scored clip duration, including clips with
  no phone. Phone-absent duration is also reported. Missing predictions and
  inference failures cannot become true negatives.
- Matched alert offsets are signed confirmation time minus annotated onset;
  early alerts remain visible. This is not decode/inference/end-to-end latency.

Frame scores and event scores are separate. A single phone prediction can produce
a false-positive frame without producing a persistent event. The benchmark scores
phone presence observations, not cheating or student intent. Temporal parameters
are research policy and have not been integrated with the application's incident
policy. Changes require a new policy revision, not tuning on held-out footage.

The input manifest uses `schema_version: "1"`, `label: "mobile_phone"`,
`media_kind: "real_video" | "synthetic"`, a `videos` list and `excluded_groups`.
Each video supplies:

- Unique `id`, `subject_id`, `session_id`, `source_group_id`, `video_sha256`.
- `split: "development" | "holdout"`, integer `duration_ms`, rights status/hash
  for real footage, ordered `frames` with integer `timestamp_ms` and normalized
  phone `boxes`, and ordered non-overlapping `phone_events_ms` intervals.

Predictions supply the same label, canonical manifest/policy SHA256 bindings,
checkpoint SHA256, and one `status: "OK"` result for every video. Each frame has
the exact expected timestamp and zero or more normalized `box` / finite `score`
predictions. Failed inference is an error, not an empty prediction list.

Development and holdout must be scored separately. Reject duplicate video
content, groups already present in `excluded_groups`, missing/unknown group IDs,
frame/event label contradictions, irregular timestamps, changed bindings and
invalid boxes/scores. Exclusions must include previously used training and
development groups. Metadata alone does not prove subject/session disjointness.

JSON input files are capped at16MiB each,256videos and50,000frames total, with at
most50 phone boxes/predictions per frame. These are CPU scorer input limits,
not approval to download media or launch inference. Existing training budgets
remain consumed. The original eight image-test records remain sealed.

## Actual readiness execution

The repository contains an explicit empty real-video scaffold, not fake footage:
`ml/configs/phone-video-corpus-v1.json` and
`ml/configs/phone-video-predictions-v1.json`. The latter declares
`NOT_RUN_NO_VIDEO_CORPUS`; it contains no model predictions. The checkpoint binding
was checked against the actual retained experimental artifact.

Executed:

```powershell
$env:PYTHONPATH = 'ml'
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -m phone_training.video_benchmark `
  --manifest ml/configs/phone-video-corpus-v1.json `
  --predictions ml/configs/phone-video-predictions-v1.json `
  --policy ml/configs/phone-video-benchmark-policy-v1.json `
  --output ml/reports/phone-video-readiness-20261024.json
```

Result: `NOT_EVALUATED`, reason `NO_VIDEO_CORPUS`; frame/event metrics are null.
Outputs cannot mark a model accepted. Preserve this evidence and create new input
and output revisions when eligible footage and real predictions are available.

Five focused synthetic checks pass in0.12seconds: frame/event counting with
negative exposure; missing/failed/mismatched prediction rejection; grouping,
rights and contradictory-label rejection; empty corpus handling; and fragmented
alerts not matching the same truth event twice. Test fixtures are engineering
evidence only. XML: `artifacts/test-results/ml-video-scorer-final-20261024.xml`.

## Remaining steps before independent evaluation

1. Verify a source's exact raw-video release, license/use scope, participant rights,
   group mapping, archive sizes and phone-box/event annotation semantics.
2. Prepare a concrete bounded acquisition/inference budget if needed. No current
   approval covers a new archive, recording session or additional training run.
3. Audit hashes/duplicates and split whole subjects, sessions and original videos;
   never split adjacent frames or augmentations across development and holdout.
4. Review labels independently of model outputs. Include smaller phones absent
   from current validation, held/desk/occluded phones, normal writing/reading,
   cups/books/papers/wallets/calculators, lighting, blur and compression.
5. Freeze independent acceptance gates before holdout predictions. Retain>=90%
   applicable image/frame accuracy and box/event precision/recall/F1 targets;
   preregister false-alert, exposure, latency and coverage requirements. Sampling
   rate is not throughput. This scorer has no independent acceptance gate engine.
6. Verify local media bytes, decode with timestamp preservation, produce real
   bounded inference outputs and separately benchmark decoder/runtime latency.
7. Score the frozen outputs and inspect failures. Synthetic or still-image results
   cannot fill missing real-video measurements. Package/integrate only after
   independent acceptance and agreed shared-interface ownership.

No frontend, shared backend, schema, deployment or Git write change is required
for the scorer. Antigravity continues to own those areas.
