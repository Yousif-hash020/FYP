# System context — architecture version 3.0

NeuroProctor Enterprise uses a React web client, a FastAPI modular core, and separately deployable media, recording, inference, temporal-processing, delivery, and session-intelligence workers. Sprint 01 creates only the web preservation boundary and API foundation; later domains must integrate through versioned contracts rather than each other's persistence internals.

```text
University users -> HTTPS gateway -> React web + FastAPI modular core
                                      | Postgres (transactional records)
                                      | Redis (ephemeral state/rate limits)
                                      | RabbitMQ (durable jobs/outbox delivery)
                                      | Private S3-compatible evidence storage
Student media -> LiveKit SFU/TURN -> authorized invigilator / recorder / AI sampler
Approved model bundles -> quarantined registry -> private inference adapters
```

Trust boundaries:

1. Browsers are untrusted and never establish institution, role, assignment, resource ownership, recording key, room grant, or trusted observation.
2. The public API validates an IdP-backed session and authorizes every object action; Sprint 01 has no protected business actions.
3. Infrastructure dependencies are private in deployment. Development port mappings bind only to loopback.
4. Media is encrypted in transit but readable by authorized SFU, recording, and inference services; this is not server-blind end-to-end encryption.
5. Model artifacts and media are untrusted inputs. Models cannot create human decisions or obtain general database mutation privileges.

The 16 GB/no-GPU development laptop runs only the profiles needed for the current check. Production capacity and 30-stream operation remain unverified and require university-owned hardware, networking, measurements, and approval.

Current implementation: identity and authorization passed Sprints 02–03. Directory
Sprint 04 passed its full engineering verifier at `4e27c990`. Authorization
owns tenant/principal/role/status/audit anchors; Directory owns minimal profiles,
restricted support preferences and rosters. Their infrastructure adapters share an
explicit authorized transaction port for atomic onboarding and audit, not direct
cross-domain row access. AST boundary tests guard persistence-row imports. Future
exams/attempts must obtain eligibility and scope through typed owning-domain ports.
Profile kind, roster membership and IdP token claims do not grant application roles.
No media, recording, inference or actual model behavior has been implemented yet.

Sprint 05 Exams passed full verification at `47b5a398`: schedules, immutable
policy versions, enrollment/assignment and server publication. Directory provides a
minimal typed eligibility adapter; Authorization owns current role/status checks and
accepts actual nonclosed exam scopes through Exams' resolver. Shared transactions
make narrow scope changes and audits atomic. Exam metadata access needs both current
exact invigilator role and explicit owning-domain assignment. Policy flags do not
start monitoring. Self-hosted original fonts remove runtime font-CDN dependencies.

Sprint 06 Attempts is implemented pending full verification: current enrollment/
profile/role and explicit staff assignment via owning-domain ports, server UTC and
exact-policy acknowledgement, session/device conflict leases, same-attempt recovery,
non-punitive interrupted states and supervised approval. Attempts owns four tables
and append-only workflow history; current rights precede command replay. READY does
not mean verified identity. No media capture, recording, inference or answers yet.

