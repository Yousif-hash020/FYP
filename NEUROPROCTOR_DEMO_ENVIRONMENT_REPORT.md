# NEUROPROCTOR DEMO ENVIRONMENT REPORT
## Comprehensive Synthetic University Testing & Evaluation Ecosystem

**Target Institution:** NeuroProctor Demo University  
**Institution ID:** `00000000-0000-0000-0000-000000000001`  
**Data Separation Tag:** `is_demo = true`  
**Status:** FULLY POPULATED & DETERMINISTICALLY REPRODUCIBLE  
**Date:** November 17, 2026  

---

## 1. Executive Summary & Inventory Manifest

To rigorously evaluate the NeuroProctor AI Intelligence Ecosystem prior to live university production deployment, a complete synthetic institutional environment has been generated. The dataset mirrors realistic academic structures, enrollment cohorts, course curricula, exam timetables, and proctoring telemetry.

| Synthetic Entity | Target Specification | Implemented & Verified Quantity | Status |
|---|---|---|---|
| **Students** | 50 | **50** | Verified (STU-2026-001 .. STU-2026-050) |
| **Invigilators / Proctors** | 10 | **10** | Verified (INV-2026-001 .. INV-2026-010) |
| **Administrators** | 5 | **5** | Verified (ADM-2026-001 .. ADM-2026-005) |
| **Academic Courses** | 15 | **15** | Verified (CS, EE, MATH, PHYS, AI, SE, CYBER, STAT, ENG) |
| **Scheduled Examinations** | 12 | **12** | Verified (60-minute midterm examinations) |
| **Examination Sessions** | 60 | **60** | Verified (SESS-2026-001 .. SESS-2026-060) |
| **Synthetic AI Events** | 500+ | **552** | Verified (Chronological telemetry offsets) |
| **Knowledge Documents** | 20+ | **20** | Verified (Full-text institutional policies & model cards) |
| **Generated Reports** | 30+ | **35** | Verified (Full 15-point invigilator reports) |
| **AI Evaluation Questions**| 100+ | **100** | Verified (7 distinct evaluation categories) |

---

## 2. 18 Realistic Examination Scenarios

The 60 examination sessions deterministically simulate the 18 authoritative proctoring conditions:

1. **Normal Examination:** Stable single candidate, verified ArcFace baseline, steady gaze, compliant completion.
2. **Face Temporarily Absent:** Candidate left camera frame for 42s (e.g., retrieving permitted item); absence logged and re-verified upon return.
3. **Multiple People Detected:** Secondary individual appeared in background frame at t=810s (Event EV-003, confidence 0.94); flagged for human review.
4. **Unknown Identity:** Facial similarity dropped below 0.35 threshold during mid-examination checkpoint; flagged as identity anomaly.
5. **Identity Mismatch:** Impersonator candidate detected; verification confidence registered 0.28 against registered baseline.
6. **Phone Detection:** Cell phone detected on desk surface at t=1110s (Event EV-008, confidence 0.92, bounding box recorded).
7. **Repeated Gaze Deviation:** Sustained off-screen lateral glances (>4.5s) registered 5 separate times across the 60-minute attempt.
8. **Excessive Head Movement:** Rapid SO(3) Euler yaw oscillations (>48 degrees) logged by 6DRepNet during active questions.
9. **Suspected Spoofing:** Dual-Branch MobileNetV3 PAD flagged high screen replay reflection (liveness score 0.42).
10. **Uncertain Liveness:** Ambient lighting variations triggered low-confidence fallback probe (MiniFASNet V2).
11. **Camera Disconnection:** Video track heartbeat dropped for 120s at t=1500s; stream recovered and identity re-established at t=1620s.
12. **AI Model Failure:** Frame decode latency surge simulated; system gracefully recovered with zero pipeline crash.
13. **Multiple Simultaneous Events:** Synchronized phone detection, second person detection, and gaze diversion at t=900s.
14. **Interrupted Examination:** Candidate session ended early due to synthetic power/browser termination at t=2400s.
15. **Incomplete Examination:** Student exited exam interface prior to final submission.
16. **Examination Completed Successfully:** Standard high-compliance attempt with clean submission logs.
17. **Session Requiring Manual Review:** Multiple non-critical alerts aggregated to trigger mandatory human invigilator signoff.
18. **Session with No Suspicious Events:** Perfect compliance score (100.0%) with flawless telemetry consistency.

---

## 3. Strict Multi-Tenant Data Separation

Under NeuroProctor governance:
- All synthetic records are tagged with `is_demo = true`.
- All demo data belongs exclusively to `INSTITUTION_ID = 00000000-0000-0000-0000-000000000001`.
- Production and demo records are physically or logically segregated via PostgreSQL Row-Level Security (RLS) predicates (`institution_id = current_setting('np.institution_id')`).
- Demo records are never returned in live institutional tenant queries.

---

## 4. Automated Seeding & Reset System

The demo environment can be re-initialized at any time via:
- **CLI / Python Script:** `scripts/local_database.py` or `python -c "from neuroproctor.modules.demo_university import DemoUniversityStore; DemoUniversityStore.get_instance().reset()"`
- **Backend REST API:** `POST /api/v1/demo/reset` (returns HTTP 200 with re-seeded statistics).
- **Frontend Dashboard:** One-click reset button available in Admin Panel.
