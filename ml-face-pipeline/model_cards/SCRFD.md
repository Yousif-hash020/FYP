# SCRFD10G v0.7

Current evidence and limitations:

```json
{
  "model": "SCRFD10G v0.7",
  "samples": 196,
  "faces": 1667,
  "metric": "microF1@IoU.5, all valid publisher boxes",
  "value": 0.8229198415117343,
  "interval": [
    0.7768150380972068,
    0.8689352331990654
  ],
  "status": "EVALUATION_INCOMPLETE",
  "point_target_met": true,
  "reason": "Predeclared lower95 F1>=.80 gate missed; NC research weights, WIDER not exam-domain qualification",
  "functional_status": "FUNCTIONAL_ONLY",
  "application_enabled": false,
  "production_accepted": false
}
```

Exact checkpoint/device/throughput records: [artifact inventory](artifacts.json), [v2 provenance](../reports/independent-v2/MODEL_PROVENANCE.md), [performance](../reports/independent-v2/GPU_PERFORMANCE.md). No model, dataset or biometric-processing rights are implied by functional execution.
