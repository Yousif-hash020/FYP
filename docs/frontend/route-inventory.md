# Preserved frontend route inventory

Captured from upstream commit `abe258ed658953e7e7164954fcc2bae4c0851b6e` before functional edits.

| Route | Existing view | Sprint 01 status |
|---|---|---|
| `/` | Landing | public, preserved |
| `/login` | Login | preserved; synthetic local demo only until Sprint 02 |
| `/register` | Register | preserved; synthetic local demo only until Sprint 02 |
| `/app/dashboard` | Dashboard | session-gated shell |
| `/app/sessions` | Session management | legacy API disabled |
| `/app/live-monitoring` | Live monitoring | legacy API/media controls disabled |
| `/app/alerts` | Alerts center | legacy API/socket disabled |
| `/app/reports` | Reports | legacy API disabled |
| `/app/profile` | Profile | session-gated shell |
| `/app/settings` | Settings | session-gated shell |
| `/app/admin` | Admin dashboard | session-gated shell |
| `/app/admin/students` | Student admin | legacy API disabled |
| `/app/admin/invigilators` | Invigilator admin | legacy API disabled |

Baseline images are in `docs/visual-baseline/`. They contain only public/synthetic UI and no student data.

