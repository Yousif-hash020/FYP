# NeuroProctor Postman & Newman API Test Suite

Comprehensive automated API integration test collection for **NeuroProctor Enterprise**.

## Architecture & Workflows

The Postman test collection covers three core pillars:

1. **`01 - Admin Workflows` (12 Requests, 24 Assertions)**:
   - **Authentication**: Secure Argon2id administrator login, session cookie validation (`np_session`), CSRF token lifecycle (`/api/v1/auth/csrf`), and negative invalid login handling (`401 INVALID_CREDENTIALS`).
   - **Role & Profile Verification**: Role resolution ensuring `university_admin` administrative scope (`/api/v1/auth/me`).
   - **Dashboard KPIs**: Aggregate candidate metrics and completed examination counters (`/api/v1/reports/dashboard-stats`).
   - **Invigilator Management**: Institutional directory listing and account status verification (`/api/v1/invigilators`).
   - **University Student Database**: Batches metadata lookup (`/api/v1/university/batches`), and Section C roster verification confirming candidates `SP23-BCS-158`, `SP23-BCS-156`, and `SP23-BCS-183` (`/api/v1/university/roster`).
   - **Authoritative Session Grounding**: Querying completed session `GS-8D040E98`, generating the authoritative 15-Point AI Report (`0.50` compliance, `4` mobile phone detections, `PENDING` review status), and grounded AI Assistant inquiry (`/api/v1/ai/chat`).

2. **`02 - Invigilator Workflows` (5 Requests, 8 Assertions)**:
   - **Authentication**: Invigilator authentication (`yousaf@gmail.com`), establishing invigilator session context.
   - **Role Isolation**: Role profile check ensuring strict `invigilator` authorization.
   - **Duty Scoping**: Querying assigned examination sessions (`/api/v1/group-sessions`).
   - **RBAC Security Boundaries**: Negative assertions validating HTTP `403 Forbidden` when attempting to access the Administrative Invigilator Directory (`/api/v1/invigilators`) or Student Management (`/api/v1/group-sessions/students`).

3. **`03 - Cross-Role Lifecycle Integration` (15 Requests, 29 Assertions)**:
   - **Admin Exam Creation**: Scheduling an isolated examination with a collision-free future timestamp (`/api/v1/group-sessions/create-and-schedule`).
   - **Invigilator Duty Lifecycle**: Invigilator inspects pending duty (`assignment_status: PENDING`).
   - **Early Start Enforcement (Rule 1)**: Starting before accepting duty is rejected with HTTP `400 DUTY_NOT_ACCEPTED`.
   - **Duty Acceptance**: Invigilator formally accepts duty (`assignment_status: ACCEPTED`).
   - **Early Start Enforcement (Rule 2 - 15 Minute Window)**: Starting more than 15 minutes prior to scheduled start is rejected with HTTP `400 EARLY_START_PROHIBITED`.
   - **Live Window Activation**: Admin advances schedule window (`PATCH /schedule`).
   - **Live Examination**: Invigilator activates live monitoring (`status: LIVE`).
   - **Session Completion**: Invigilator finalizes session (`status: COMPLETED`).
   - **Admin Synchronization**: Admin dashboard confirms `COMPLETED` lifecycle state.
   - **Assignment Immutability Guard**: Attempting to reassign invigilator on a completed session is strictly rejected with HTTP `409 IMMUTABLE_SESSION_ASSIGNMENT`.

---

## File Structure

```text
tests/postman/
├── NeuroProctor.postman_collection.json          # Postman Collection v2.1.0 (32 Requests)
├── NeuroProctor.local.postman_environment.json  # Local environment (git-ignored for security)
├── NeuroProctor.local.postman_environment.json.example # Template environment with placeholders
├── generate_collection.py                       # Automated collection generator
├── run_newman.mjs                               # Node.js Newman automated runner
└── README.md                                    # This documentation
```

> **Security Note:** `NeuroProctor.local.postman_environment.json` is excluded from git tracking via `.gitignore` to prevent credential exposure. Use `NeuroProctor.local.postman_environment.json.example` as a template for your local testing environment or pass credentials via `NP_ADMIN_PASSWORD` and `NP_INVIG_PASSWORD` environment variables.

---

## Prerequisites

1. **Backend Server**: Ensure NeuroProctor FastAPI server is running on `http://127.0.0.1:8000`:
   ```powershell
   & "apps/api/.venv/Scripts/python.exe" -m uvicorn neuroproctor.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000
   ```
2. **Node.js & Newman**: Node.js `v18+` and `npx newman`:
   ```powershell
   npx --yes newman -v
   ```

---

## Running the Tests

### Option 1: Execute Full Test Suite (Recommended)

```powershell
npx --yes newman run tests/postman/NeuroProctor.postman_collection.json -e tests/postman/NeuroProctor.local.postman_environment.json
```

### Option 2: Execute by Workflow Folder

- **Admin Workflows Only**:
  ```powershell
  npx --yes newman run tests/postman/NeuroProctor.postman_collection.json -e tests/postman/NeuroProctor.local.postman_environment.json --folder "01 - Admin Workflows"
  ```

- **Invigilator Workflows Only**:
  ```powershell
  npx --yes newman run tests/postman/NeuroProctor.postman_collection.json -e tests/postman/NeuroProctor.local.postman_environment.json --folder "02 - Invigilator Workflows"
  ```

- **Cross-Role Integration Lifecycle Only**:
  ```powershell
  npx --yes newman run tests/postman/NeuroProctor.postman_collection.json -e tests/postman/NeuroProctor.local.postman_environment.json --folder "03 - Cross-Role Lifecycle Integration"
  ```

### Option 3: Using Node.js Runner Script

```powershell
node tests/postman/run_newman.mjs
```
