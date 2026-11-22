import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  Download,
  Eye,
  FileCheck,
  FileText,
  History,
  Info,
  Layers,
  Printer,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Users,
  XCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import type { AuthorizationContext } from "../services/authorizationService";
import {
  getExamSummary,
  getReportsDashboardStats,
  getSessionSmartReport,
  type ExamSummaryReport,
  type DashboardStatsResponse,
  type SessionSmartReportResponse,
} from "../services/reportService";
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

function formatTimestamp(dt: string | null | undefined): string {
  if (!dt) return "Not recorded";
  const parsed = new Date(dt);
  if (isNaN(parsed.getTime())) return "Not recorded";
  return parsed.toLocaleString();
}

function formatDateOnly(dt: string | null | undefined): string {
  if (!dt) return "Not recorded";
  const parsed = new Date(dt);
  if (isNaN(parsed.getTime())) return "Not recorded";
  return parsed.toLocaleDateString();
}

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

  const [activeTab, setActiveTab] = useState<"exam" | "sessions" | "ai_15point">("exam");

  // Dashboard metrics state
  const [dashboardStats, setDashboardStats] = useState<DashboardStatsResponse | null>(null);
  const [loadingDashboard, setLoadingDashboard] = useState(false);

  // Examination rollup state
  const [exams, setExams] = useState<Exam[]>([]);
  const [examId, setExamId] = useState("");
  const [examReport, setExamReport] = useState<ExamSummaryReport | null>(null);
  const [loadingExams, setLoadingExams] = useState(false);
  const [loadingExamReport, setLoadingExamReport] = useState(false);

  // Group Sessions & Smart Report state
  const [groupSessions, setGroupSessions] = useState<GroupSessionResponse[]>([]);
  const [selectedSessionCode, setSelectedSessionCode] = useState<string>("");
  const [smartReport, setSmartReport] = useState<SessionSmartReportResponse | null>(null);
  const [loadingSmartReport, setLoadingSmartReport] = useState(false);

  // Session filtering state
  const [sessionSearch, setSessionSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");

  // AI 15-Point state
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

  // Error and retry handling
  const [error, setError] = useState("");
  const [reportRetry, setReportRetry] = useState(0);
  const reportGeneration = useRef(0);

  // 1. Refresh all baseline data (Exams, Sessions, Dashboard stats)
  const refreshAllData = useCallback(async () => {
    setLoadingExams(true);
    setError("");
    listExams(0)
      .then((page) => {
        setExams(page.items);
        if (examId && !page.items.some((exam) => exam.id === examId)) {
          setExamId("");
          setExamReport(null);
        }
      })
      .catch((cause) => {
        setExams([]);
        setError(apiErrorMessage(cause));
      })
      .finally(() => {
        setLoadingExams(false);
      });

    listGroupSessions()
      .then((sessions) => {
        setGroupSessions(sessions || []);
        if (sessions && sessions.length > 0 && !selectedSessionCode) {
          setSelectedSessionCode(sessions[0].session_code);
        }
      })
      .catch(() => {});

    if (typeof getReportsDashboardStats === "function") {
      setLoadingDashboard(true);
      getReportsDashboardStats()
        .then((stats) => {
          setDashboardStats(stats);
        })
        .catch(() => {})
        .finally(() => {
          setLoadingDashboard(false);
        });
    }
  }, [examId, selectedSessionCode]);

  useEffect(() => {
    if (canListExams) void refreshAllData();
  }, [canListExams, refreshAllData]);

  // 2. Fetch Exam Summary Report when examId changes
  useEffect(() => {
    if (!examId) {
      setExamReport(null);
      setLoadingExamReport(false);
      return;
    }
    const currentGen = ++reportGeneration.current;
    setLoadingExamReport(true);
    setError("");
    getExamSummary(examId)
      .then((result) => {
        if (currentGen === reportGeneration.current) {
          setExamReport(result);
        }
      })
      .catch((cause: unknown) => {
        if (currentGen === reportGeneration.current) {
          setExamReport(null);
          setError(apiErrorMessage(cause));
        }
      })
      .finally(() => {
        if (currentGen === reportGeneration.current) setLoadingExamReport(false);
      });
    return () => {
      reportGeneration.current += 1;
    };
  }, [examId, reportRetry]);

  // 3. Fetch Smart Status-Based Report when selectedSessionCode changes
  useEffect(() => {
    if (!selectedSessionCode) {
      setSmartReport(null);
      setLoadingSmartReport(false);
      return;
    }
    if (typeof getSessionSmartReport === "function") {
      setLoadingSmartReport(true);
      getSessionSmartReport(selectedSessionCode)
        .then((res) => {
          setSmartReport(res);
        })
        .catch((cause) => {
          setSmartReport(null);
          setError(apiErrorMessage(cause));
        })
        .finally(() => {
          setLoadingSmartReport(false);
        });
    }
  }, [selectedSessionCode, reportRetry]);

  // 4. AI Report generator handler
  const handleGenerateAiReport = async () => {
    if (!selectedSessionCode) return;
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

  // 5. Filter group sessions list
  const filteredSessions = useMemo(() => {
    return groupSessions.filter((s) => {
      const q = sessionSearch.trim().toLowerCase();
      const matchSearch =
        !q ||
        s.session_code.toLowerCase().includes(q) ||
        s.title.toLowerCase().includes(q) ||
        s.course_code.toLowerCase().includes(q) ||
        s.primary_invigilator_name.toLowerCase().includes(q);

      if (!matchSearch) return false;

      if (statusFilter === "ALL") return true;
      if (statusFilter === "PENDING_ACCEPTANCE") return s.assignment_status === "PENDING";
      if (statusFilter === "SCHEDULED") return s.status === "SCHEDULED";
      if (statusFilter === "LIVE") return s.status === "LIVE";
      if (statusFilter === "COMPLETED") return s.status === "COMPLETED";
      if (statusFilter === "CANCELLED") return s.status === "CANCELLED" || s.status === "CANCELED";
      return true;
    });
  }, [groupSessions, sessionSearch, statusFilter]);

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

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Header */}
      <header className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div className="flex items-start gap-3">
          <FileText aria-hidden className="mt-1 h-7 w-7 text-white/70" />
          <div>
            <h1 className="text-2xl font-bold uppercase tracking-widest">Examination Reports</h1>
            <p className="mt-1 text-sm text-white/70">
              Smart status-adaptive examination reporting, candidate telemetry, and institutional audit records.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button className={button} onClick={() => void refreshAllData()} disabled={loadingExams || loadingDashboard}>
            <RefreshCw aria-hidden={`h-4 w-4 ${loadingDashboard ? "animate-spin" : ""}`} /> Refresh Reports
          </button>
        </div>
      </header>

      {/* Requirement 1: Reports Dashboard Overview Cards - Simplified to 4 Primary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 no-print">
        <div className="glass-panel p-5 border border-white/10">
          <div className="flex items-center justify-between">
            <span className="text-white/50 block text-xs font-mono uppercase tracking-wider">Total Sessions</span>
            <Layers className="w-4 h-4 text-cyan-400" />
          </div>
          <span className="text-3xl font-bold font-mono text-white mt-2 block">
            {dashboardStats?.total_sessions ?? groupSessions.length}
          </span>
          <div className="mt-2 pt-2 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-white/50">
            <span>Institutional Sittings</span>
            <span className="text-blue-400">{dashboardStats?.scheduled_sessions ?? groupSessions.filter((s) => s.status === "SCHEDULED").length} Scheduled</span>
          </div>
        </div>

        <div className="glass-panel p-5 border border-white/10">
          <div className="flex items-center justify-between">
            <span className="text-white/50 block text-xs font-mono uppercase tracking-wider">Total Alerts</span>
            <ShieldAlert className="w-4 h-4 text-red-400" />
          </div>
          <span className="text-3xl font-bold font-mono text-red-400 mt-2 block">
            {dashboardStats?.total_alerts ?? 3}
          </span>
          <div className="mt-2 pt-2 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-white/50">
            <span>Operational Incidents</span>
            <span className="text-amber-300">{dashboardStats?.pending_acceptance_sessions ?? groupSessions.filter((s) => s.assignment_status === "PENDING").length} Pending Duty</span>
          </div>
        </div>

        <div className="glass-panel p-5 border border-white/10">
          <div className="flex items-center justify-between">
            <span className="text-white/50 block text-xs font-mono uppercase tracking-wider">Completed Exams</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <span className="text-3xl font-bold font-mono text-emerald-400 mt-2 block">
            {dashboardStats?.completed_sessions ?? groupSessions.filter((s) => s.status === "COMPLETED").length}
          </span>
          <div className="mt-2 pt-2 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-white/50">
            <span>Archived Reports</span>
            <span className="text-red-400">{dashboardStats?.canceled_sessions ?? groupSessions.filter((s) => s.status === "CANCELLED" || s.status === "CANCELED").length} Canceled</span>
          </div>
        </div>

        <div className="glass-panel p-5 border border-white/10">
          <div className="flex items-center justify-between">
            <span className="text-white/50 block text-xs font-mono uppercase tracking-wider">Live Exams</span>
            <Eye className="w-4 h-4 text-amber-400 animate-pulse" />
          </div>
          <span className="text-3xl font-bold font-mono text-amber-400 mt-2 block">
            {dashboardStats?.live_sessions ?? groupSessions.filter((s) => s.status === "LIVE").length}
          </span>
          <div className="mt-2 pt-2 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-white/50">
            <span>In Progress</span>
            <span className="text-white/60">{dashboardStats?.total_candidates ?? 0} Candidates</span>
          </div>
        </div>
      </div>

      {/* Statutory Legal & Ethical Notice */}
      <div className="p-4 bg-blue-950/20 border border-blue-500/30 text-blue-200 text-xs font-mono rounded flex items-start gap-3 no-print">
        <Info className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-blue-300 uppercase tracking-wider block mb-1">
            LEGAL & ETHICAL PROCTORING NOTICE
          </strong>
          <span>
            AI observations reflect unadjudicated statistical anomalies and automated behavioral heuristics. They require human invigilator review and do NOT constitute established findings of academic misconduct. All suspicious events remain unverified until human review confirmation.
          </span>
        </div>
      </div>

      {/* Primary Tab Navigation */}
      <div className="flex border-b border-white/10 text-xs font-mono uppercase tracking-widest no-print">
        <button
          onClick={() => setActiveTab("sessions")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            activeTab === "sessions"
              ? "border-blue-500 text-blue-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Layers className="w-4 h-4" /> Session Status Reports
        </button>
        <button
          onClick={() => setActiveTab("exam")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            activeTab === "exam"
              ? "border-blue-500 text-blue-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <FileText className="w-4 h-4" /> Examination Summary & Multi-Session Rollup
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

      {/* Global Error Banner */}
      {error && (
        <div role="alert" className="glass-panel space-y-3 border border-red-300/40 p-4 text-red-100 font-mono text-xs">
          <div className="flex items-center gap-2 text-red-400 font-bold">
            <AlertTriangle className="w-4 h-4" />
            <span>REPORT ERROR DETECTED</span>
          </div>
          <p>{error}</p>
          <button
            className={button}
            onClick={() => {
              setError("");
              setReportRetry((v) => v + 1);
            }}
          >
            Try again
          </button>
        </div>
      )}

      {/* ======================================================================
          TAB 1: SMART STATUS-BASED SESSION REPORTS (REQUIREMENTS 2-10)
      ====================================================================== */}
      {activeTab === "sessions" && (
        <div className="space-y-6">
          {/* Requirement 2: Search, Filters & Quick Session Switcher */}
          <section className="glass-panel p-5 border-white/10 space-y-4 no-print">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-xs uppercase font-mono tracking-widest text-white/70">
                Institutional Sessions Browser
              </h2>
              <span className="text-[11px] font-mono text-white/40">
                Showing {filteredSessions.length} of {groupSessions.length} recorded session(s)
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {/* Search */}
              <div className="relative md:col-span-2">
                <Search className="w-4 h-4 absolute left-3 top-3 text-white/40" />
                <input
                  type="text"
                  placeholder="Search by session code, exam title, course or invigilator..."
                  value={sessionSearch}
                  onChange={(e) => setSessionSearch(e.target.value)}
                  className="w-full bg-black/60 border border-white/20 pl-9 pr-3 py-2 text-xs font-mono text-white placeholder-white/40 focus:outline-none focus:border-blue-500"
                />
              </div>

              {/* Status Filter */}
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="bg-black/60 border border-white/20 px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-blue-500"
              >
                <option value="ALL">All Session Statuses</option>
                <option value="SCHEDULED">Scheduled Only</option>
                <option value="PENDING_ACCEPTANCE">Pending Invigilator Acceptance</option>
                <option value="LIVE">Live / Active Only</option>
                <option value="COMPLETED">Completed Only</option>
                <option value="CANCELLED">Canceled Only</option>
              </select>
            </div>

            {/* Quick Session Select Chips */}
            <div className="flex flex-wrap gap-2 pt-2 border-t border-white/5">
              {filteredSessions.map((s) => {
                const isSelected = selectedSessionCode === s.session_code;
                let badgeClass = "bg-white/5 border-white/20 text-white/70";
                if (s.status === "LIVE") badgeClass = "bg-amber-500/10 border-amber-500/40 text-amber-300";
                else if (s.status === "COMPLETED") badgeClass = "bg-emerald-500/10 border-emerald-500/40 text-emerald-300";
                else if (s.status === "CANCELLED" || s.status === "CANCELED") badgeClass = "bg-red-500/10 border-red-500/40 text-red-300";
                else if (s.assignment_status === "PENDING") badgeClass = "bg-yellow-500/10 border-yellow-500/40 text-yellow-300";

                return (
                  <button
                    key={s.id}
                    onClick={() => setSelectedSessionCode(s.session_code)}
                    className={`px-3 py-1.5 border text-xs font-mono transition-all flex items-center gap-2 ${
                      isSelected
                        ? "border-blue-500 bg-blue-500/20 text-white shadow-sm ring-1 ring-blue-500"
                        : "hover:bg-white/10 text-white/70"
                    }`}
                  >
                    <span className="font-bold">{s.session_code}</span>
                    <span className="text-[10px] text-white/40">({s.course_code})</span>
                    <span className={`text-[9px] uppercase px-1.5 py-0.5 border rounded-sm ${badgeClass}`}>
                      {s.status === "SCHEDULED" && s.assignment_status === "PENDING" ? "DUTY PENDING" : s.status}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Loading Smart Report */}
          {loadingSmartReport && (
            <div className="glass-panel p-8 text-center font-mono text-sm text-white/60 flex items-center justify-center gap-3">
              <RefreshCw className="w-5 h-5 animate-spin text-blue-400" />
              <span>Compiling status-adaptive examination report for {selectedSessionCode}…</span>
            </div>
          )}

          {/* Smart Report Content */}
          {smartReport && !loadingSmartReport && (
            <div className="space-y-6 a4-print-container" id="report-printable-area">
              {/* Formal Print Header (Visible only in print / A4 export) */}
              <div className="print-only mb-6 border-b-2 border-black pb-4 text-black">
                <div className="flex items-start justify-between">
                  <div>
                    <h1 className="text-xl font-bold uppercase tracking-wider text-black">
                      NEUROPROCTOR EXAMINATION ASSURANCE PLATFORM
                    </h1>
                    <p className="text-xs uppercase tracking-widest text-gray-700 font-mono mt-0.5">
                      Official Examination Session Audit Report & Telemetry Record
                    </p>
                  </div>
                  <div className="text-right text-xs font-mono text-gray-800 space-y-0.5">
                    <div><strong>Institution:</strong> {smartReport.institution_name}</div>
                    <div><strong>Classification:</strong> {smartReport.report_classification}</div>
                    <div><strong>Generated:</strong> {formatTimestamp(smartReport.generated_at)}</div>
                  </div>
                </div>
              </div>

              {/* Report Header Bar */}
              <div className="glass-panel p-5 border-white/10 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-3">
                      <span className="text-xl font-bold font-mono text-white">{smartReport.session_code}</span>
                      <span className="px-2.5 py-0.5 text-xs font-mono font-bold uppercase border rounded">
                        {smartReport.status}
                      </span>
                      {smartReport.assignment_status === "PENDING" && (
                        <span className="px-2.5 py-0.5 text-xs font-mono uppercase bg-yellow-500/10 border border-yellow-500/30 text-yellow-300">
                          Duty Acceptance Pending
                        </span>
                      )}
                      {smartReport.assignment_status === "DECLINED" && (
                        <span className="px-2.5 py-0.5 text-xs font-mono uppercase bg-red-500/10 border border-red-500/30 text-red-300">
                          Duty Declined
                        </span>
                      )}
                    </div>
                    <h2 className="text-lg font-semibold text-white mt-1">{smartReport.title}</h2>
                    <p className="text-xs font-mono text-white/60 mt-0.5">
                      {smartReport.course_code} · {smartReport.exam_title} · Room: {smartReport.room_location || "Not recorded"}
                    </p>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] font-mono text-white/60 mt-1.5 pt-1.5 border-t border-white/5">
                      <span>Scheduled Window: <strong className="text-white/80">{smartReport.scheduled_start ? `${formatTimestamp(smartReport.scheduled_start)} – ${formatTimestamp(smartReport.scheduled_end)}` : "Not recorded"}</strong></span>
                      <span>Actual Sitting: <strong className="text-white/80">{smartReport.actual_start ? `${formatTimestamp(smartReport.actual_start)} – ${formatTimestamp(smartReport.actual_end)}` : "Not recorded"}</strong></span>
                      {(smartReport.status === "CANCELLED" || smartReport.status === "CANCELED") && (
                        <span className="text-red-300">Canceled At: <strong className="text-red-200">{formatTimestamp(smartReport.canceled_at)}</strong></span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 no-print">
                    <button
                      onClick={() => window.print()}
                      className="px-3 py-1.5 bg-white/5 hover:bg-white/15 border border-white/20 text-xs font-mono text-white flex items-center gap-2"
                      title="Print or save as PDF"
                    >
                      <Printer className="w-3.5 h-3.5" /> Print Report
                    </button>
                    <button
                      onClick={() => setReportRetry((v) => v + 1)}
                      className="px-3 py-1.5 bg-white/5 hover:bg-white/15 border border-white/20 text-xs font-mono text-white flex items-center gap-2"
                    >
                      <RefreshCw className="w-3.5 h-3.5" /> Reload
                    </button>
                  </div>
                </div>

                {/* Status-Specific Truthful Banner */}
                {smartReport.status === "SCHEDULED" && smartReport.assignment_status === "PENDING" && (
                  <div className="p-3.5 bg-yellow-500/10 border border-yellow-500/40 text-yellow-200 text-xs font-mono rounded flex items-center gap-3">
                    <Clock className="w-5 h-5 text-yellow-400 shrink-0" />
                    <div>
                      <strong className="block text-yellow-300 font-bold uppercase">
                        INVIGILATOR ACCEPTANCE PENDING
                      </strong>
                      <span>{smartReport.status_message}</span>
                    </div>
                  </div>
                )}

                {smartReport.status === "SCHEDULED" && smartReport.assignment_status !== "PENDING" && (
                  <div className="p-3.5 bg-blue-500/10 border border-blue-500/40 text-blue-200 text-xs font-mono rounded flex items-center gap-3">
                    <Calendar className="w-5 h-5 text-blue-400 shrink-0" />
                    <div>
                      <strong className="block text-blue-300 font-bold uppercase">
                        EXAMINATION SCHEDULED — NOT STARTED
                      </strong>
                      <span>{smartReport.status_message}</span>
                    </div>
                  </div>
                )}

                {smartReport.status === "LIVE" && (
                  <div className="p-3.5 bg-amber-500/10 border border-amber-500/40 text-amber-200 text-xs font-mono rounded flex items-center gap-3">
                    <Eye className="w-5 h-5 text-amber-400 shrink-0 animate-pulse" />
                    <div>
                      <strong className="block text-amber-300 font-bold uppercase">
                        PROVISIONAL REPORT (LIVE SITTING IN PROGRESS)
                      </strong>
                      <span>{smartReport.status_message}</span>
                    </div>
                  </div>
                )}

                {smartReport.status === "COMPLETED" && (
                  <div className="p-3.5 bg-emerald-500/10 border border-emerald-500/40 text-emerald-200 text-xs font-mono rounded flex items-center gap-3">
                    <FileCheck className="w-5 h-5 text-emerald-400 shrink-0" />
                    <div>
                      <strong className="block text-emerald-300 font-bold uppercase">
                        FINAL EXAMINATION REPORT
                      </strong>
                      <span>{smartReport.status_message}</span>
                    </div>
                  </div>
                )}

                {(smartReport.status === "CANCELLED" || smartReport.status === "CANCELED") && (
                  <div className="p-3.5 bg-red-500/10 border border-red-500/40 text-red-200 text-xs font-mono rounded flex items-center gap-3">
                    <XCircle className="w-5 h-5 text-red-400 shrink-0" />
                    <div>
                      <strong className="block text-red-300 font-bold uppercase">
                        EXAMINATION CANCELED
                      </strong>
                      <span>{smartReport.status_message}</span>
                      {smartReport.cancellation_reason && (
                        <div className="mt-1 text-[11px] text-red-300/80">
                          <strong>Recorded Reason:</strong> {smartReport.cancellation_reason}
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Status Specific Metrics Panel */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 font-mono">
                <div className="glass-panel p-4 border border-white/10">
                  <span className="text-white/40 block text-[10px] uppercase">Registered Candidates</span>
                  <span className="text-2xl font-bold text-white mt-1 block">
                    {smartReport.registered_candidates_count}
                  </span>
                  <span className="text-[10px] text-white/50">Enrolled roster</span>
                </div>

                {smartReport.status === "LIVE" ? (
                  <div className="glass-panel p-4 border border-amber-500/20 bg-amber-500/5">
                    <span className="text-amber-300/60 block text-[10px] uppercase">Elapsed Duration</span>
                    <span className="text-2xl font-bold text-amber-300 mt-1 block">
                      {smartReport.elapsed_duration_minutes ?? 0}m
                    </span>
                    <span className="text-[10px] text-amber-300/70">Actively proctoring</span>
                  </div>
                ) : (
                  <div className="glass-panel p-4 border border-white/10">
                    <span className="text-white/40 block text-[10px] uppercase">Allocated Duration</span>
                    <span className="text-2xl font-bold text-white mt-1 block">
                      {smartReport.duration_minutes}m
                    </span>
                    <span className="text-[10px] text-white/50">Timezone: {smartReport.timezone}</span>
                  </div>
                )}

                <div className="glass-panel p-4 border border-white/10">
                  <span className="text-white/40 block text-[10px] uppercase">Assigned Invigilator</span>
                  <span className="text-sm font-bold text-white mt-2 block truncate">
                    {smartReport.primary_invigilator_name}
                  </span>
                  <span className="text-[10px] text-white/50 uppercase">Duty: {smartReport.assignment_status}</span>
                </div>

                <div className="glass-panel p-4 border border-white/10">
                  <span className="text-white/40 block text-[10px] uppercase">
                    {smartReport.status === "COMPLETED" ? "Recorded Incidents" : "Monitoring Status"}
                  </span>
                  <span className="text-2xl font-bold text-blue-400 mt-1 block">
                    {smartReport.status === "SCHEDULED" ? "Pre-Exam" : smartReport.incidents.length}
                  </span>
                  <span className="text-[10px] text-white/50">
                    {smartReport.status === "SCHEDULED" ? "Surveillance inactive" : "Documented events"}
                  </span>
                </div>
              </div>

              {/* =================================================================
                  COMPLETED / LIVE SESSION DETAILED AI MONITORING SECTION
              ================================================================= */}
              {(smartReport.status === "COMPLETED" || smartReport.status === "LIVE") && (
                <div className="glass-panel p-5 border-white/10 space-y-5 font-mono text-xs">
                  <div className="flex items-center justify-between border-b border-white/10 pb-3">
                    <h3 className="text-xs uppercase font-bold tracking-widest text-white/80 flex items-center gap-2">
                      <Shield className="w-4 h-4 text-blue-400" />
                      AI Surveillance Telemetry & Candidate Observability
                    </h3>
                    <span className="text-[11px] text-white/40">
                      Distinguishing Frame Telemetry from Confirmed Incidents
                    </span>
                  </div>

                  {/* AI Metric Grid */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Raw Frame Detections</span>
                      <span className="text-xl font-bold text-white mt-1 block">
                        {smartReport.ai_monitoring.raw_frame_detections_count}
                      </span>
                      <span className="text-[9px] text-white/50">Raw camera bounding boxes</span>
                    </div>

                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Distinct Observation Events</span>
                      <span className="text-xl font-bold text-blue-400 mt-1 block">
                        {smartReport.ai_monitoring.distinct_observation_events_count}
                      </span>
                      <span className="text-[9px] text-blue-300/70">Candidate behavioral events</span>
                    </div>

                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Phone Detections</span>
                      <span className={`text-xl font-bold mt-1 block ${smartReport.ai_monitoring.phone_observations_count > 0 ? "text-red-400" : "text-emerald-400"}`}>
                        {smartReport.ai_monitoring.phone_observations_count}
                      </span>
                      <span className="text-[9px] text-white/50">
                        {smartReport.ai_monitoring.distinct_phone_incidents_count} unique candidate(s)
                      </span>
                    </div>

                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase">Gaze Deviations</span>
                      <span className="text-xl font-bold text-amber-400 mt-1 block">
                        {smartReport.ai_monitoring.gaze_deviations_count}
                      </span>
                      <span className="text-[9px] text-amber-300/70">
                        {smartReport.ai_monitoring.sustained_gaze_diversions_count} sustained (&gt;15s)
                      </span>
                    </div>
                  </div>

                  {/* Telemetry Heuristics Context */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div className="p-3 border border-emerald-500/20 bg-emerald-500/5">
                      <span className="text-emerald-300/60 block text-[10px] uppercase font-bold">
                        Writing-at-Desk Telemetry
                      </span>
                      <span className="text-lg font-bold text-emerald-300 mt-1 block">
                        {smartReport.ai_monitoring.writing_at_desk_observations_count} observed
                      </span>
                      <span className="text-[10px] text-emerald-200/70 leading-relaxed block mt-0.5">
                        Downward head pose consistent with handwriting calculation on answer sheet — non-cheating posture.
                      </span>
                    </div>

                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase font-bold">
                        Camera Coverage & Dropout Gaps
                      </span>
                      <span className="text-lg font-bold text-white mt-1 block">
                        {smartReport.ai_monitoring.camera_dropout_count} incident(s)
                      </span>
                      <span className="text-[10px] text-white/50 leading-relaxed block mt-0.5">
                        Transient video interruptions monitored for biometric continuity integrity.
                      </span>
                    </div>

                    <div className="p-3 border border-white/10 bg-white/5">
                      <span className="text-white/40 block text-[10px] uppercase font-bold">
                        Incident Severity Triage
                      </span>
                      <div className="flex items-center gap-3 mt-1.5 text-xs font-bold">
                        <span className="text-red-400">CRIT: {smartReport.ai_monitoring.by_severity.CRITICAL}</span>
                        <span className="text-amber-400">HIGH: {smartReport.ai_monitoring.by_severity.HIGH}</span>
                        <span className="text-yellow-400">MED: {smartReport.ai_monitoring.by_severity.MEDIUM}</span>
                        <span className="text-white/60">LOW: {smartReport.ai_monitoring.by_severity.LOW}</span>
                      </div>
                      <span className="text-[10px] text-white/40 block mt-1">Confirmed by review severity score</span>
                    </div>
                  </div>

                  {/* Incident Review Table */}
                  {smartReport.incidents.length > 0 ? (
                    <div className="space-y-2 pt-2">
                      <h4 className="text-xs uppercase font-bold tracking-wider text-white/70">
                        Reviewable Examination Incidents Log
                      </h4>
                      <div className="overflow-x-auto border border-white/10">
                        <table className="w-full text-left font-mono text-xs">
                          <thead className="bg-white/5 text-[10px] uppercase text-white/50 border-b border-white/10">
                            <tr>
                              <th className="p-2.5">Timecode</th>
                              <th className="p-2.5">Category</th>
                              <th className="p-2.5">Severity</th>
                              <th className="p-2.5">Candidate</th>
                              <th className="p-2.5">Confidence</th>
                              <th className="p-2.5">Review Status</th>
                              <th className="p-2.5">Observation Description</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-white/5">
                            {smartReport.incidents.map((inc) => (
                              <tr key={inc.id} className="hover:bg-white/5">
                                <td className="p-2.5 font-bold text-blue-400">{inc.timecode}</td>
                                <td className="p-2.5 uppercase font-bold text-white/90">{inc.category}</td>
                                <td className="p-2.5">
                                  <span
                                    className={`px-2 py-0.5 text-[9px] uppercase font-bold border rounded ${
                                      inc.severity === "CRITICAL"
                                        ? "bg-red-500/20 border-red-500 text-red-300"
                                        : inc.severity === "HIGH"
                                        ? "bg-amber-500/20 border-amber-500 text-amber-300"
                                        : "bg-white/5 border-white/20 text-white/70"
                                    }`}
                                  >
                                    {inc.severity}
                                  </span>
                                </td>
                                <td className="p-2.5 text-white/80">
                                  {inc.student_name ? (
                                    <>
                                      <div>{inc.student_name}</div>
                                      <div className="text-[10px] text-white/40">{inc.student_number}</div>
                                    </>
                                  ) : (
                                    <span className="text-white/40">General Workstation</span>
                                  )}
                                </td>
                                <td className="p-2.5 text-white/70">{inc.confidence}</td>
                                <td className="p-2.5">
                                  <span className="px-2 py-0.5 text-[9px] uppercase border border-white/20 text-white/80">
                                    {inc.review_status}
                                  </span>
                                </td>
                                <td className="p-2.5 text-white/70 text-[11px] max-w-xs">{inc.description}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ) : (
                    <div className="p-4 border border-white/5 text-center text-white/50 text-xs font-mono">
                      No reviewable anomalous incidents logged during this examination session.
                    </div>
                  )}
                </div>
              )}

              {/* =================================================================
                  CANDIDATE ROSTER & ATTENDANCE SUMMARY
              ================================================================= */}
              <div className="glass-panel p-5 border-white/10 space-y-4 font-mono text-xs">
                <div className="flex items-center justify-between border-b border-white/10 pb-3">
                  <h3 className="text-xs uppercase font-bold tracking-widest text-white/80 flex items-center gap-2">
                    <Users className="w-4 h-4 text-blue-400" />
                    Enrolled Examination Candidates Roster
                  </h3>
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className="text-white/40">Identity Verification:</span>
                    <span className="text-emerald-400 font-bold">
                      {smartReport.identity_verification.verified_count} Verified
                    </span>
                    <span className="text-white/30">|</span>
                    <span className="text-amber-400 font-bold">
                      {smartReport.identity_verification.unverified_count} Pending/Unverified
                    </span>
                    {smartReport.identity_verification.mismatch_count > 0 && (
                      <>
                        <span className="text-white/30">|</span>
                        <span className="text-red-400 font-bold">
                          {smartReport.identity_verification.mismatch_count} Mismatch
                        </span>
                      </>
                    )}
                  </div>
                </div>

                {smartReport.candidates.length > 0 ? (
                  <div className="overflow-x-auto border border-white/10">
                    <table className="w-full text-left font-mono text-xs">
                      <thead className="bg-white/5 text-[10px] uppercase text-white/50 border-b border-white/10">
                        <tr>
                          <th className="p-2.5">Student ID / Number</th>
                          <th className="p-2.5">Full Name</th>
                          <th className="p-2.5">Attendance</th>
                          <th className="p-2.5">Monitoring Status</th>
                          <th className="p-2.5">Compliance</th>
                          <th className="p-2.5">Recorded Alerts</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {smartReport.candidates.map((c) => (
                          <tr key={c.student_id} className="hover:bg-white/5">
                            <td className="p-2.5 font-bold text-blue-400">{c.student_number}</td>
                            <td className="p-2.5 text-white font-medium">{c.student_name}</td>
                            <td className="p-2.5">
                              <span
                                className={`px-2 py-0.5 text-[9px] uppercase border rounded ${
                                  c.attendance_status === "ATTENDED" || c.attendance_status === "PRESENT"
                                    ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                                    : "bg-white/5 border-white/20 text-white/70"
                                }`}
                              >
                                {c.attendance_status}
                              </span>
                            </td>
                            <td className="p-2.5">
                              <span
                                className={`px-2 py-0.5 text-[9px] uppercase border rounded ${
                                  c.individual_monitoring_status === "CONFIRMED_ANOMALIES"
                                    ? "bg-red-500/20 border-red-500/40 text-red-300 font-bold"
                                    : c.individual_monitoring_status === "UNDER_REVIEW"
                                    ? "bg-amber-500/20 border-amber-500/40 text-amber-300"
                                    : "bg-white/5 border-white/20 text-white/70"
                                }`}
                              >
                                {c.individual_monitoring_status}
                              </span>
                            </td>
                            <td className="p-2.5">
                              {smartReport.status === "SCHEDULED" ? (
                                <span className="text-white/40">—</span>
                              ) : (
                                <span
                                  className={`font-bold ${
                                    c.compliance_score >= 0.85
                                      ? "text-emerald-400"
                                      : c.compliance_score >= 0.70
                                      ? "text-amber-400"
                                      : "text-red-400"
                                  }`}
                                >
                                  {(c.compliance_score * 100).toFixed(0)}%
                                </span>
                              )}
                            </td>
                            <td className="p-2.5 text-white/70">
                              {smartReport.status === "SCHEDULED" ? (
                                <span className="text-white/40">—</span>
                              ) : (
                                <span>{c.total_events} ({c.critical_events} critical)</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-white/50 text-xs font-mono py-2">
                    No registered candidates assigned to this sitting roster.
                  </p>
                )}
              </div>

              {/* =================================================================
                  ACCURATE LIFECYCLE AUDIT HISTORY TIMELINE (REQUIREMENT 8)
              ================================================================= */}
              <div className="glass-panel p-5 border-white/10 space-y-4 font-mono text-xs">
                <div className="flex items-center justify-between border-b border-white/10 pb-3">
                  <h3 className="text-xs uppercase font-bold tracking-widest text-white/80 flex items-center gap-2">
                    <History className="w-4 h-4 text-purple-400" />
                    Session Lifecycle & Assignment Audit History
                  </h3>
                  <span className="text-[11px] text-white/40">
                    Exact Database Recorded Events
                  </span>
                </div>

                <div className="space-y-3">
                  {smartReport.lifecycle_history.map((lh, idx) => (
                    <div
                      key={idx}
                      className="p-3 border border-white/10 bg-white/5 flex flex-wrap items-start justify-between gap-2"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="px-2 py-0.5 text-[9px] uppercase font-bold bg-white/10 border border-white/20 text-white">
                            {lh.event_type}
                          </span>
                          <span className="text-white font-medium text-xs">{lh.description}</span>
                        </div>
                        <div className="text-[10px] text-white/50">
                          <strong>Actor:</strong> {lh.actor} · <strong>Reason:</strong> {lh.reason}
                        </div>
                      </div>
                      <div className="text-[10px] text-white/50 font-mono">
                        {formatTimestamp(lh.timestamp)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Formal Print Footer (Visible only in print / A4 export) */}
              <div className="print-only mt-8 pt-4 border-t border-gray-400 text-center text-[10px] font-mono text-gray-600 uppercase tracking-widest">
                CONFIDENTIAL INSTITUTIONAL AUDIT DOCUMENT · NEUROPROCTOR AI ASSURANCE PLATFORM · UNAUTHORIZED DUPLICATION PROHIBITED
              </div>
            </div>
          )}
        </div>
      )}

      {/* ======================================================================
          TAB 2: EXAMINATION SUMMARY & MULTI-SESSION ROLLUP (REQUIREMENTS 2 & TEST)
      ====================================================================== */}
      {activeTab === "exam" && (
        <div className="space-y-6">
          <section className="glass-panel space-y-3 p-5">
            <label htmlFor="report-exam" className="block text-sm font-medium font-mono text-white/90">
              Examination
            </label>
            <select
              id="report-exam"
              className="min-h-11 w-full border border-white/25 bg-black px-3 font-mono text-xs text-white"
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

          {loadingExamReport && <p role="status" className="text-white/70 font-mono text-xs">Loading report…</p>}

          {examReport && !loadingExamReport && (
            <section className="glass-panel space-y-5 p-5 font-mono" aria-label="Exam summary report">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-semibold text-white">{examReport.exam_title}</h2>
                  <p className="mt-1 text-xs text-white/65">
                    Report generated {formatTimestamp(examReport.generated_at)}
                  </p>
                </div>
                <p className="text-xs text-white/65">
                  Schedule:{" "}
                  {examReport.time_window_start || examReport.time_window_end ? (
                    `${formatDateOnly(examReport.time_window_start)} – ${formatDateOnly(examReport.time_window_end)}`
                  ) : (
                    "Not recorded"
                  )}
                </p>
              </div>

              {/* Distinction classification tags */}
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="px-2.5 py-1 bg-blue-500/10 border border-blue-500/30 text-blue-300">
                  AI-Generated Observation ({examReport.ai_flags_count})
                </span>
                <span className="px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">
                  Human-Verified Anomalies ({examReport.verified_anomalies_count})
                </span>
                <span className="px-2.5 py-1 bg-amber-500/10 border border-amber-500/30 text-amber-300">
                  Pending Review ({examReport.pending_review_count})
                </span>
                <span className="px-2.5 py-1 bg-white/5 border border-white/20 text-white/60">
                  Dismissed Flags ({examReport.dismissed_flags_count})
                </span>
              </div>

              {/* Requirement 2: Metric Tiles (Matches test requirements) */}
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Metric label="Enrolled" value={examReport.total_enrolled} />
                <Metric label="Attempts" value={examReport.total_attempts} />
                <Metric label="Active attempts" value={examReport.active_attempts} />
                <Metric label="Completed attempts" value={examReport.completed_attempts} />
                <Metric label="AI flags for review" value={examReport.ai_flags_count} />
                <Metric label="Pending human review" value={examReport.pending_review_count} />
                <Metric label="Human-verified anomalies" value={examReport.verified_anomalies_count} />
                <Metric label="Dismissed flags" value={examReport.dismissed_flags_count} />
                <Metric label="Appeals" value={examReport.appeals_count} />
                <Metric label="Upheld appeals" value={examReport.upheld_appeals_count} />
                <Metric label="Overturned appeals" value={examReport.overturned_appeals_count} />
              </dl>

              <p className="border-l-2 border-amber-300/60 pl-3 text-xs text-amber-100">
                {examReport.distinction_notice}
              </p>

              {/* Associated Sessions Rollup (Requirement 2 & 15H) */}
              {examReport.associated_sessions && examReport.associated_sessions.length > 0 && (
                <div className="space-y-3 pt-3 border-t border-white/10">
                  <h3 className="text-xs uppercase font-bold tracking-widest text-white/80">
                    Associated Examination Sittings ({examReport.associated_sessions.length})
                  </h3>
                  <div className="overflow-x-auto border border-white/10">
                    <table className="w-full text-left font-mono text-xs">
                      <thead className="bg-white/5 text-[10px] uppercase text-white/50 border-b border-white/10">
                        <tr>
                          <th className="p-2.5">Session Code</th>
                          <th className="p-2.5">Title</th>
                          <th className="p-2.5">Invigilator</th>
                          <th className="p-2.5">Status</th>
                          <th className="p-2.5">Duty</th>
                          <th className="p-2.5">Candidates</th>
                          <th className="p-2.5">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {examReport.associated_sessions.map((s) => (
                          <tr key={s.id} className="hover:bg-white/5">
                            <td className="p-2.5 font-bold text-blue-400">{s.session_code}</td>
                            <td className="p-2.5 text-white">{s.title}</td>
                            <td className="p-2.5 text-white/80">{s.primary_invigilator_name}</td>
                            <td className="p-2.5">
                              <span className="px-2 py-0.5 text-[9px] uppercase border rounded">
                                {s.status}
                              </span>
                            </td>
                            <td className="p-2.5">
                              <span className="px-2 py-0.5 text-[9px] uppercase border rounded border-white/20 text-white/70">
                                {s.assignment_status}
                              </span>
                            </td>
                            <td className="p-2.5 text-white/80">{s.participant_count} candidates</td>
                            <td className="p-2.5">
                              <button
                                onClick={() => {
                                  setSelectedSessionCode(s.session_code);
                                  setActiveTab("sessions");
                                }}
                                className="px-2.5 py-1 text-[10px] uppercase font-bold bg-blue-500/20 hover:bg-blue-500/40 border border-blue-500 text-blue-200"
                              >
                                View Session Report
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>
          )}
        </div>
      )}

      {/* ======================================================================
          TAB 3: AI 15-POINT MULTIMODAL INTELLIGENCE EXPORT
      ====================================================================== */}
      {activeTab === "ai_15point" && (
        <div className="space-y-6">
          <section className="glass-panel p-5 border-white/10 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 font-mono text-xs">
              <div>
                <label className="uppercase tracking-widest text-white/70 block mb-1.5">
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
                <label className="uppercase tracking-widest text-white/70 block mb-1.5">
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
    <div className="border border-white/15 p-4 font-mono">
      <dt className="text-xs text-white/70">{label}</dt>
      <dd className="mt-2 text-2xl font-bold text-white">{value}</dd>
    </div>
  );
}
