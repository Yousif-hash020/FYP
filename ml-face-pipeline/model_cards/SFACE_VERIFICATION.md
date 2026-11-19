# SFace2021dec + SCRFD640 alignment

Current evidence and limitations:

```json
{
  "model": "SFace2021dec + SCRFD640 alignment",
  "samples": {
    "genuine": 275,
    "impostor": 550,
    "final_identities": 3
  },
  "metric": "cosine accept >= frozen .30482383182376965",
  "FAR": 0.0018181818181818182,
  "FRR": 0.007272727272727273,
  "TAR_end_to_end": 0.9891304347826086,
  "pair_descriptive_interval": [
    0.00032102586905691233,
    0.01022614196690189
  ],
  "point_targets_met": true,
  "status": "SECURITY_REVIEW_REQUIRED",
  "reason": "Correlated pairs, three identities; descriptive upper FAR1.0226% and no population/device/attack evidence",
  "functional_status": "FUNCTIONAL_ONLY",
  "application_enabled": false,
  "production_accepted": false
}
```

Exact checkpoint/device/throughput records: [artifact inventory](artifacts.json), [v2 provenance](../reports/independent-v2/MODEL_PROVENANCE.md), [performance](../reports/independent-v2/GPU_PERFORMANCE.md). No model, dataset or biometric-processing rights are implied by functional execution.
