# Identity development runbook

This runbook is for synthetic local development only. Do not enter a real university identity, email address, password, or other personal data.

## Start and verify

```powershell
python scripts/generate_dev_env.py
docker compose --env-file .env -f infrastructure/compose/compose.yml --profile infra --profile identity --profile app up --build -d --wait --wait-timeout 300 redis keycloak api web
```

Open `http://localhost:8081` and sign in to the Keycloak administration console with the disposable values stored in the ignored `.env`. In the `neuroproctor` realm, create a synthetic user with a reserved `.invalid` email and assign a disposable password. No users or passwords are committed in the realm import.

Open `http://localhost:5173/login`, select **Continue with University SSO**, and authenticate as that synthetic user. The browser must contain only the opaque `np_session` HttpOnly cookie; it must not expose an ID/access token in storage or a URL.

Automated discovery, real desktop/mobile PKCE browser flow, ephemeral synthetic fixture cleanup, Redis concurrency contracts and bounded denial-path load:

```powershell
python scripts/tasks.py smoke
python scripts/tasks.py test-images
```

## Rotation and revocation

- Keycloak signing-key rotation is accepted through bounded JWKS caching and one refresh on an unknown key ID.
- Logout deletes the Redis session and cookie after Origin and CSRF validation.
- A trusted future directory/deprovisioning consumer calls the identity module's subject-revocation interface; no public route can revoke arbitrary subjects.
- Deactivation also blocks future sessions using a non-expiring Redis deny marker. This development store is not a durable university directory: durable status checks and trusted deprovisioning wiring remain later gates. Never treat Redis restart as reactivation authority.
- Restarting or flushing the disposable Redis instance revokes every local browser session.

## Rollback

Stop the stack with the same profiles and `down`. Revert the Sprint 02 checkpoint to remove identity routes. Redis contains only ephemeral session/transaction records, so there is no database downgrade or backup/restore step. Do not reuse the local Keycloak bootstrap password elsewhere.

## Production handoff gates

University deployment requires authorized IdP metadata and client registration, HTTPS certificates, approved redirect/logout URIs, secret delivery outside Git, deactivation-event integration, privacy/security review, and staging federation/availability testing. Development-mode Keycloak and the backchannel rewrite are prohibited in deployed environments.

## Security scanner setup

The required image/IaC gate uses Trivy 0.75.0. Install the official portable release and verify the published checksum, then put `trivy` on PATH or under `artifacts/tools/trivy/bin/`. Windows archive SHA-256: `4e43bd71a30f51aee39525f60f2b47043af77eb8df8fe082aae4372b69c6660f`; Linux x64 tar archive: `c6e65abddb348e25f10549df887045629cf28cc72453cd1c63acb717316b3f3f`. CI verifies this checksum before installation. Scanner databases require free public downloads; no paid service is used. See `docs/security/dependency-notices.md` for runtime changes and license scope.

