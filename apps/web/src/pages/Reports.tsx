import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Download, FileText, Info, Layers, RefreshCw, Shield, Sparkles, UserCheck, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import type { AuthorizationContext } from "../services/authorizationService";
import { getExamSummary, type ExamSummaryReport } from "../services/reportService";
import { listGroupSessions, type GroupSessionResponse } from "../services/groupSessionService";
import {
  getReportCSVUrl,
  generate15PointReport,
  generateExaminationSessionSummary,
  generateStudentActivitySummary,
  generateSuspiciousIncidentSummary,
  generateAlertTimelineSummary,
  generateInstitutionAdminSummary,
} from "../services/aiService";
import { apiErrorMessage } from "../services/httpClient";

const button = "inline-flex min-h-11 items-center gap-2 border border-white/25 px-4 py-2 text-sm hover:bg-white/10";

export default function Reports() {
  const auth = useContext(AuthContext);
  const authorization = auth.authorization as AuthorizationContext | null;
  const roles = useMemo(
    () => new Set(authorization?.assignments.map((assignment) => assignment.role) ?? []),
    [authorization],
  );
  const canListExams =
    roles.has("university_admin") ||
    roles.has("exam_admin") ||
    roles.has("invigilator");

  const [activeTab, setActiveTab] = useState<"exam" | "group_sessions" | "ai_15point">("exam");
  const [exams, setExams] = useState<Exam[]>([]);
  const [examId, setExamId] = useState("");
  const [report, setReport] = useState<ExamSummaryReport | null>(null);
  const [groupSessions, setGroupSessions] = useState<GroupSessionResponse[]>([]);
  const [selectedSessionCode, setSelectedSessionCode] = useState("SESS-2026-001");
  const [reportType, setReportType] = useState<
    | "15point"
    | "session_summary"
    | "student_activity"
    | "suspicious_incidents"
    | "alert_timeline"
    | "institution_admin"
  >("15point");
  const [aiReportData, setAiReportData] = useState<any | null>(null);
  const [generatingAiReport, setGeneratingAiReport] = useState(false);
  const [loadingExams, setLoadingExams] = useState(false);
  const [loadingReport, setLoadingReport] = useState(false);
  const [error, setError] = useState("");
  const reportGeneration = useRef(0);
  const [reportRetry, setReportRetry] = useState(0);

  const refreshExams = useCallback(async () => {
    setLoadingExams(true);
    setError("");
    try {
      const [page, sessions] = await Promise.all([
        listExams(0),
        listGroupSessions().catch(() => []),
      ]);
      setExams(page.items);
      setGroupSessions(sessions || []);
      if (sessions && sessions.length > 0) {
        setSelectedSessionCode(sessions[0].session_code);
      }
      if (examId && !page.items.some((exam) => exam.id === examId)) {
        setExamId("");
        setReport(null);
      }
    } catch (cause) {
      setExams([]);
      setError(apiErrorMessage(cause));
    } finally {
      setLoadingExams(false);
    }
  }, [examId]);

  useEffect(() => {
    if (canListExams) void refreshExams();
  }, [canListExams, refreshExams]);

  useEffect(() => {
    if (!examId) {
      setReport(null);
      setLoadingReport(false);
      return;
    }
    const currentGeneration = ++reportGeneration.current;
    setLoadingReport(true);
    setError("");
    void getExamSummary(examId)
      .then((result) => {
        if (currentGeneration === reportGeneration.current) setReport(result);
      })
      .catch((cause: unknown) => {
        if (currentGeneration === reportGeneration.current) {
          setReport(null);
          setError(apiErrorMessage(cause));
        }
      })
      .finally(() => {
        if (currentGeneration === reportGeneration.current) setLoadingReport(false);
      });
    return () => {
      reportGeneration.current += 1;
    };
  }, [examId, reportRetry]);

  const handleGenerateAiReport = async () => {
    setGeneratingAiReport(true);
    setAiReportData(null);
    try {
      let data: any;
      if (reportType === "15point") {
        data = await generate15PointReport(selectedSessionCode);
      } else if (reportType === "session_summary") {
        data = await generateExaminationSessionSummary(selectedSessionCode);
      } else if (reportType === "student_activity") {
        data = await generateStudentActivitySummary(selectedSessionCode);
      } else if (reportType === "suspicious_incidents") {
        data = await generateSuspiciousIncidentSummary(selectedSessionCode);
      } else if (reportType === "alert_timeline") {
        data = await generateAlertTimelineSummary(selectedSessionCode);
      } else if (reportType === "institution_admin") {
        data = await generateInstitutionAdminSummary();
      }
      setAiReportData(data);
    } catch (err: any) {
      alert(`AI report generation failed: ${err.message}`);
    } finally {
      setGeneratingAiReport(false);
    }
  };

  if (roles.has("reviewer") && !canListExams) {
    return (
      <section className="mx-auto max-w-3xl space-y-4 glass-panel p-6">
        <h1 className="text-2xl font-semibold">Reports</h1>
        <p className="text-white/75">
          Your review access is scoped to assigned evidence. Open an assigned item to view its activity timeline; institution-wide exam summaries are available to exam administrators.
        </p>
        <Link className={button} to="/app/evidence">Open evidence review</Link>
      </section>
    );
  }

  // Derived stats from group sessions
  const scheduledCount = groupSessions.filter((s) => s.status === "SCHEDULED").length;
  const completedCount = groupSessions.filter((s) => s.status === "COMPLETED").length;
  const acceptedCount = groupSessions.filter((s) => s.assignment_status === "ACCEPTED").length;
  const totalParticipants = groupSessions.reduce((acc, s) => acc + (s.participant_count || 0), 0);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <FileText aria-hidden className="mt-1 h-7 w-7 text-white/70" />
          <div>
            <h1 className="text-2xl font-bold uppercase tracking-widest">Exam reports</h1>
            <p className="mt-2 text-sm text-white/70">
              Server-generated summary of enrollment, attempts, alerts, reviews and appeals.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button className={button} onClick={() => void refreshExams()} disabled={loadingExams}>
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh exams
          </button>
        </div>
      </header>

      {/* Legal & Ethical Notice */}
      <div className="p-4 bg-blue-950/20 border border-blue-500/30 text-blue-200 text-xs font-mono rounded flex items-start gap-3">
        <Info className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-blue-300 uppercase tracking-wider block mb-1">
            LEGAL & ETHICAL PROCTORING NOTICE
          </strong>
          <span>
            AI observations represent automated behavioural heuristics and detection telemetry. They require human invigilator review and do NOT constitute established findings of academic misconduct. All suspicious events remain unverified until human review outcome confirmation.
          </span>
        </div>
      </div>

      {/* Report Category Switcher */}
      <div className="flex border-b border-white/10 text-xs font-mono uppercase tracking-widest">
        <button
          onClick={() => setActiveTab("exam")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            activeTab === "exam"
              ? "border-blue-500 text-blue-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <FileText className="w-4 h-4" /> Examination Summary Report
        </button>
        <button
          onClick={() => setActiveTab("group_sessions")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            activeTab === "group_sessions"
              ? "border-blue-500 text-blue-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Layers className="w-4 h-4" /> Group Sessions Analytics
        </button>
        <button
          onClick={() => setActiveTab("ai_15point")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            activeTab === "ai_15point"
              ? "border-purple-500 text-purple-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Sparkles className="w-4 h-4" /> 15-Point AI Intelligence Export
        </button>
      </div>

      {/* ======================================================================
          TAB 1: EXAMINATION SUMMARY REPORT (TEST CONTRACT REQUIRED)
      ====================================================================== */}
      {activeTab === "exam" && (
        <div className="space-y-6">
          <section className="glass-panel space-y-3 p-5">
            <label htmlFor="report-exam" className="block text-sm font-medium">Examination</label>
            <select
              id="report-exam"
              className="min-h-11 w-full border border-white/25 bg-black px-3"
              value={examId}
              disabled={loadingExams || exams.length === 0}
              onChange={(event) => setExamId(event.target.value)}
            >
              <option value="">{loadingExams ? "Loading exams…" : "Select an examination"}</option>
              {exams.map((exam) => (
                <option key={exam.id} value={exam.id}>
                  {exam.title} — {exam.course}
                </option>
              ))}
            </select>
            {exams.length === 0 && !loadingExams && !error && (
              <p role="status" className="text-sm text-white/70">
                No exams are available to report on in your current assignment.
              </p>
            )}
          </section>

          {error && (
            <div role="alert" className="glass-panel space-y-3 border border-red-300/40 p-4 text-red-100">
              <p>{error}</p>
              <button className={button} onClick={() => (examId ? setReportRetry((value) => value + 1) : void refreshExams())}>
                Try again
              </button>
            </div>
          )}

          {loadingReport && <p role="status" className="text-white/70">Loading report…</p>}

          {report && !loadingReport && (
            <section className="glass-panel space-y-5 p-5" aria-label="Exam summary report">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-semibold">{report.exam_title}</h2>
                  <p className="mt-1 text-sm text-white/65">Report generated {new Date(report.generated_at).toLocaleString()}</p>
                </div>
                <p className="text-sm text-white/65">
                  {new Date(report.time_window_start).toLocaleDateString()} – {new Date(report.time_window_end).toLocaleDateString()}
                </p>
              </div>

              {/* Distinction classification tags */}
              <div className="flex flex-wrap gap-2 text-xs font-mono">
                <span className="px-2.5 py-1 bg-blue-500/10 border border-blue-500/30 text-blue-300">
                  AI-Generated Observation ({report.ai_flags_count})
                </span>
                <span className="px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
                  Human-Reviewed Incident ({report.verified_anomalies_count})
                </span>
                <span className="px-2.5 py-1 bg-amber-500/10 border border-amber-500/30 text-amber-300">
                  Pending Review ({report.pending_review_count})
                </span>
                <span className="px-2.5 py-1 bg-white/5 border border-white/20 text-white/60">
                  Dismissed Flags ({report.dismissed_flags_count})
                </span>
              </div>

              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Metric label="Enrolled" value={report.total_enrolled} />
                <Metric label="Attempts" value={report.total_attempts} />
                <Metric label="Active attempts" value={report.active_attempts} />
                <Metric label="Completed attempts" value={report.completed_attempts} />
                <Metric label="AI flags for review" value={report.ai_flags_count} />
                <Metric label="Pending human review" value={report.pending_review_count} />
                <Metric label="Human-verified anomalies" value={report.verified_anomalies_count} />
                <Metric label="Dismissed flags" value={report.dismissed_flags_count} />
                <Metric label="Appeals" value={report.appeals_count} />
                <Metric label="Upheld appeals" value={report.upheld_appeals_count} />
                <Metric label="Overturned appeals" value={report.overturned_appeals_count} />
              </dl>
              <p className="border-l-2 border-amber-300/60 pl-3 text-sm text-amber-100">{report.distinction_notice}</p>
            </section>
          )}
        </div>
      )}

      {/* ======================================================================
          TAB 2: GROUP SESSIONS ANALYTICS
      ====================================================================== */}
      {activeTab === "group_sessions" && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="glass-panel p-4 border border-white/10">
              <span className="text-white/40 block text-xs font-mono uppercase">Total Sessions</span>
              <span className="text-2xl font-bold font-mono text-white mt-1 block">{groupSessions.length}</span>
              <span className="text-[10px] text-white/50 font-mono">Institutional sittings</span>
            </div>
            <div className="glass-panel p-4 border border-white/10">
              <span className="text-white/40 block text-xs font-mono uppercase">Confirmed Duties</span>
              <span className="text-2xl font-bold font-mono text-emerald-400 mt-1 block">{acceptedCount}</span>
              <span className="text-[10px] text-emerald-400/80 font-mono">Accepted invigilators</span>
            </div>
            <div className="glass-panel p-4 border border-white/10">
              <span className="text-white/40 block text-xs font-mono uppercase">Completed Sittings</span>
              <span className="text-2xl font-bold font-mono text-white mt-1 block">{completedCount}</span>
              <span className="text-[10px] text-white/50 font-mono">Closed records</span>
            </div>
            <div className="glass-panel p-4 border border-white/10">
              <span className="text-white/40 block text-xs font-mono uppercase">Total Candidates</span>
              <span className="text-2xl font-bold font-mono text-blue-400 mt-1 block">{totalParticipants}</span>
              <span className="text-[10px] text-blue-300 font-mono">Enrolled students</span>
            </div>
          </div>

          <div className="glass-panel p-5 border-white/10 space-y-4">
            <h3 className="text-xs uppercase font-mono tracking-widest text-white/70">
              Institutional Examination Sessions Table
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs">
                <thead className="text-[10px] uppercase text-white/40 border-b border-white/10">
                  <tr>
                    <th className="pb-3">Session Code</th>
                    <th className="pb-3">Title / Course</th>
                    <th className="pb-3">Invigilator</th>
                    <th className="pb-3">Scheduled Start</th>
                    <th className="pb-3">Duration</th>
                    <th className="pb-3">Candidates</th>
                    <th className="pb-3">Duty Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {groupSessions.map((s) => (
                    <tr key={s.id} className="hover:bg-white/5 transition-colors">
                      <td className="py-3 font-bold text-blue-400">{s.session_code}</td>
                      <td className="py-3">
                        <div className="text-white font-bold">{s.title}</div>
                        <div className="text-[10px] text-white/40">{s.course_code} · {s.exam_title}</div>
                      </td>
                      <td className="py-3 text-white/80">{s.primary_invigilator_name}</td>
                      <td className="py-3 text-white/70">{s.scheduled_start ? new Date(s.scheduled_start).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "—"}</td>
                      <td className="py-3 text-white/70">{s.duration_minutes}m</td>
                      <td className="py-3 text-white/70">{s.participant_count} candidates</td>
                      <td className="py-3">
                        <span className="px-2 py-0.5 rounded text-[9px] uppercase border border-white/20 text-white/70">
                          {s.assignment_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          TAB 3: AI REPORT INTELLIGENCE & MULTIMODAL EXPORTS
      ====================================================================== */}
      {activeTab === "ai_15point" && (
        <div className="space-y-6">
          <section className="glass-panel p-5 border-white/10 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="text-xs uppercase font-mono tracking-widest text-white/70 block mb-1.5">
                  Select Target Session
                </label>
                <select
                  value={selectedSessionCode}
                  onChange={(e) => setSelectedSessionCode(e.target.value)}
                  className="w-full bg-black border border-white/20 p-2.5 text-white font-mono text-xs focus:outline-none focus:border-white/50"
                >
                  {groupSessions.map((s) => (
                    <option key={s.id} value={s.session_code}>
                      {s.session_code} — {s.title} ({s.course_code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs uppercase font-mono tracking-widest text-white/70 block mb-1.5">
                  AI Report Intelligence Engine Type
                </label>
                <select
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value as any)}
                  className="w-full bg-black border border-white/20 p-2.5 text-white font-mono text-xs focus:outline-none focus:border-white/50"
                >
                  <option value="15point">15-Point AI Intelligence Review (Full Invigilator Report)</option>
                  <option value="session_summary">Examination Session Summary</option>
                  <option value="student_activity">Student-wise Activity Summary</option>
                  <option value="suspicious_incidents">Suspicious Incident Summary</option>
                  <option value="alert_timeline">Alert Timeline & Status Summary</option>
                  <option value="institution_admin">Institution Administrative Summary</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                onClick={handleGenerateAiReport}
                disabled={generatingAiReport}
                className="px-4 py-2 bg-purple-600/30 hover:bg-purple-600/50 border border-purple-500 text-purple-200 text-xs uppercase tracking-widest font-bold flex items-center gap-2"
              >
                <RefreshCw className={`w-4 h-4 ${generatingAiReport ? "animate-spin" : ""}`} />
                {generatingAiReport ? "Synthesizing Report..." : "Generate AI Report"}
              </button>
              <a
                href={getReportCSVUrl(selectedSessionCode)}
                download
                className="px-4 py-2 bg-white/5 hover:bg-white/10 border border-white/20 text-white text-xs uppercase tracking-widest font-bold flex items-center gap-2"
              >
                <Download className="w-4 h-4" /> Download CSV
              </a>
            </div>

            {aiReportData && (
              <div className="space-y-4 pt-4 border-t border-white/10 font-mono text-xs">
                {/* AI Summary or Overview */}
                <div className="p-4 bg-purple-950/20 border border-purple-500/30 text-purple-200">
                  <h4 className="font-bold uppercase tracking-wider text-purple-300 mb-1">
                    AI Report Intelligence Synthesis
                  </h4>
                  <p className="text-xs leading-relaxed">
                    {aiReportData.ai_generated_summary ||
                      aiReportData.summary ||
                      aiReportData.overview ||
                      JSON.stringify(aiReportData.metrics || {}, null, 2)}
                  </p>
                </div>

                {/* Statutory notices and legal disclaimers */}
                {aiReportData.distinction_notice && (
                  <div className="p-3 bg-blue-950/20 border border-blue-500/30 text-blue-300 text-[11px]">
                    <strong className="block text-blue-200 uppercase mb-0.5">Distinction Notice:</strong>
                    {aiReportData.distinction_notice}
                  </div>
                )}
                {aiReportData.legal_disclaimer && (
                  <div className="p-3 bg-amber-950/20 border border-amber-500/30 text-amber-300 text-[11px]">
                    <strong className="block text-amber-200 uppercase mb-0.5">Legal Disclaimer:</strong>
                    {aiReportData.legal_disclaimer}
                  </div>
                )}

                {/* Metrics Breakdown */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {aiReportData.identity_verification && (
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Identity Verification</span>
                      <span className="text-emerald-400 font-bold">{aiReportData.identity_verification?.status}</span>
                    </div>
                  )}
                  {aiReportData.face_presence && (
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Face Presence Tracking</span>
                      <span className="text-white font-bold">{aiReportData.face_presence?.tracking_rate_percent}%</span>
                    </div>
                  )}
                  {aiReportData.phone_detection && (
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Cell Phone Detection</span>
                      <span className={aiReportData.phone_detection?.detected ? "text-red-400 font-bold" : "text-white"}>
                        {aiReportData.phone_detection?.detected ? "FLAGGED" : "None detected"}
                      </span>
                    </div>
                  )}
                  {aiReportData.gaze_monitoring && (
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Gaze Monitoring Screen Focus</span>
                      <span className="text-white font-bold">{aiReportData.gaze_monitoring?.screen_focus_percent}%</span>
                    </div>
                  )}
                  {aiReportData.total_alerts !== undefined && (
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Total Alerts</span>
                      <span className="text-amber-400 font-bold">{aiReportData.total_alerts}</span>
                    </div>
                  )}
                  {aiReportData.total_students !== undefined && (
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Total Enrolled Students</span>
                      <span className="text-blue-300 font-bold">{aiReportData.total_students}</span>
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="border border-white/15 p-4">
      <dt className="text-sm text-white/70">{label}</dt>
      <dd className="mt-2 text-2xl font-semibold">{value}</dd>
    </div>
  );
}
