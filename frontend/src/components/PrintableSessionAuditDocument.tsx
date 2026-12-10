import type { SessionSmartReportResponse } from "../services/reportService";

function fmtLabel(val: string | null | undefined): string {
  return (val || "").replace(/_/g, " ");
}

function fmtDateTime(dt: string | null | undefined): string {
  if (!dt) return "Not recorded";
  const parsed = new Date(dt);
  if (Number.isNaN(parsed.getTime())) return "Not recorded";
  return parsed.toLocaleString("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

function calcActualDurationMinutes(start: string | null | undefined, end: string | null | undefined, elapsed: number | null | undefined): string {
  if (start && end) {
    const s = new Date(start).getTime();
    const e = new Date(end).getTime();
    if (!Number.isNaN(s) && !Number.isNaN(e) && e >= s) {
      const mins = Math.max(1, Math.round((e - s) / 60000));
      return `${mins} min`;
    }
  }
  if (elapsed !== null && elapsed !== undefined) {
    return `${elapsed} min (in progress)`;
  }
  return "Not recorded";
}

function badgeToneClass(status: string): string {
  const s = (status || "").toUpperCase();
  if (s === "COMPLETED" || s === "PRESENT" || s === "VERIFIED" || s === "VERIFIED_CLEAR" || s === "CLEAR" || s === "CONFIRMED" || s === "RESOLVED" || s === "ACCEPTED") {
    return "audit-badge-green";
  }
  if (s === "CRITICAL" || s === "CONFIRMED_ANOMALIES" || s === "CONFIRMED_INCIDENT" || s === "MISMATCH_CONFLICT" || s === "CANCELLED" || s === "CANCELED" || s === "DECLINED") {
    return "audit-badge-red";
  }
  if (s === "HIGH" || s === "REVIEW_REQUIRED" || s === "UNDER_REVIEW" || s === "PENDING_REVIEW" || s === "LIVE") {
    return "audit-badge-amber";
  }
  if (s === "ABSENT" || s === "DISMISSED" || s === "NOT_APPLICABLE" || s === "ABSENT_NOT_APPLICABLE" || s === "ABSENT_NO_MONITORING") {
    return "audit-badge-slate";
  }
  return "audit-badge-blue";
}

interface PrintableSessionAuditDocumentProps {
  report: SessionSmartReportResponse;
  forceScreenVisible?: boolean;
}

export function PrintableSessionAuditDocument({
  report,
  forceScreenVisible = false,
}: PrintableSessionAuditDocumentProps) {
  const ai = report.ai_monitoring;
  const att = ai.attendance_summary;
  const sev = ai.by_severity;
  const confirmedSev = sev.confirmed ?? { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 };
  const pendingSev = sev.pending ?? { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 };
  const dismissedSev = sev.dismissed ?? { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 };

  const confirmedEvents = report.incidents.filter((i) => i.review_status === "CONFIRMED");
  const pendingEvents = report.incidents.filter(
    (i) => i.review_status === "PENDING_REVIEW" || i.review_status === "UNDER_REVIEW",
  );
  const dismissedOrGapEvents = report.incidents.filter(
    (i) => i.review_status === "DISMISSED" || i.review_status === "OPERATIONAL_GAP",
  );

  const fullCourseTitle = report.exam_title.toUpperCase().startsWith(report.course_code.toUpperCase())
    ? report.exam_title
    : `${report.course_code} — ${report.exam_title}`;
  const presentCount =
    att?.present_count ??
    report.candidates.filter((c) => c.attendance_status === "PRESENT" || c.attendance_status === "ATTENDED").length;
  const absentCount =
    att?.absent_count ?? report.candidates.filter((c) => c.attendance_status === "ABSENT").length;
  const reviewRequiredCount =
    att?.review_required_count ??
    report.candidates.filter((c) => c.attendance_status === "REVIEW_REQUIRED").length;
  const unverifiedOrConflictCount =
    (report.identity_verification.unverified_count ?? 0) +
    (report.identity_verification.mismatch_count ?? 0);

  return (
    <article
      className={
        forceScreenVisible
          ? "audit-doc audit-screen-preview"
          : "audit-doc print-only"
      }
      aria-label="Official Examination Session Audit Report"
    >
      {/* Document Header */}
      <header className="audit-header">
        <div className="audit-header-top">
          <div>
            <div className="audit-brand">NEUROPROCTOR</div>
            <div className="audit-brand-sub">EXAMINATION ASSURANCE PLATFORM</div>
            <h1 className="audit-title">OFFICIAL EXAMINATION SESSION AUDIT REPORT</h1>
          </div>
          <div className="audit-header-meta">
            <div><span>Institution:</span> <strong>{report.institution_name}</strong></div>
            <div><span>Classification:</span> <strong>{report.report_classification}</strong></div>
            <div><span>Generated:</span> <strong>{fmtDateTime(report.generated_at)}</strong></div>
            <div><span>Session Code:</span> <strong>{report.session_code}</strong></div>
          </div>
        </div>
        <div className="audit-header-strip">
          <span><strong>Course:</strong> {fullCourseTitle}</span>
          <span><strong>Room:</strong> {report.room_location || "Main Examination Hall"}</span>
          <span><strong>Invigilator:</strong> {report.primary_invigilator_name}</span>
        </div>
      </header>

      {/* Truthful Status Notice */}
      <div className="audit-callout audit-callout-info avoid-break">
        <strong>Report Status ({report.status}):</strong> {report.status_message}
      </div>

      {/* Section 1: Session Overview */}
      <section className="audit-section avoid-break">
        <h2 className="audit-section-title">1. Session Overview</h2>
        <table className="audit-kv-table">
          <tbody>
            <tr>
              <th>Session ID / Code</th>
              <td><strong>{report.session_code}</strong> ({report.session_id})</td>
              <th>Session Status</th>
              <td><span className={`audit-badge ${badgeToneClass(report.status)}`}>{report.status}</span></td>
            </tr>
            <tr>
              <th>Course Information</th>
              <td>{fullCourseTitle}</td>
              <th>Examination Room</th>
              <td>{report.room_location || "Main Examination Hall"} ({report.timezone})</td>
            </tr>
            <tr>
              <th>Scheduled Window</th>
              <td>{fmtDateTime(report.scheduled_start)} – {fmtDateTime(report.scheduled_end)}</td>
              <th>Actual Sitting Window</th>
              <td>{report.actual_start ? `${fmtDateTime(report.actual_start)} – ${fmtDateTime(report.actual_end)}` : "Not started"}</td>
            </tr>
            <tr>
              <th>Allocated Duration</th>
              <td>{report.duration_minutes} min</td>
              <th>Actual Duration</th>
              <td>{calcActualDurationMinutes(report.actual_start, report.actual_end, report.elapsed_duration_minutes)}</td>
            </tr>
            <tr>
              <th>Assigned Invigilator</th>
              <td>{report.primary_invigilator_name}</td>
              <th>Duty Acceptance Status</th>
              <td><span className={`audit-badge ${badgeToneClass(report.assignment_status)}`}>{report.assignment_status}</span></td>
            </tr>
          </tbody>
        </table>
      </section>

      {/* Section 2: Examination Statistics */}
      <section className="audit-section avoid-break">
        <h2 className="audit-section-title">2. Examination &amp; Roster Statistics</h2>
        <div className="audit-kpi-grid">
          <div className="audit-kpi-card">
            <span className="audit-kpi-label">Registered Candidates</span>
            <span className="audit-kpi-value">{report.registered_candidates_count}</span>
            <span className="audit-kpi-sub">Total enrolled roster</span>
          </div>
          <div className="audit-kpi-card">
            <span className="audit-kpi-label">Present Candidates</span>
            <span className="audit-kpi-value">{presentCount}</span>
            <span className="audit-kpi-sub">{reviewRequiredCount} requiring review</span>
          </div>
          <div className="audit-kpi-card">
            <span className="audit-kpi-label">Confirmed Absent</span>
            <span className="audit-kpi-value">{absentCount}</span>
            <span className="audit-kpi-sub">{att?.pending_count ?? 0} pending/other</span>
          </div>
          <div className="audit-kpi-card">
            <span className="audit-kpi-label">Identity Verified</span>
            <span className="audit-kpi-value">{report.identity_verification.verified_count}</span>
            <span className="audit-kpi-sub">Biometric confirmed</span>
          </div>
          <div className="audit-kpi-card">
            <span className="audit-kpi-label">Pending / Conflict ID</span>
            <span className="audit-kpi-value">{unverifiedOrConflictCount}</span>
            <span className="audit-kpi-sub">
              {report.identity_verification.mismatch_count} conflict · {report.identity_verification.absent_not_verified_count ?? absentCount} absent N/A
            </span>
          </div>
          <div className="audit-kpi-card">
            <span className="audit-kpi-label">Confirmed Incidents</span>
            <span className="audit-kpi-value">{ai.confirmed_incidents_count}</span>
            <span className="audit-kpi-sub">{ai.pending_review_events_count ?? 0} pending review</span>
          </div>
        </div>
        {report.telemetry_reconciliation_notes && (
          <p className="audit-footnote">{report.telemetry_reconciliation_notes}</p>
        )}
      </section>

      {/* Section 3: AI Surveillance Telemetry */}
      <section className="audit-section avoid-break">
        <h2 className="audit-section-title">3. AI Surveillance Telemetry &amp; Event Classification</h2>
        <table className="audit-table">
          <thead>
            <tr>
              <th>Telemetry Category</th>
              <th className="num">Count</th>
              <th>Classification Scope &amp; Interpretation</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Raw Frame Detections</strong></td>
              <td className="num">{ai.raw_frame_detections_count}</td>
              <td>Total raw frame-level bounding box / behavioral signal detections recorded across {ai.total_frames_processed ?? ai.raw_frame_detections_count} processed frame(s).</td>
            </tr>
            <tr>
              <td><strong>Distinct Observation Events</strong></td>
              <td className="num">{ai.distinct_observation_events_count}</td>
              <td>Temporally grouped candidate/workstation observation episodes (deduplicated across consecutive frames).</td>
            </tr>
            <tr>
              <td><strong>Phone Detection Events</strong></td>
              <td className="num">{ai.phone_observations_count} frames ({ai.distinct_phone_events_count ?? ai.phone_observations_count} events)</td>
              <td>Associated with {ai.distinct_phone_incidents_count} unique enrolled candidate(s); room-level unattributed phone detections preserved cleanly.</td>
            </tr>
            <tr>
              <td><strong>Gaze Deviations (Sustained)</strong></td>
              <td className="num">{ai.gaze_deviations_count} ({ai.sustained_gaze_diversions_count} sustained)</td>
              <td>Lateral or off-screen gaze observations exceeding sustained threshold (&gt;1.5s).</td>
            </tr>
            <tr>
              <td><strong>Head Pose Deviations</strong></td>
              <td className="num">{ai.head_pose_deviations_count ?? 0}</td>
              <td>Abnormal yaw/pitch excursions outside normal desk/screen alignment.</td>
            </tr>
            <tr>
              <td><strong>Writing-at-Desk Telemetry</strong></td>
              <td className="num">{ai.writing_at_desk_observations_count}</td>
              <td>Normal downward writing posture on physical answer sheet (non-cheating protected behavior).</td>
            </tr>
            <tr>
              <td><strong>Camera Coverage &amp; Dropout Gaps</strong></td>
              <td className="num">{ai.camera_dropout_count}</td>
              <td>Video feed continuity gaps or interrupted camera stream episodes.</td>
            </tr>
            <tr>
              <td><strong>Human Adjudication Outcome</strong></td>
              <td className="num">{ai.confirmed_incidents_count} Conf. / {ai.pending_review_events_count ?? 0} Pend. / {ai.dismissed_events_count ?? 0} Dism.</td>
              <td>Confirmed incidents include only invigilator-verified violations; unreviewed AI flags remain Pending Review.</td>
            </tr>
          </tbody>
        </table>
      </section>

      {/* Section 4: Incident Severity Breakdown */}
      <section className="audit-section avoid-break">
        <h2 className="audit-section-title">4. Incident Severity Breakdown (Confirmed vs Pending vs Dismissed)</h2>
        <table className="audit-table">
          <thead>
            <tr>
              <th>Severity Level</th>
              <th className="num">Confirmed Incidents</th>
              <th className="num">Pending Review</th>
              <th className="num">Dismissed / Benign</th>
              <th className="num">Total Grouped Events</th>
            </tr>
          </thead>
          <tbody>
            {(["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const).map((level) => (
              <tr key={level}>
                <td><span className={`audit-badge ${badgeToneClass(level)}`}>{level}</span></td>
                <td className="num"><strong>{confirmedSev[level] ?? 0}</strong></td>
                <td className="num">{pendingSev[level] ?? 0}</td>
                <td className="num">{dismissedSev[level] ?? 0}</td>
                <td className="num"><strong>{sev[level] ?? 0}</strong></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {/* Section 5: Candidate Examination Roster */}
      <section className="audit-section">
        <h2 className="audit-section-title">5. Candidate Examination Roster</h2>
        {report.candidates.length > 0 ? (
          <table className="audit-table audit-roster-table">
            <thead>
              <tr>
                <th>Student ID</th>
                <th>Student Name</th>
                <th>Attendance Status</th>
                <th>Identity Verification</th>
                <th>Monitoring Status</th>
                <th className="num">Compliance</th>
                <th className="num">Alerts</th>
                <th>Review Status</th>
              </tr>
            </thead>
            <tbody>
              {report.candidates.map((c) => {
                const idStatus = c.identity_verification_status || "PENDING_UNVERIFIED";
                const revStatus = c.review_status || "PENDING";
                return (
                  <tr key={c.student_id}>
                    <td><strong>{c.student_number}</strong></td>
                    <td>{c.student_name}</td>
                    <td><span className={`audit-badge ${badgeToneClass(c.attendance_status)}`}>{fmtLabel(c.attendance_status)}</span></td>
                    <td><span className={`audit-badge ${badgeToneClass(idStatus)}`}>{fmtLabel(idStatus)}</span></td>
                    <td><span className={`audit-badge ${badgeToneClass(c.individual_monitoring_status)}`}>{fmtLabel(c.individual_monitoring_status)}</span></td>
                    <td className="num">
                      {report.status === "SCHEDULED" || c.has_compliance_score === false
                        ? "N/A"
                        : `${Math.round(c.compliance_score * 100)}%`}
                    </td>
                    <td className="num">
                      {report.status === "SCHEDULED" ? "—" : `${c.total_events} (${c.critical_events} high/crit)`}
                    </td>
                    <td><span className={`audit-badge ${badgeToneClass(revStatus)}`}>{fmtLabel(revStatus)}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : (
          <p className="audit-empty">No registered candidates assigned to this sitting roster.</p>
        )}
      </section>

      {/* Section 6: Incident Details & Evidence */}
      <section className="audit-section">
        <h2 className="audit-section-title">6. Incident Details &amp; Evidence Log</h2>
        {report.incidents.length === 0 ? (
          <div className="audit-callout audit-callout-neutral avoid-break">
            No confirmed incidents were recorded during this examination session.
          </div>
        ) : (
          <>
            {confirmedEvents.length === 0 && (
              <div className="audit-callout audit-callout-warn avoid-break">
                No confirmed violations were adjudicated yet; however,{" "}
                <strong>{pendingEvents.length} pending AI observation event(s)</strong>{" "}
                were recorded and are listed below for invigilator review.
              </div>
            )}
            <table className="audit-table audit-incidents-table">
              <thead>
                <tr>
                  <th>Time / Offset</th>
                  <th>Candidate</th>
                  <th>Event Type</th>
                  <th className="num">Frames</th>
                  <th>Severity</th>
                  <th>Review Status</th>
                  <th>Description &amp; Evidence</th>
                  <th>Decision / Notes</th>
                </tr>
              </thead>
              <tbody>
                {report.incidents.map((inc) => (
                  <tr key={inc.id}>
                    <td>
                      <div><strong>{inc.timecode}</strong></div>
                      <div className="audit-subcell">{fmtDateTime(inc.wall_clock_time)}</div>
                    </td>
                    <td>
                      {inc.student_name ? (
                        <>
                          <div><strong>{inc.student_name}</strong></div>
                          <div className="audit-subcell">{inc.student_number}</div>
                        </>
                      ) : (
                        <span className="audit-subcell">Room / Unattributed</span>
                      )}
                    </td>
                    <td><strong>{fmtLabel(inc.category)}</strong></td>
                    <td className="num">{inc.occurrence_count ?? 1}</td>
                    <td><span className={`audit-badge ${badgeToneClass(inc.severity)}`}>{inc.severity}</span></td>
                    <td><span className={`audit-badge ${badgeToneClass(inc.review_status)}`}>{fmtLabel(inc.review_status)}</span></td>
                    <td>
                      <div>{inc.description}</div>
                      <div className="audit-subcell">
                        Conf: {inc.confidence.toFixed(2)} · Ref: {inc.evidence_reference || inc.event_code} · Cam: {inc.camera_source}
                      </div>
                    </td>
                    <td>
                      <div>{inc.reviewer_decision || inc.review_status}</div>
                      {inc.resolution_notes && (
                        <div className="audit-subcell">{inc.resolution_notes}</div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {dismissedOrGapEvents.length > 0 && (
              <p className="audit-footnote">
                Note: Includes {dismissedOrGapEvents.length} dismissed false-positive or operational camera-gap record(s) retained for audit transparency.
              </p>
            )}
          </>
        )}
      </section>

      {/* Section 7: Session Lifecycle & Assignment Audit History */}
      <section className="audit-section">
        <h2 className="audit-section-title">7. Session Lifecycle &amp; Assignment Audit History</h2>
        <table className="audit-table audit-lifecycle-table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Lifecycle Event</th>
              <th>Actor</th>
              <th>Description &amp; Recorded Reason</th>
            </tr>
          </thead>
          <tbody>
            {report.lifecycle_history.map((lh, idx) => (
              <tr key={idx}>
                <td>{fmtDateTime(lh.timestamp)}</td>
                <td><span className="audit-badge audit-badge-blue">{lh.event_type}</span></td>
                <td>{lh.actor}</td>
                <td>
                  <div>{lh.description}</div>
                  {lh.reason && lh.reason !== "Not recorded" && (
                    <div className="audit-subcell">Reason: {lh.reason}</div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {/* Section 8: Final Examination Summary & Institutional Disclaimer */}
      <section className="audit-section avoid-break">
        <h2 className="audit-section-title">8. Final Examination Summary &amp; Attestation</h2>
        <div className="audit-summary-box">
          <p>{report.evidence_conclusion || report.status_message}</p>
          <p className="audit-disclaimer">
            <strong>Governance Notice:</strong> {report.distinction_notice} {report.legal_disclaimer}
          </p>
        </div>
        <div className="audit-signatures">
          <div className="audit-sig-block">
            <div className="audit-sig-line" />
            <div><strong>Assigned Invigilator:</strong> {report.primary_invigilator_name}</div>
            <div className="audit-subcell">Duty Status: {report.assignment_status}</div>
          </div>
          <div className="audit-sig-block">
            <div className="audit-sig-line" />
            <div><strong>Examination Assurance Review</strong></div>
            <div className="audit-subcell">Generated: {fmtDateTime(report.generated_at)}</div>
          </div>
        </div>
        <footer className="audit-doc-footer">
          CONFIDENTIAL INSTITUTIONAL AUDIT RECORD · NEUROPROCTOR EXAMINATION ASSURANCE PLATFORM · DO NOT ALTER
        </footer>
      </section>
    </article>
  );
}
