# Engineering controls matrix

This is a traceability aid, not a certification or legal-compliance claim.

| Baseline | Engineering control | Evidence |
|---|---|---|
| OWASP ASVS 5.0 input/error/logging principles | validated request ID; safe error envelope; no stack traces | `apps/api/tests/test_health.py` |
| OWASP ASVS 5.0 configuration principles | environment settings; production docs disabled; no committed secrets | `apps/api/src/neuroproctor/common/config.py`, `.env.example` |
| OWASP API Security Top 10 | object authorization and tenant denial designated release invariants | `docs/threat-model/baseline.md` |
| OWASP ASVS 5.0 authentication/session controls | OIDC code + PKCE, signed token validation, server-side revocable sessions, secure cookie policy | `apps/api/tests/identity/test_oidc.py`, `test_service.py`, `test_routes.py` |
| OWASP ASVS 5.0 CSRF/redirect controls | exact Origin plus session-bound CSRF; local redirect validation | `apps/api/tests/identity/test_routes.py`, `test_service.py` |
| OWASP API Security Top 10 resource controls | hashed opaque Redis keys, bounded login rate, no client role input | identity store/service and OpenAPI contract tests |
| NIST SP 800-63-4 federation/session principles | federation identifiers, nonce/replay protection, session expiry/revocation; assurance level not claimed | ADR-002 and Sprint 02 evidence |
| NIST AI RMF | observations are uncertain; no automated sanctions or quality claims | `/api/v1/meta`, master contract |

Control identifiers and detailed test references will be added only as the relevant modules exist and can be verified.

