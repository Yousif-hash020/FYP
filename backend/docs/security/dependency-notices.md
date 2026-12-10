# Development dependency and container notices

This inventory is an engineering license review, not an institutional legal approval or certification. No model weights or datasets have been downloaded. Final redistribution, institutional deployment and corresponding-source obligations require university review.

`python scripts/tasks.py test-security` writes exact installed Python and locked JavaScript versions and license metadata to `artifacts/test-results/license-inventory.json`. Missing metadata is not evidence of a permissive license. The project itself is private development code and has no public-distribution license grant.

The only third-party missing lock metadata, `xmlhttprequest-ssl@2.1.2`, was inspected in its installed `LICENSE`: it contains the MIT grant. The other missing Python entry is this project's own unpublished API package.

## Reviewed components

- FastAPI, Starlette, HTTPX, PyJWT, Redis Python client, Pydantic, Uvicorn: permissive open-source code licenses (MIT/BSD family). Cryptography has Apache-2.0/BSD licensing. Runtime dependency versions are pinned in `apps/api/uv.lock`.
- SQLAlchemy 2.1.4, Alembic 1.20.0, asyncpg 0.32.0, Greenlet and Mako: MIT/BSD-family licenses; exact transitive versions are locked and included in the inventory. openapi-typescript 7.13.0 is MIT; generated contracts are checked for drift and are not a separate authorization authority.
- React, React Router, Axios, Vite, Tailwind, Framer Motion, Recharts and the frontend development tools: permissive MIT/BSD/ISC-family code; resolved versions and transitive metadata are recorded in `apps/web/package-lock.json`. Original frontend provenance remains separately documented.
- Python: PSF; Alpine/musl and OS packages: component-specific notices retained in their images; nginx: BSD-2-Clause.
- Frontend builds use digest-pinned Node 24.21.0 on patched Alpine; the builder is scanned separately from the nginx runtime. The Windows developer's installed Node 24.12.0 is tested for compatibility but is not the shipped runtime. CI uses Node 24.21.0.
- The builder uses npm 12.2.0 with checksum-pinned, unmodified MIT-licensed patches to its bundled `http-cache-semantics@4.3.0`, `brace-expansion@5.0.11` and `undici@6.28.1`. Each archive's SHA-256 is pinned in the Dockerfile and was independently checked against the npm registry SHA-512 integrity metadata. Application dependencies and their lockfile are unchanged by these tooling patches. npm install/build and image scanning must pass after any tooling update.
- Keycloak: Apache-2.0. Temurin/OpenJDK runtime: GPL-2.0 with Classpath Exception and component notices. The development image upgrades Microsoft's JDBC driver to stable `13.6.0.jre11` (MIT), pinned to SHA-256 `4c566e4022c4dcf1489aeb639fe49a0f6ffae3d796fdc2f56b5b8882d4c3bf5a`. Its distribution classpath filename is retained; the actual unmodified artifact manifest identifies version 13.6.0. SQL Server integration is not supported or tested by this project.
- PostgreSQL: PostgreSQL license. Its development image runs as the packaged postgres account and removes the unused root-only gosu binary; it does not modify the database engine or disable scanners.
- RabbitMQ: MPL-2.0 and Erlang runtime component notices.
- Redis 8: choose the available AGPLv3 license, not SSPL/RSAL. Do not claim these alternative licenses are interchangeable. Any network-service/source obligations and redistribution notices must be reviewed before university deployment.
- Trivy 0.75.0: Apache-2.0; checksum-verified portable tool, no paid scanner API. Docker Scout was also used diagnostically; Trivy is the reproducible mandatory image/IaC gate.

## Security repairs and provenance

Sprint 07 verified additions: livekit-client 2.22.4 and livekit-protocol 1.1.27
are Apache-2.0. The SDK adaptation preserves upstream licensing and validates its
exact original source SHA-256 before removing only two query-credential writes;
there is no altered upstream-license or general WebSocket override. Protobuf
7.36.2 and its generated type stubs are BSD-3-Clause-family metadata in the locked
inventory. LiveKit v1.13.9 SFU is built from checksum-verified Apache-2.0 source
with Go 1.26.9 and x/net v0.60.0 security updates (Go components use BSD-family
notices). Runtime retains upstream LICENSE/NOTICE plus exact generated go.mod/sum.
Runtime and builder scans passed separate mandatory gates at `039aae1`; see
`docs/progress/evidence/SPRINT_07.json` for exact image/report hashes.
These are code dependencies, not downloaded AI models. Container notices and full
release Go-transitive SBOM/redistribution obligations remain release review work.

Sprint 05 preserves Bebas Neue, DM Sans, Inter, Orbitron and Space Grotesk while
self-hosting their existing weights through exact `@fontsource/*@5.3.0` packages.
Registry metadata and each installed LICENSE identify OFL-1.1. Font source notices
remain in packages and are included in the release notice inventory; institutional
redistribution review remains pending. See [Fontsource installation documentation](https://fontsource.org/docs/getting-started/install)
and [upstream licensing guidance](https://github.com/fontsource/fontsource/blob/main/README.md).
There are no runtime Google Fonts/CDN stylesheet requests. These are font assets,
not AI models; no model artifacts were downloaded.

No CVE ignore rules, severity downgrades or risk acceptances were used. Vulnerable OS packages were patched or unused components removed. The JDBC update resolves a scanner version-normalization disagreement without altering JAR contents or hiding a result. Raw historical reports remain local diagnostic evidence; final reports must reference the rebuilt image IDs.

Vendor references: [Microsoft driver release notes](https://learn.microsoft.com/en-us/sql/connect/jdbc/release-notes-for-the-jdbc-driver), [Microsoft JDBC source/license](https://github.com/microsoft/mssql-jdbc), [Redis licensing](https://redis.io/legal/licenses/), [Keycloak container documentation](https://www.keycloak.org/server/containers).
