# NEUROPROCTOR UNIVERSAL MULTI-LMS ARCHITECTURE
## Production-Grade Integration Specification for Higher Education LMS Ecosystems

**Platform:** NeuroProctor AI Examination Intelligence Platform  
**Target Environments:** Canvas, Moodle, Blackboard Learn, D2L Brightspace, Custom LTI  
**Standard Compliance:** IMS Global / 1EdTech LTI 1.3 Core, LTI Advantage (NRPS, AGS, Deep Linking)  
**Security Standard:** OAuth 2.0 / Asymmetric JWT (RS256) / Non-Email Institutional Identity  
**Reference Implementation:** `FYP/apps/api/src/neuroproctor/modules/lms/`

---

## 1. Executive Summary & Integration Strategy

Modern higher education institutions operate heterogeneous Learning Management Systems (LMS). NeuroProctor implements a decoupled **Universal LMS Abstraction Architecture** that allows university administrators to connect any leading institutional LMS through standards-compliant protocols without altering NeuroProctor core proctoring or AI engines.

```
+-------------------------------------------------------------------------------+
|                       Institutional LMS Environments                          |
|   +----------------+  +----------------+  +----------------+  +-------------+  |
|   |   Canvas LMS   |  |   Moodle WS    |  | Blackboard LRN |  | Brightspace |  |
|   +-------+--------+  +-------+--------+  +-------+--------+  +------+------+  |
+-----------|-------------------|-------------------|------------------|--------+
            |                   |                   |                  |
            v                   v                   v                  v
+-------------------------------------------------------------------------------+
|             NeuroProctor Universal LMS Abstraction Gateway                     |
|  - LTI 1.3 Advantage Launch Handler (OIDC / OAuth 2.0 State Machine)          |
|  - Cryptographic JWKS Keyset Validator (RS256)                                |
|  - Immutable Entity Mapping Engine (SIS ID / Vendor UUID -> Internal UUID)    |
|  - LMS Provider Factory (Canvas, Moodle, Blackboard, Brightspace)              |
+---------------------------------------+---------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|                    NeuroProctor Core Examination Engine                       |
|  - Course & Section Catalog        - Real-Time AI Proctoring Bridge           |
|  - Enrollment & Identity Store     - Evidence-Based 15-Point Report Engine    |
|  - Secure Quiz / Exam Registry     - Bi-directional Grade & Score Passback    |
+-------------------------------------------------------------------------------+
```

---

## 2. Supported LMS Platforms & Communication Protocols

| LMS Platform | Protocol / API Standards | Primary Sync Mechanism | Grade Passback Support | Launch Mechanism |
|---|---|---|---|---|
| **Instructure Canvas** | REST API v1 + LTI 1.3 Advantage | OAuth 2.0 Bearer + Webhooks | Canvas Submissions API + AGS | Dynamic Tool Placement / OIDC |
| **Moodle LMS** | Web Services REST (`wsfunction`) + LTI 1.3 | Token-based REST + Cron sync | `core_grading` + AGS | External Tool Activity |
| **Blackboard Learn** | Learn REST APIs + LTI 1.3 Advantage | 3-Legged OAuth 2.0 / REST | Ultra Gradebook API + AGS | Content Market Placement |
| **D2L Brightspace** | Valence Learning Framework REST + LTI | Valence ID-Key Auth + REST | Brightspace Grades API + AGS | Quicklink / Nav Bar Tool |
| **Custom LTI** | 1EdTech LTI 1.3 Advantage Pure | OIDC 3rd Party Initiation | LTI Assignment & Grade Service | Deep Linking 2.0 Launch |

---

## 3. LTI 1.3 Advantage Core Services Implemented

NeuroProctor complies with the full 1EdTech LTI Advantage suite:

### 3.1 Names and Role Provisioning Services (NRPS 2.0)
- **Problem Solved:** Prevents manual student enrollment or CSV rosters.
- **Workflow:** When an exam is linked to an LMS course, NeuroProctor queries the LMS NRPS endpoint to obtain the active course roster, role mappings (Learner, Instructor, Teaching Assistant), and student statuses in a single atomic sync.
- **Privacy Enforcement:** Roster requests only retrieve anonymized institutional IDs; non-enrolled students are automatically dropped from local candidate lists.

### 3.2 Assignment and Grade Services (AGS 2.0)
- **Problem Solved:** Automated synchronization of exam scores and proctoring completion flags.
- **Workflow:** Once an invigilator finalizes an examination review or the exam timer concludes, NeuroProctor posts:
  1. Scaled Numeric Score (`resultScore`, `resultMaximum`).
  2. Completion Status (`Completed`, `PendingReview`).
  3. Direct deep-link URL to the authorized invigilator report for instructor auditing.

### 3.3 Deep Linking 2.0
- **Problem Solved:** Allows instructors to select NeuroProctor directly from their course content editor when configuring a midterm or final exam.
- **Workflow:** Instructors configure proctoring settings (gaze sensitivity, phone detection, identity verification thresholds) inside an embedded modal; Deep Linking returns an LTI Content Item directly into the LMS module list.

---

## 4. Identity Mapping Strategy (Zero-Email Dependency)

> [!IMPORTANT]
> **The Non-Email Identity Principle:** Student email addresses are mutable, subject to change (e.g., student name change, domain migration), and carry high privacy liability under GDPR/FERPA. NeuroProctor **never** uses email as a primary foreign key.

```
+-------------------------------------------------------------------------+
|                         LMS Identity Claim                              |
|   sub: "08472910-abcd-4e5f-8910-123456789abc"                           |
|   lis_person_sourcedid: "SIS-2026-CS-0042"                              |
|   iss: "https://canvas.instructure.com"                                 |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                  NeuroProctor LMS Identity Resolver                     |
|                                                                         |
|  1. Hashes issuer + subject claim: SHA256(iss + ":" + sub)              |
|  2. Queries LMSUserMapping table with composite unique index            |
|  3. Resolves to internal immutable tenant UUID:                         |
|     student_id = "e9102834-3321-4f10-b992-110022334455"                |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                    Core Examination Identity Scope                      |
|  - Encrypted facial template referenced only by internal UUID           |
|  - Audit log entries tagged by internal UUID                            |
|  - Outgoing grade passback translates back to LMS subject claim         |
+-------------------------------------------------------------------------+
```

### Identity Claim Attributes

```python
class LMSUserMapping(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    internal_id: UUID
    institution_id: UUID
    lms_provider: LMSProviderType
    external_user_id: str  # Immutable institutional user ID from LMS (never email)
    external_issuer: str
    role: Literal["student", "instructor", "admin"]
    sync_status: Literal["SYNCHRONIZED", "PENDING", "FAILED"]
    last_synced_at: datetime = Field(default_factory=datetime.utcnow)
```

---

## 5. Synchronization Architecture & Lifecycle

NeuroProctor provides two synchronization modalities:

### 5.1 Real-Time Just-In-Time (JIT) Provisioning
- When a student or instructor launches NeuroProctor via an LTI 1.3 link from their LMS course, the launch token payload is verified against the institutional JWKS keyset.
- If the user record does not exist locally, the system provisions an account instantly using the token claims (`sub`, `roles`, `custom_params`).

### 5.2 Scheduled / Administrative Batch Synchronization
- University administrators or automated background cron tasks trigger batch roster synchronization via `POST /api/v1/lms/sync/{provider}`.
- Courses, active enrollments, and quiz schedules are synchronized using pagination, incremental change tokens, and delta querying to minimize LMS API overhead.

```
LMS Server                      NeuroProctor LMSService             DemoUniversityStore
    |                                      |                                  |
    |  1. POST /api/v1/lms/sync/{provider} |                                  |
    |------------------------------------->|                                  |
    |                                      |  2. Load active provider config  |
    |                                      |--------------------------------->|
    |  3. GET /courses (delta/paged)       |                                  |
    |<-------------------------------------|                                  |
    |  4. Returns Course Roster            |                                  |
    |------------------------------------->|                                  |
    |  5. GET /enrollments (NRPS)          |  6. Upsert courses & enrollments |
    |<-------------------------------------|--------------------------------->|
    |  7. Returns Students & Roles         |                                  |
    |------------------------------------->|  8. Update LMSUserMapping        |
    |                                      |--------------------------------->|
    |                                      |                                  |
    |  9. Sync Summary (Duration, Counts)  |                                  |
    |<-------------------------------------|                                  |
```

---

## 6. Real-World Connector Implementations

The system contains dedicated connector classes inheriting from `BaseLMSConnector`:

### 6.1 Canvas Connector (`CanvasConnector`)
- **API Spec:** Instructure REST API v1.
- **Key Methods:** `sync_courses()`, `sync_students()`, `sync_exams()`, `post_grade()`, `verify_lti_launch()`.
- **SIS Integration:** Fully maps `sis_user_id` and Canvas user ID integers.

### 6.2 Moodle Connector (`MoodleConnector`)
- **API Spec:** Moodle Web Services protocol using `moodle_mobile_app` or custom service token.
- **Key Functions:** `core_course_get_courses`, `core_enrol_get_enrolled_users`, `mod_quiz_get_quizzes_by_courses`.

### 6.3 Blackboard Learn Connector (`BlackboardConnector`)
- **API Spec:** Blackboard REST API Ultra Experience.
- **Key Functions:** `/learn/api/public/v3/courses`, `/learn/api/public/v1/courses/{id}/gradebook/columns`.

### 6.4 Brightspace Connector (`BrightspaceConnector`)
- **API Spec:** D2L Valence Learning Framework REST API.
- **Key Functions:** `/d2l/api/lp/1.45/courses/`, `/d2l/api/le/1.45/{orgUnitId}/grades/values/myGradeValues/`.

---

## 7. Sandbox & Production Multi-Tenant Isolation

To ensure absolute separation between development/testing and live university operations:
1. **`is_demo_sandbox = true`**: Connectors operate against the synthetic `DemoUniversityStore`, yielding deterministic mock datasets for demonstrations, CI testing, and evaluation benchmarks.
2. **`is_demo_sandbox = false`**: Connectors connect via authenticated TLS 1.3 HTTP clients to actual institutional LMS base URLs, requiring validated client credentials, client assertion tokens, and public keys.
3. **Database RLS:** All LMS configs and student mappings are strictly bound to `institution_id`. Cross-tenant querying is prevented at the ORM and database query layer.

---

## 8. Summary of LMS API Endpoints

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `GET` | `/api/v1/lms/configs` | Retrieve all configured LMS connections and status | Admin |
| `POST` | `/api/v1/lms/sync/{provider}` | Trigger on-demand sync for a provider (CANVAS, MOODLE, etc.) | Admin |
| `POST` | `/api/v1/lms/launch` | LTI 1.3 launch handler and token consumer | Public / LMS Redirect |
| `POST` | `/api/v1/lms/grade-passback` | Push final exam result and audit link back to LMS gradebook | Invigilator / System |
