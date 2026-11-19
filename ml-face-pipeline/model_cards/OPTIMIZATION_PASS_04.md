# Data-first qualification pass04 - no model promotion

Date: 2026-10-31. **144 tests passed**, including the original 134. Package/runtime v0.3.0 and shared application files are unchanged. No new checkpoint, training, application enablement or Git operation occurred. [Decisions](../reports/optimization-pass-04/qualification-decision.json), [integrity](../reports/optimization-pass-04/integrity.json), [next action](../reports/NEXT_ACTION.md).

## Head: frozen model, no new admissible qualification cohort

The retained profile is SCRFD640/.3 with the existing 6DRepNet checkpoint, margin.15, signs[-1,1,1], yaw20/pitch10/roll20. The previous16-person/400-probe result remains83.10% supported macro-F1, identity95CI68.02-90.83%. It is **not a new measurement this pass**. Its one TILTED example and absent UNKNOWN truth remain insufficient; the five common directions scored79.72%. No new video-stability result is claimed.

Two new source admissions were checked, then stopped:

- [DAD-3DHeads publisher](https://huggingface.co/datasets/t-martyniuk/DAD-3DHeadsDataset/blob/main/README.md): manual institutional-email access approval is required. Its published sample schema does not establish canonical identity/session labels for the required video protocol. No access grant is recorded in the owned checkpoint; no application was submitted or gate bypassed.
- [DD-Pose publisher](https://github.com/herr-biber/dd-pose): registered credentials, qualified academic-user eligibility and direct publisher acquisition are required. These are not established in the checkpoint. Driving-domain footage alone would also not establish representative webcam qualification. No mirror or credential substitution was attempted.

Before any new final data, the [head preregistration](../reports/optimization-pass-04/head-qualification-preregistration.json) froze **100 new canonical identities**, separate development people, six supported directions with **300 separated episodes/class**, three episodes/class/person, both roll signs and two sessions. Each episode lasts at least 3 seconds and has independently measured rotation plus a neutral reference. All calibration/refusal failures stay in denominators. Additional independently adjudicated UNKNOWN captures require at least 30 people. Video checks must report calibration success, false transitions per stable minute, jitter, availability, recovery and latency; unlabeled all-UNKNOWN footage is not a stability success.

Research qualification requires macro-F1>=80%, canonical-identity-bootstrap95 lower>=80% and interval half-width<=5 percentage points, with class/domain admission satisfied. This adds explicit precision protection; no gate was reduced. The100-person floor is not a precision guarantee. A planning-only beta-binomial simulation assuming86% macro performance gives95 sampling half-widths2.03/3.31/4.50 points for identity dependence .05/.20/.40. These are **assumptions, not model measurements or promised confidence**. The conservative bounded independent-person-mean planning proxy is385 people for5point precision; it is not an exact pooled-macro-F1 formula. A wider observed interval stays inconclusive; no sequential sample additions until a gate passes. [Source admission evidence](../reports/optimization-pass-04/head-source-admission.json).

## Face: independent source rejects the development gain

The existing 86.33% development fusion had no matched cost measurement. This pass measured it against the existing 960 control and tested one frozen conditional rule: request1536 detail if the 960 pass has no detection with confidence>=.35 or any such detection has minimum box dimension<32px. Retain the existing 32px scale-switch, NMS.4 and final threshold.35. No final threshold/resize grid was run.

On the same72 development images, conditional F1 was86.44%, small recall189/243=77.78%, with 26detail calls. Existing960 F1 was85.29%, small recall178/243=73.25%. The conditional score is development-only.

| Matched24-image development workload | CUDA FPS | P95 ms | Warm peak Torch MiB | Detail calls |
| --- | ---: | ---: | ---: | ---: |
| Existing960 |22.00|52.21|180.44|0/24|
| Original full scale-switch |6.79|162.32|349.68|24/24|
| Conditional scale-switch |12.19|161.54|349.68|8/24|

Both graphs were resident; warm counters reset after tracing/warmup. These memory values exclude startup and cannot be compared as reductions against earlier startup-inclusive peaks. This is detector-only still-image inference, not the combined pipeline or multicamera capacity. [Matched cost evidence](../reports/optimization-pass-04/face-fusion-matched-runtime.json).

A fixed **240-image,235-photographer/source-group** cohort was selected from official OpenImagesV5 validation annotations before downloading images or running inference. It contains420face boxes, including 44 small faces. Sampling is deterministic, max4 photos/author, positive whole-image human-face annotations, with group-of/depiction flags excluded before inference. The UFDD resized mirror was not admitted: its card defers license terms to a publisher site with a certificate/availability problem, and the original annotation transformation/provenance was not verified. No UFDD images were acquired.

OpenImages metadata and official CVDF image bytes are cached with source URLs, per-image attribution, S3 size/MD5 and SHA256. [Publisher annotation/image terms](https://storage.googleapis.com/openimages/web/factsfigures_v7.html#licenses) are CC BY4.0/declared CC BY2.0; individual current Flickr rights are unverified and no student biometric/deployment consent is inferred. The eight-image geometry review found boxes at visible face locations, while one framed portrait showed that IsDepiction flags are imperfect. No reviewed photo was removed or replaced.

All240 images were admitted after transport repair, with zero exact prior JPEG/PNG or within-cohort pixel duplicates; all 13,233packed LFW images were also checked with zero exact overlap. Cropped/transformed near duplicates, raw other archives, videos, identity overlap and upstream training exposure remain unproven. [Frozen cohort/protocol](../reports/optimization-pass-04/openimages-frozen-protocol.json), [admitted files](../reports/optimization-pass-04/openimages-files-repaired.json), [packed-image audit](../reports/optimization-pass-04/openimages-packed-overlap-audit.json).

| Frozen profile | F1 | Precision / recall | Photographer-cluster95CI | Small recall | CUDA FPS / P95 |
| --- | ---: | --- | --- | --- | --- |
| Existing960 control |**84.43%**|86.32% /82.62%|**80.25-88.21%**|**30/44=68.18%**|22.87 /44.38ms|
| Conditional scale-switch |**84.31%**|86.87% /81.90%|**80.06-88.14%**|**27/44=61.36%**|14.08 /146.71ms|

Bootstrap is2,000 fixed-seed source-group resamples. Conditional detail ran on60/240 images. No inference failure or missing image was dropped. Source timing reuses the same first pass for control/candidate accounting; it excludes file decoding/model load and both graphs are resident. Startup-inclusive peak Torch allocation was1641MiB; sampled evaluation RSS1123MiB and whole-device use2073MiB include different allocations. Full per-image failures, AP50 and size strata are in the [new independent-source final](../reports/optimization-pass-04/face-openimages-final.json).

**Reject the conditional candidate.** It has no independent overall gain, loses3 small true positives, and costs more. The hard switch can discard a correct960 small box when the detail pass fails to replace it. This is a diagnostic of the frozen mechanism, not permission to tune a union rule on this opened cohort. The existing detector was already retained before this control comparison; no new configuration was selected from final scores.

Both profiles meet this explicitly scoped photographer-cluster numerical screen, with a borderline candidate lower bound. This **does not replace** the original WIDER event-bootstrap gate, whose retained lower bound is76.32%<80%. Positive-photo screening, only 44 small faces, imperfect depiction flags and unresolved deployment/identity provenance do not establish NeuroProctor examination qualification. No model is promoted or enabled. The opened240 photos must not be reused for threshold, crop, fusion or checkpoint selection.

## Verification: failure attribution, not a new security pass

Paired development inputs comprise182LFW images/64 identities and104BIWI images/4 identities, disjoint from their previous final people. Same SFace 112px alignment, exactly-one-face gate, std >= 8 and finite/nonzero features are retained. One cached alternative, YuNet640/.7, is compared with SCRFD640/.3; two existing threshold controls are reported without selecting a new threshold. No original final image is reinferred.

| Development cohort / detector | Valid features / images | Other causes | End-to-end TAR at fixed oldLFW threshold |
| --- | --- | --- | ---: |
| LFW64 / SCRFD |130/182|52multiple detections|47.46%|
| LFW64 / YuNet |141/182|41multiple detections|61.02%|
| BIWI4 / SCRFD |78/104|26multiple detections|69.00%|
| BIWI4 / YuNet |75/104|26multiple detections,3no-face|63.00%|

At that same fixed threshold .4567063978872122, LFW FAR/FRR are .0263%/0% for SCRFD and .0223%/1.37% for YuNet; BIWI FAR is0% for both, FRR8%/12.5%. These are development diagnostics, not a new qualification. Identity-bootstrap intervals, pair-descriptive intervals, all attempted-pair denominators and the predeclared .329283 control are in [development attribution](../reports/optimization-pass-04/verification-development-attribution.json). YuNet improves one domain and harms the other, so it is rejected without opening another final.

No missing model/input, alignment runtime/shape error, std 8 quality refusal or invalid embedding was observed in this paired study. This does not prove alignment accuracy. Median internal five-point residual is2.64px on LFW versus5.87px on BIWI for SCRFD; it is a geometric proxy without independent landmark truth. All transient vectors are cleared and none persisted.

The20-tile development review includes real background/border people, duplicate detections on one head (tiles02/10), and an award/statue detection (tile14). Earlier `MULTIPLE_FACES_CORRECTLY_REFUSED` wording described the security policy firing; it did **not** independently establish that every box was a real face. [Review correction](../reports/optimization-pass-04/verification-development-visual-review.json). Independently annotated face/bystander and alignment truth is required before suppressing detections. No authorized-face policy was relaxed.

Retrospective cached-score attribution retains all 127false accepts at the old BIWI threshold;40/29/28 involve reference identities M05/M11/M14. Errors span23directed identity pairings. FAR is2.83/3.67/3.29% in <20/20-40/>40degree pose bins, so severe pose alone does not explain all errors; these are associations, not causal embedding-error proof. [Cached attribution](../reports/optimization-pass-04/verification-final-cached-attribution.json), [pose bins](../reports/optimization-pass-04/verification-cached-pose-attribution.json).

The old BIWI calibration had only 3 available development identities and150 correlated impostor scores. Zero errors give a pair-descriptive Wilson upper95bound above1%, even before identity dependence. Final FAR remains**3.29%**, FRR**2.17%**, end-to-end TAR**78.75%**; its existing identity95intervals are retained. Availability322/400puts the absolute TAR ceiling at**80.5%**, below95% regardless of threshold. Old300-ID LFW availability caps TAR at51.91%; its49.92% measured result remains. Threshold adjustment cannot fix unavailable references. [Feasibility evidence](../reports/optimization-pass-04/verification-security-feasibility.json). Verification stays disabled.

## Gaze, PAD, compatibility and stop conditions

Gaze reuses the existing audited camera geometry and57.29% unqualified diagnostic. No UP/UNKNOWN truth, anatomical iris truth or participant/session screen calibration was supplied; no rejected candidate is retried. PAD weights and research data execute, but this request supplies no approved numerical APCER/BPCER/ACER criteria or broader attack cohort. Conditional scope remains unconfirmed; the prior9-ID print-only/39-unavailable result remains unqualified. [Existing gaze audit](../reports/optimization-pass-03/gaze-strategy-audit.json), [PAD audit](../reports/optimization-pass-03/pad-scope-availability.json).

**144 tests passed in28.13s**, seven expected tracing warnings; all 134 baseline tests retained plus10 targeted positive/negative cases for normalized annotation bounds, conditional detail thresholds, flat aligned inputs and invalid embeddings. [Executed regression](../reports/optimization-pass-04/regression.log). Existing interfaces, authorization, session isolation and cleanup remain unchanged. No wheel rebuild is warranted. Candidate helpers are research scripts, not packaged adapters; detector-only scores do not transfer to the 640px enrollment/head path.

All265previous report files and86 protected shared files are unchanged. Pass cache is267MiB within2GiB; recorded download caps496MiB plus3MiB source probes fit512MiB. Failed stream logs and the first232-image manifest remain preserved; the final run waited for the same8failed objects to be repaired, with no selection changes. Metadata/header/UTF decoding repairs stayed in owned scripts; shared dependencies were not changed. No new weights/training. GPU returned to120MiB/0%, and no unrelated process was stopped. Final source/model/wheel sealing is executed after final writes.

Stop this pass: new head sources are inadmissible; fusion is slower and loses independent small recall; verification substitution lacks consistent benefit; gaze/PAD lack necessary truth/criteria. Next work requires the concrete missing data below, rather than repeated searches or more fitting to any opened final. Antigravity should retain v0.3.0, current consent/authorization/privacy controls and all disabled examination flags. No shared application/RTC/phone/person/tracking/Git changes are requested. Facial observations must never become automatic misconduct decisions.

The retained960 control is an optional research profile. Packaged YuNet/dlib defaults are unchanged; no benchmark configuration automatically configures the shared application.
