# 6DRepNet300WLP/AFLW2000 deploy

Current evidence and limitations:

```json
{
  "model": "6DRepNet300WLP/AFLW2000 deploy",
  "samples": 276,
  "metric": "macroF1 over supported nominal directions, neutral references excluded",
  "value": 0.7759884125558404,
  "interval": [
    0.6753996983408748,
    0.964679089026915
  ],
  "status": "BELOW_THRESHOLD",
  "missing_ground_truth_classes": [
    "TILTED",
    "UNKNOWN"
  ],
  "functional_status": "FUNCTIONAL_ONLY",
  "application_enabled": false,
  "production_accepted": false
}
```

Exact checkpoint/device/throughput records: [artifact inventory](artifacts.json), [v2 provenance](../reports/independent-v2/MODEL_PROVENANCE.md), [performance](../reports/independent-v2/GPU_PERFORMANCE.md). No model, dataset or biometric-processing rights are implied by functional execution.
