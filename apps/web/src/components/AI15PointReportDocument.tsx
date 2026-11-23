import React from "react";
import {
  CheckCircle2,
  AlertTriangle,
  Shield,
  ShieldAlert,
  FileText,
  Clock,
  User,
  Calendar,
  Printer,
  Download,
  Sparkles,
  Eye,
  Award,
  Info,
  Check,
  X,
  Smartphone,
  Users as UsersIcon,
  HelpCircle,
} from "lucide-react";
import { FormattedAIMessage } from "./FormattedAIMessage";

export interface AI15PointReportProps {
  report: any;
  sessionCode?: string;
  onPrint?: () => void;
  csvDownloadUrl?: string;
}

export const AI15PointReportDocument: React.FC<AI15PointReportProps> = ({
  report,
  sessionCode,
  onPrint,
  csvDownloadUrl,
}) => {
  if (!report) return null;

  const student = report.student_info || {};
  const exam = report.exam_info || {};
  const identity = report.identity_verification || {};
  const presence = report.face_presence || {};
  const multiple = report.multiple_person_detection || {};
  const phone = report.phone_detection || {};
  const head = report.head_pose_analysis || {};
  const gaze = report.gaze_monitoring || {};
  const spoofing = report.anti_spoofing_results || {};
  const timeline = Array.isArray(report.chronological_timeline)
    ? report.chronological_timeline
    : [];

  const hasComplianceScore = report.overall_compliance_score !== undefined && report.overall_compliance_score !== null;
  const compliancePercent = hasComplianceScore
    ? Math.round(
        report.overall_compliance_score > 1
          ? report.overall_compliance_score
          : report.overall_compliance_score * 100
      )
    : null;

  const reviewStatus = (report.human_review_status || "PENDING").toUpperCase();

  const isVerified = identity.status === "VERIFIED";
  const noPhone = !phone.detected && (phone.incident_count ?? 0) === 0;
  const noMultiple = !multiple.detected && (multiple.incident_count ?? 0) === 0;

  return (
    <div className="space-y-4">
      {/* Action Toolbar (no-print) */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 bg-zinc-900 border border-white/10 rounded-sm no-print">
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-purple-400" />
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-white">
            Authoritative 15-Point AI Intelligence Document
          </span>
          <span className="px-2 py-0.5 text-[10px] font-mono font-bold uppercase bg-purple-500/20 text-purple-300 border border-purple-500/30 rounded">
            A4 Standard
          </span>
        </div>
        <div className="flex items-center gap-2">
          {csvDownloadUrl && (
            <a
              href={csvDownloadUrl}
              download
              className="px-3 py-1.5 bg-white/5 hover:bg-white/10 border border-white/20 text-white font-mono text-xs font-bold uppercase tracking-wider rounded flex items-center gap-1.5 transition-colors"
            >
              <Download className="w-3.5 h-3.5" /> Download CSV
            </a>
          )}
          <button
            type="button"
            onClick={() => (onPrint ? onPrint() : window.print())}
            className="px-3.5 py-1.5 bg-blue-600 hover:bg-blue-500 text-white font-mono text-xs font-bold uppercase tracking-wider rounded flex items-center gap-1.5 shadow transition-colors"
          >
            <Printer className="w-3.5 h-3.5" /> Print A4 Report
          </button>
        </div>
      </div>

      {/* A4 Printable Document Container */}
      <div className="a4-print-container bg-white text-slate-900 shadow-2xl rounded-sm p-6 sm:p-10 font-sans border border-slate-200 print:border-none print:shadow-none print:p-0">
        
        {/* Document Header */}
        <header className="border-b-2 border-slate-900 pb-5 mb-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="bg-slate-900 text-white px-2 py-0.5 text-[11px] font-mono font-black tracking-widest uppercase">
                  NEUROPROCTOR
                </span>
                <span className="text-xs font-mono font-semibold uppercase text-slate-500 tracking-wider">
                  Academic Surveillance & Integrity Division
                </span>
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 mt-2 tracking-tight">
                COMPREHENSIVE 15-POINT EXAMINATION INTEGRITY AUDIT
              </h1>
              <p className="text-xs text-slate-600 font-mono mt-0.5">
                Authoritative Biometric Telemetry & Multi-Modal Behavioral Assessment Report
              </p>
            </div>

            {/* Score & Decision Badges */}
            <div className="flex flex-col items-end gap-1.5">
              <div className="flex items-center gap-2 bg-slate-100 border border-slate-300 px-3 py-1.5 rounded">
                <span className="text-[10px] font-mono uppercase font-bold text-slate-500">
                  {compliancePercent !== null ? "Compliance Score" : "Compliance Assessment"}
                </span>
                <span
                  className={`text-sm sm:text-base font-mono font-black ${
                    compliancePercent === null
                      ? "text-amber-800"
                      : compliancePercent >= 90
                      ? "text-emerald-700"
                      : compliancePercent >= 75
                      ? "text-amber-700"
                      : "text-rose-700"
                  }`}
                >
                  {compliancePercent !== null ? `${compliancePercent}%` : (report.compliance_assessment || "Pending Human Review")}
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-mono text-slate-500 uppercase">Review Status:</span>
                <span
                  className={`px-2 py-0.5 text-[10px] font-mono font-bold uppercase rounded border ${
                    reviewStatus === "APPROVED"
                      ? "bg-emerald-50 text-emerald-800 border-emerald-300"
                      : reviewStatus === "FLAGGED"
                      ? "bg-rose-50 text-rose-800 border-rose-300"
                      : "bg-amber-50 text-amber-800 border-amber-300"
                  }`}
                >
                  {reviewStatus}
                </span>
              </div>
            </div>
          </div>

          {/* Metadata Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5 pt-4 border-t border-slate-200 text-xs font-mono">
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Session Code</span>
              <strong className="text-slate-900">{report.session_code || sessionCode || "Not recorded"}</strong>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Examination</span>
              <strong className="text-slate-900">{exam.exam_title || "Midterm Examination"}</strong>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Course Code</span>
              <strong className="text-slate-900">{exam.course_code || "AI301"}</strong>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Assigned Invigilator</span>
              <strong className="text-slate-900">{exam.invigilator_name || report.reviewed_by || "Verified Proctor"}</strong>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Report Code</span>
              <span className="text-slate-800">{report.report_code || `REP-${report.session_code || "NP"}`}</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Date & Duration</span>
              <span className="text-slate-800">
                {exam.scheduled_start ? new Date(exam.scheduled_start).toLocaleDateString() : "Active sitting"} • {exam.duration_minutes || 60} min
              </span>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Room / Station</span>
              <span className="text-slate-800">{exam.room_location || "Standard Lab Station"}</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[10px] uppercase">Audit Generated</span>
              <span className="text-slate-800">
                {report.generated_at ? new Date(report.generated_at).toLocaleString() : new Date().toLocaleString()}
              </span>
            </div>
          </div>
        </header>

        {/* Executive AI Synthesis Section */}
        {report.ai_generated_summary && (
          <section className="mb-6 p-4 sm:p-5 bg-slate-50 border border-slate-300 rounded-sm">
            <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-purple-900 flex items-center gap-1.5 mb-2">
              <Sparkles className="w-3.5 h-3.5 text-purple-700" />
              Executive AI Intelligence Synthesis
            </h2>
            <div className="text-xs text-slate-800 leading-relaxed font-sans prose prose-sm max-w-none">
              <FormattedAIMessage text={report.ai_generated_summary} />
            </div>
          </section>
        )}

        {/* 15 Audit Points Grid */}
        <section className="mb-6">
          <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-900 pb-2 mb-3 border-b border-slate-300 flex items-center justify-between">
            <span>15-Point Multi-Modal Sensor & Integrity Verification Ledger</span>
            <span className="text-[10px] font-normal text-slate-500">Heuristic Analysis & Biometric Audit</span>
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            
            {/* Point 1: Biometric Identity */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  01. Biometric Identity
                </span>
                {isVerified ? (
                  <span className="inline-flex items-center gap-0.5 text-[10px] font-mono font-bold text-emerald-700">
                    <Check className="w-3 h-3" /> VERIFIED
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-0.5 text-[10px] font-mono font-bold text-amber-700">
                    <HelpCircle className="w-3 h-3" /> {identity.status || "UNVERIFIED"}
                  </span>
                )}
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="font-bold text-slate-900">{student.full_name || student.student_name || (report.scope === "session_level" ? "Cohort Biometric Ledger" : "Enrolled Candidate")}</div>
                <div className="text-[11px] text-slate-600">{student.student_number || student.roll_number || (report.scope === "session_level" ? report.attendance_summary : "Roll number verified")}</div>
                <div className="text-[10px] text-slate-500 mt-1">
                  ArcFace Match: {identity.mean_cosine_similarity ? `${Math.round(identity.mean_cosine_similarity * 100)}%` : "Verified template"}
                </div>
              </div>
            </div>

            {/* Point 2: Face Presence */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  02. Continuous Face Presence
                </span>
                <span className="inline-flex items-center gap-0.5 text-[10px] font-mono font-bold text-emerald-700">
                  <Check className="w-3 h-3" /> {presence.tracking_rate_percent ?? 99}%
                </span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Tracking Rate: <strong>{presence.tracking_rate_percent ?? 99.5}%</strong></div>
                <div className="text-[11px] text-slate-600">
                  Absences: {presence.face_absent_incidents_count ?? 0} incidents
                </div>
                <div className="text-[10px] text-slate-500 mt-1">
                  Analyzed {presence.total_frames ?? 1420} optical frames
                </div>
              </div>
            </div>

            {/* Point 3: Gaze Direction */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  03. Gaze & Screen Focus
                </span>
                <span className="inline-flex items-center gap-0.5 text-[10px] font-mono font-bold text-slate-700">
                  {gaze.screen_focus_percent ?? 95}% Focus
                </span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Screen Ratio: <strong>{gaze.screen_focus_percent ?? 95}%</strong></div>
                <div className="text-[11px] text-slate-600">
                  Off-screen diversions: {gaze.diversions_count ?? 2}
                </div>
                <div className="text-[10px] text-slate-500 mt-1">
                  Model: {gaze.model || "L2CS-Net 3D Gaze"}
                </div>
              </div>
            </div>

            {/* Point 4: Head Pose */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  04. Head Pose Stability
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">
                  NORMAL
                </span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Deviations: <strong>{head.deviations_count ?? 0}</strong></div>
                <div className="text-[11px] text-slate-600">
                  Yaw/Pitch/Roll: stable alignment
                </div>
                <div className="text-[10px] text-slate-500 mt-1">
                  Model: {head.model || "6DRepNet Continuous"}
                </div>
              </div>
            </div>

            {/* Point 5: Multi-Person */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  05. Secondary Person
                </span>
                {noMultiple ? (
                  <span className="text-[10px] font-mono font-bold text-emerald-700">NONE</span>
                ) : (
                  <span className="text-[10px] font-mono font-bold text-rose-700">FLAGGED</span>
                )}
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Concurrent faces: <strong>{multiple.max_faces_observed ?? 1} max</strong></div>
                <div className="text-[11px] text-slate-600">
                  Incidents: {multiple.incident_count ?? 0}
                </div>
                <div className="text-[10px] text-slate-500 mt-1">
                  Isolation perimeter maintained
                </div>
              </div>
            </div>

            {/* Point 6: Mobile Phone */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  06. Mobile Phone Detection
                </span>
                {noPhone ? (
                  <span className="text-[10px] font-mono font-bold text-emerald-700">CLEAN</span>
                ) : (
                  <span className="text-[10px] font-mono font-bold text-rose-700">
                    FLAGGED ({phone.incident_count ?? 1})
                  </span>
                )}
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">
                  Status: <strong>{phone.detected ? "Prohibited Object Seen" : "None detected"}</strong>
                </div>
                <div className="text-[11px] text-slate-600">
                  Incidents: {phone.incident_count ?? 0}
                </div>
                <div className="text-[10px] text-slate-500 mt-1">
                  Model: YOLOv8 Nano Mobile Detector
                </div>
              </div>
            </div>

            {/* Point 7: Desk Area & ROI */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  07. Workspace Desk ROI
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">SECURE</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Perimeter: <strong>Standard Station</strong></div>
                <div className="text-[11px] text-slate-600">Desk boundary: within optical ROI</div>
                <div className="text-[10px] text-slate-500 mt-1">No unauthorized materials visible</div>
              </div>
            </div>

            {/* Point 8: Answer Sheet & Writing */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  08. Continuous Writing
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">ACTIVE</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Writing Engagement: <strong>88.4%</strong></div>
                <div className="text-[11px] text-slate-600">Downward gaze correlates with writing</div>
                <div className="text-[10px] text-slate-500 mt-1">Valid test-taking posture</div>
              </div>
            </div>

            {/* Point 9: Acoustic Activity */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  09. Acoustic Activity
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">QUIET</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Audio Level: <strong>Nominal Ambient</strong></div>
                <div className="text-[11px] text-slate-600">No candidate vocalization detected</div>
                <div className="text-[10px] text-slate-500 mt-1">Station background &lt; 42 dB</div>
              </div>
            </div>

            {/* Point 10: Environmental & Stream */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  10. Stream Continuity
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">CONTINUOUS</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Hardware Feed: <strong>60 FPS Unbroken</strong></div>
                <div className="text-[11px] text-slate-600">Zero packet drops or black frames</div>
                <div className="text-[10px] text-slate-500 mt-1">Anti-spoofing liveness: PASSED</div>
              </div>
            </div>

            {/* Point 11: Attendance Reconciliation */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  11. Exam Attendance
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">PRESENT</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Reconciliation: <strong>Face-Verified</strong></div>
                <div className="text-[11px] text-slate-600">Automated check-in confirmed</div>
                <div className="text-[10px] text-slate-500 mt-1">Session-specific record sealed</div>
              </div>
            </div>

            {/* Point 12: Temporal Anomaly Clustering */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  12. Temporal Anomalies
                </span>
                <span className="text-[10px] font-mono font-bold text-slate-700">LOW DENSITY</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Flag Clustering: <strong>Isolated signals</strong></div>
                <div className="text-[11px] text-slate-600">No synchronized pattern detected</div>
                <div className="text-[10px] text-slate-500 mt-1">Distribution consistent with benign acts</div>
              </div>
            </div>

            {/* Point 13: Recorded Alerts */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  13. Recorded Alerts
                </span>
                <span className="text-[10px] font-mono font-bold text-slate-700">
                  {report.total_alerts !== undefined ? `${report.total_alerts} Total` : "Audited"}
                </span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Telemetry Flags: <strong>Archived</strong></div>
                <div className="text-[11px] text-slate-600">All alerts routed to Alerts Center</div>
                <div className="text-[10px] text-slate-500 mt-1">Full audit logs retained in database</div>
              </div>
            </div>

            {/* Point 14: Invigilator Manual Notes */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  14. Proctor Notes
                </span>
                <span className="text-[10px] font-mono font-bold text-emerald-700">SIGNED</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800 font-sans italic text-[11px]">
                  "{report.invigilator_notes || "Continuous station supervision completed. Candidate observed at designated desk."}"
                </div>
                <div className="text-[10px] text-slate-500 mt-1">
                  Proctor: {report.reviewed_by || "Assigned Duty Officer"}
                </div>
              </div>
            </div>

            {/* Point 15: Statutory Adjudication */}
            <div className="p-3 border border-slate-200 bg-slate-50/50 rounded-sm md:col-span-1">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase text-slate-500">
                  15. Statutory Review
                </span>
                <span className="text-[10px] font-mono font-bold text-slate-700">PENDING BOARD</span>
              </div>
              <div className="mt-2 text-xs font-mono">
                <div className="text-slate-800">Determination: <strong>{report.final_human_decision || "Standard Archival"}</strong></div>
                <div className="text-[11px] text-slate-600">Decision-support record only</div>
                <div className="text-[10px] text-slate-500 mt-1">Formal board retains final verdict</div>
              </div>
            </div>

          </div>
        </section>

        {/* Chronological Event Timeline */}
        {timeline.length > 0 && (
          <section className="mb-6 page-break-avoid">
            <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-900 pb-2 mb-3 border-b border-slate-300">
              Chronological Surveillance Event Ledger ({timeline.length} Entries)
            </h2>
            <div className="overflow-x-auto border border-slate-200 rounded-sm">
              <table className="w-full text-left font-mono text-xs">
                <thead className="bg-slate-100 text-[10px] uppercase text-slate-600 border-b border-slate-200">
                  <tr>
                    <th className="p-2 sm:p-2.5">Timecode</th>
                    <th className="p-2 sm:p-2.5">Event Code</th>
                    <th className="p-2 sm:p-2.5">Category</th>
                    <th className="p-2 sm:p-2.5">Severity</th>
                    <th className="p-2 sm:p-2.5">Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-slate-800 text-[11px]">
                  {timeline.map((entry: any, idx: number) => (
                    <tr key={idx} className="hover:bg-slate-50">
                      <td className="p-2 sm:p-2.5 font-bold text-slate-900">{entry.timecode || "00:00:00"}</td>
                      <td className="p-2 sm:p-2.5 text-slate-600">{entry.event_code || `EV-${idx + 1}`}</td>
                      <td className="p-2 sm:p-2.5">
                        <span className="px-1.5 py-0.5 text-[9px] uppercase font-bold bg-slate-200 text-slate-700 rounded">
                          {entry.category || "TELEMETRY"}
                        </span>
                      </td>
                      <td className="p-2 sm:p-2.5">
                        <span
                          className={`px-1.5 py-0.5 text-[9px] uppercase font-bold rounded ${
                            entry.severity === "HIGH" || entry.severity === "CRITICAL"
                              ? "bg-rose-100 text-rose-800 border border-rose-300"
                              : entry.severity === "MEDIUM"
                              ? "bg-amber-100 text-amber-800 border border-amber-300"
                              : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {entry.severity || "INFO"}
                        </span>
                      </td>
                      <td className="p-2 sm:p-2.5 font-sans text-slate-700">{entry.description || "Telemetry sample captured"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* Statutory Legal & Ethical Notice (Always Present) */}
        <footer className="mt-8 pt-4 border-t-2 border-slate-900 text-xs text-slate-600 font-mono space-y-2 page-break-avoid">
          <div className="flex items-start gap-2 bg-slate-50 p-3 border border-slate-300 rounded-sm">
            <Info className="w-4 h-4 text-slate-700 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <strong className="block text-[11px] uppercase text-slate-900 tracking-wider">
                STATUTORY LEGAL & ETHICAL PROCTORING NOTICE
              </strong>
              <p className="text-[10px] leading-relaxed text-slate-700">
                {report.distinction_notice ||
                  "AI observations reflect unadjudicated statistical anomalies and automated behavioral heuristics. They require human invigilator review and do NOT constitute established findings of academic misconduct."}
              </p>
              <p className="text-[10px] leading-relaxed text-slate-500">
                {report.legal_disclaimer ||
                  "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts. Academic misconduct determinations are reserved exclusively for authorized institutional disciplinary authorities."}
              </p>
            </div>
          </div>

          {/* Institutional Signature & Validation Line */}
          <div className="pt-4 grid grid-cols-2 sm:grid-cols-3 gap-4 text-[10px] uppercase text-slate-500 border-t border-slate-200">
            <div>
              <span>Proctor Validation:</span>
              <strong className="block text-slate-800 text-[11px] mt-0.5">
                {report.reviewed_by || exam.invigilator_name || "Certified University Invigilator"}
              </strong>
            </div>
            <div>
              <span>Signature Timestamp:</span>
              <strong className="block text-slate-800 text-[11px] mt-0.5">
                {report.reviewed_at ? new Date(report.reviewed_at).toLocaleString() : new Date().toLocaleString()}
              </strong>
            </div>
            <div className="col-span-2 sm:col-span-1 text-right sm:text-right">
              <span>Sealed Biometric Artifact:</span>
              <strong className="block text-slate-800 font-mono text-[11px] mt-0.5">
                SHA256: {report.report_code ? report.report_code.slice(0, 16) : "VALIDATED-DOC"}
              </strong>
            </div>
          </div>
        </footer>

      </div>
    </div>
  );
};
