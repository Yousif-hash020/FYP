# Engineering controls matrix

This is a traceability aid, not a certification or legal-compliance claim.

| Baseline | Engineering control | Evidence |
|---|---|---|
| OWASP ASVS 5.0 input/error/logging principles | validated request ID; safe error envelope; no stack traces | `apps/api/tests/test_health.py` |
| OWASP ASVS 5.0 configuration principles | environment settings; production docs disabled; no committed secrets | `apps/api/src/neuroproctor/common/config.py`, `.env.example` |
| OWASP API Security Top 10 | object authorization and tenant denial designated release invariants | `docs/threat-model/baseline.md` |
| NIST SP 800-63-4 series | federation/session implementation deferred to dedicated identity sprint | Sprint 02 plan |
| NIST AI RMF | observations are uncertain; no automated sanctions or quality claims | `/api/v1/meta`, master contract |

Control identifiers and detailed test references will be added only as the relevant modules exist and can be verified.

