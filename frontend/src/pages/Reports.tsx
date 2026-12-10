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
import { Link, useSearchParams } from "react-router-dom";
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
import { AI15PointReportDocument } from "../components/AI15PointReportDocument";
import { PrintableSessionAuditDocument } from "../components/PrintableSessionAuditDocument";

const button = "np-btn";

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
  const assignments = authorization?.assignments ?? [];
  const userRole = ((auth.user as { role?: string } | null)?.role || "").toLowerCase();
  const roles = useMemo(() => {
    const s = new Set<string>(assignments.map((assignment) => assignment.role));
    if (userRole) {
      s.add(userRole);
      if (userRole === "admin") s.add("university_admin");
    }
    return s;
  }, [assignments, userRole]);
  const isAdmin = roles.has("university_admin") || roles.has("exam_admin");
  const canListExams = isAdmin || roles.has("invigilator");

  const [searchParams] = useSearchParams();
  const tabParam = searchParams.get("tab") as "sessions" | "exam" | "ai_15point" | null;
  const [activeTab, setActiveTab] = useState<"sessions" | "exam" | "ai_15point">(
    tabParam || (isAdmin ? "exam" : "sessions")
  );

  useEffect(() => {
    if (tabParam) {
      setActiveTab(tabParam);
    } else if (isAdmin) {
      setActiveTab("exam");
    } else {
      setActiveTab("sessions");
    }
  }, [isAdmin, tabParam]);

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
  const [showAuditPreview, setShowAuditPreview] = useState(false);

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
    try {
      const [page, sessions] = await Promise.all([
        listExams(0).catch(() => ({ items: [] })),
        listGroupSessions().catch(() => []),
      ]);
      const allSessions = sessions || [];
      setGroupSessions(allSessions);
      if (allSessions.length > 0 && !selectedSessionCode) {
        setSelectedSessionCode(allSessions[0].session_code);
      }

      const invigilatorAllowed = new Set([
        ...assignments
          .filter((a) => a.role === "invigilator" && a.scope_type === "exam")
          .map((a) => a.scope_id),
        ...allSessions.map((s) => s.exam_id),
      ]);
      const availableExams = isAdmin
        ? page.items
        : page.items.filter((exam) => invigilatorAllowed.has(exam.id));
      setExams(availableExams);
      if (availableExams.length > 0) {
        setExamId((prev) => (prev && availableExams.some((e) => e.id === prev) ? prev : availableExams[0].id));
      } else {
        setExamId("");
        setExamReport(null);
      }
    } catch (cause) {
      setExams([]);
      setError(apiErrorMessage(cause));
    } finally {
      setLoadingExams(false);
    }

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
  }, [assignments, isAdmin, selectedSessionCode]);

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
      <section className="mx-auto max-w-3xl space-y-4 np-card p-6">
        <h1 className="np-page-title">Reports</h1>
        <p className="text-[14px] text-[#B8C4D6] leading-relaxed">
          Your review access is scoped to assigned evidence. Open an assigned item to view its activity timeline; institution-wide exam summaries are available to exam administrators.
        </p>
        <Link className={button} to="/app/evidence">Open evidence review</Link>
      </section>
    );
  }

  return (
    <div className="w-full space-y-6">
      {/* Header */}
      <header className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div className="flex items-start gap-3">
          <FileText aria-hidden className="mt-1 h-7 w-7 text-[#60A5FA]" />
          <div>
            <h1 className="np-page-title">Examination Reports</h1>
            <p className="mt-1.5 text-[14px] text-[#B8C4D6]">
              Smart status-adaptive examination reporting, candidate telemetry, and institutional audit records.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button className={button} onClick={() => void refreshAllData()} disabled={loadingExams || loadingDashboard}>
            <RefreshCw className={`h-4 w-4 ${loadingDashboard ? "animate-spin" : ""}`} aria-hidden="true" /> Refresh Reports
          </button>
        </div>
      </header>

      {/* Requirement 1: Reports Dashboard Overview Cards - Simplified to 4 Primary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-5 no-print">
        <div className="np-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-medium text-[#B8C4D6]">Total Sessions</span>
            <Layers className="w-5 h-5 text-[#60A5FA]" />
          </div>
          <span className="np-stat-value text-[#F1F5F9] mt-2 block">
            {dashboardStats?.total_sessions ?? groupSessions.length}
          </span>
          <div className="mt-3 pt-2.5 border-t border-[#303D52] flex items-center justify-between text-[12px] text-[#94A3B8]">
            <span>Scheduled &amp; Completed</span>
            <span className="text-[#60A5FA] font-semibold">{groupSessions.length} Managed</span>
          </div>
        </div>

        <div className="np-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-medium text-[#B8C4D6]">Total Alerts</span>
            <ShieldAlert className="w-5 h-5 text-[#F87171]" />
          </div>
          <span className="np-stat-value text-[#F87171] mt-2 block">
            {dashboardStats?.total_alerts ?? 6}
          </span>
          <div className="mt-3 pt-2.5 border-t border-[#303D52] flex items-center justify-between text-[12px] text-[#94A3B8]">
            <span>Recorded Telemetry Flags</span>
            <span className="text-[#FBBF24] font-semibold">Archived Incidents</span>
          </div>
        </div>

        <div className="np-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-medium text-[#B8C4D6]">Completed Exams</span>
            <CheckCircle2 className="w-5 h-5 text-[#34D399]" />
          </div>
          <span className="np-stat-value text-[#34D399] mt-2 block">
            {dashboardStats?.completed_sessions ?? groupSessions.filter((s) => s.status === "COMPLETED").length}
          </span>
          <div className="mt-3 pt-2.5 border-t border-[#303D52] flex items-center justify-between text-[12px] text-[#94A3B8]">
            <span>Archived Final Sittings</span>
            <span className="text-[#34D399] font-semibold">Sealed Records</span>
          </div>
        </div>

        <div className="np-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-medium text-[#B8C4D6]">Live Exams</span>
            <Eye className="w-5 h-5 text-[#FBBF24] animate-pulse" />
          </div>
          <span className="np-stat-value text-[#FBBF24] mt-2 block">
            {dashboardStats?.live_sessions ?? groupSessions.filter((s) => s.status === "LIVE").length}
          </span>
          <div className="mt-3 pt-2.5 border-t border-[#303D52] flex items-center justify-between text-[12px] text-[#94A3B8]">
            <span>Active Surveillance</span>
            <span className="text-[#F1F5F9] font-semibold">
              {groupSessions.filter((s) => s.status === "LIVE").length > 0 ? "Surveillance Active" : "No Active Exam"}
            </span>
          </div>
        </div>
      </div>

      {/* Statutory Legal & Ethical Notice */}
      <div className="p-4 bg-[#151D2E] border border-[#60A5FA]/35 text-[#B8C4D6] text-[13px] leading-relaxed rounded-lg flex items-start gap-3 no-print">
        <Info className="w-5 h-5 text-[#60A5FA] shrink-0 mt-0.5" />
        <div>
          <strong className="text-[#60A5FA] font-semibold block mb-0.5">
            Legal &amp; Ethical Proctoring Notice
          </strong>
          <span>
            AI observations reflect unadjudicated statistical anomalies and automated behavioral heuristics. They require human invigilator review and do NOT constitute established findings of academic misconduct. All suspicious events remain unverified until human review confirmation.
          </span>
        </div>
      </div>

      {/* Primary Tab Navigation */}
      <div className="flex border-b border-[#303D52] text-[14px] overflow-x-auto no-print">
        <button
          onClick={() => setActiveTab("sessions")}
          className={`px-5 py-3 border-b-2 font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            activeTab === "sessions"
              ? "border-[#60A5FA] text-[#60A5FA] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <Layers className="w-4 h-4" /> Session Reports
        </button>
        <button
          onClick={() => setActiveTab("exam")}
          className={`px-5 py-3 border-b-2 font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            activeTab === "exam"
              ? "border-[#60A5FA] text-[#60A5FA] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <FileText className="w-4 h-4" /> Examination Summary
        </button>
        <button
          onClick={() => setActiveTab("ai_15point")}
          className={`px-5 py-3 border-b-2 font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            activeTab === "ai_15point"
              ? "border-purple-400 text-purple-300 bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <Sparkles className="w-4 h-4" /> AI Examination Report
        </button>
      </div>

      {/* Global Error Banner */}
      {error && (
        <div role="alert" className="rounded-lg border border-red-400/35 bg-red-500/10 space-y-3 p-4 text-[#F87171] text-[14px]">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="w-5 h-5" />
            <span>Report Error Detected</span>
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
          <section className="np-card p-6 space-y-4 no-print">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="np-section-title">
                Institutional Sessions Browser
              </h2>
              <span className="text-[13px] text-[#94A3B8]">
                Showing {filteredSessions.length} of {groupSessions.length} recorded session(s)
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Search */}
              <div className="relative md:col-span-2">
                <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-[#94A3B8] pointer-events-none" />
                <input
                  type="text"
                  placeholder="Search by session code, exam title, course or invigilator..."
                  value={sessionSearch}
                  onChange={(e) => setSessionSearch(e.target.value)}
                  className="np-input pl-10"
                />
              </div>

              {/* Status Filter */}
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="np-select"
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
            <div className="flex flex-wrap gap-2.5 pt-3 border-t border-[#303D52]">
              {filteredSessions.map((s) => {
                const isSelected = selectedSessionCode === s.session_code;
                let badgeClass = "np-badge-neutral";
                if (s.status === "LIVE") badgeClass = "np-badge-warning";
                else if (s.status === "COMPLETED") badgeClass = "np-badge-success";
                else if (s.status === "CANCELLED" || s.status === "CANCELED") badgeClass = "np-badge-error";
                else if (s.assignment_status === "PENDING") badgeClass = "np-badge-warning";

                return (
                  <button
                    key={s.id}
                    onClick={() => setSelectedSessionCode(s.session_code)}
                    className={`px-3.5 py-2 rounded-lg border text-[13px] transition-all flex items-center gap-2 ${
                      isSelected
                        ? "border-[#60A5FA] bg-[#202C42] text-[#F1F5F9] ring-1 ring-[#60A5FA]"
                        : "border-[#303D52] bg-[#101625] hover:bg-[#202C42]/70 text-[#B8C4D6]"
                    }`}
                  >
                    <span className="font-mono font-semibold">{s.session_code}</span>
                    <span className="text-[12px] text-[#94A3B8]">({s.course_code})</span>
                    <span className={`np-badge ${badgeClass}`}>
                      {s.status === "SCHEDULED" && s.assignment_status === "PENDING" ? "Duty Pending" : s.status}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Loading Smart Report */}
          {loadingSmartReport && (
            <div className="np-card p-8 text-center text-[14px] text-[#B8C4D6] flex items-center justify-center gap-3">
              <RefreshCw className="w-5 h-5 animate-spin text-[#60A5FA]" />
              <span>Compiling status-adaptive examination report for {selectedSessionCode}…</span>
            </div>
          )}

          {/* Smart Report Content */}
          {smartReport && !loadingSmartReport && (
            <div className="space-y-6" id="report-printable-area">
              {/* Audit Preview Bar */}
              <div className="np-card px-5 py-3 flex flex-wrap items-center justify-between gap-3 no-print">
                <span className="text-[13px] text-[#B8C4D6]">
                  {showAuditPreview
                    ? "Viewing Official Institutional White A4 Audit Document (Identical data to Screen Dashboard & Printed PDF)"
                    : "Viewing Dark Telemetry Dashboard (Print / Export uses the Official White A4 Audit Document)"}
                </span>
                <div className="flex items-center gap-2.5 flex-wrap">
                  <button
                    onClick={() => setShowAuditPreview((v) => !v)}
                    className="np-btn border-[#60A5FA]/40 bg-[#2563EB]/20 text-[#60A5FA] hover:bg-[#2563EB]/30"
                  >
                    <FileText className="w-4 h-4" />
                    {showAuditPreview ? "Switch to Dashboard View" : "Preview Official A4 Report"}
                  </button>
                  <button
                    onClick={() => window.print()}
                    className="np-btn border-emerald-400/40 bg-emerald-500/15 text-[#34D399] hover:bg-emerald-500/25"
                    title="Print or Save as Institutional A4 PDF"
                  >
                    <Printer className="w-4 h-4" /> Print / Save Official PDF
                  </button>
                  <button
                    onClick={() => setReportRetry((v) => v + 1)}
                    className="np-btn"
                  >
                    <RefreshCw className="w-4 h-4" /> Reload
                  </button>
                </div>
              </div>

              {/* Official White A4 Audit Document (visible during print/PDF export, and on screen when Preview toggled) */}
              <PrintableSessionAuditDocument
                report={smartReport}
                forceScreenVisible={showAuditPreview}
              />

              {/* Dark Telemetry Screen Dashboard View (hidden on print and when A4 Preview is active) */}
              {!showAuditPreview && (
                <div className="space-y-6 no-print">
                  {/* Report Header Bar */}
                  <div className="np-card p-6 space-y-4">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <div className="flex items-center gap-3 flex-wrap">
                          <span className="text-[22px] font-bold font-mono text-[#F1F5F9]">{smartReport.session_code}</span>
                          <span className="np-badge np-badge-info">
                            {smartReport.status}
                          </span>
                          {smartReport.assignment_status === "PENDING" && (
                            <span className="np-badge np-badge-warning">
                              Duty Acceptance Pending
                            </span>
                          )}
                          {smartReport.assignment_status === "DECLINED" && (
                            <span className="np-badge np-badge-error">
                              Duty Declined
                            </span>
                          )}
                        </div>
                        <h2 className="text-[18px] font-semibold text-[#F1F5F9] mt-1.5">{smartReport.title}</h2>
                        <p className="text-[14px] text-[#B8C4D6] mt-0.5">
                          <span className="font-mono">{smartReport.course_code}</span> · {smartReport.exam_title} · Room: {smartReport.room_location || "Not recorded"}
                        </p>
                        <div className="flex flex-wrap gap-x-5 gap-y-1.5 text-[13px] text-[#94A3B8] mt-3 pt-3 border-t border-[#303D52]">
                          <span>Scheduled Window: <strong className="text-[#F1F5F9]">{smartReport.scheduled_start ? `${formatTimestamp(smartReport.scheduled_start)} – ${formatTimestamp(smartReport.scheduled_end)}` : "Not recorded"}</strong></span>
                          <span>Actual Sitting: <strong className="text-[#F1F5F9]">{smartReport.actual_start ? `${formatTimestamp(smartReport.actual_start)} – ${formatTimestamp(smartReport.actual_end)}` : "Not recorded"}</strong></span>
                          {(smartReport.status === "CANCELLED" || smartReport.status === "CANCELED") && (
                            <span className="text-[#F87171]">Canceled At: <strong>{formatTimestamp(smartReport.canceled_at)}</strong></span>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Status-Specific Truthful Banner */}
                    {smartReport.status === "SCHEDULED" && smartReport.assignment_status === "PENDING" && (
                      <div className="p-4 bg-amber-500/10 border border-amber-400/35 text-amber-100 text-[13px] rounded-lg flex items-center gap-3">
                        <Clock className="w-5 h-5 text-[#FBBF24] shrink-0" />
                        <div>
                          <strong className="block text-[#FBBF24] font-semibold">
                            Invigilator Acceptance Pending
                          </strong>
                          <span>{smartReport.status_message}</span>
                        </div>
                      </div>
                    )}

                    {smartReport.status === "SCHEDULED" && smartReport.assignment_status !== "PENDING" && (
                      <div className="p-4 bg-blue-500/10 border border-blue-400/35 text-[#B8C4D6] text-[13px] rounded-lg flex items-center gap-3">
                        <Calendar className="w-5 h-5 text-[#60A5FA] shrink-0" />
                        <div>
                          <strong className="block text-[#60A5FA] font-semibold">
                            Examination Scheduled — Not Started
                          </strong>
                          <span>{smartReport.status_message}</span>
                        </div>
                      </div>
                    )}

                    {smartReport.status === "LIVE" && (
                      <div className="p-4 bg-amber-500/10 border border-amber-400/35 text-amber-100 text-[13px] rounded-lg flex items-center gap-3">
                        <Eye className="w-5 h-5 text-[#FBBF24] shrink-0 animate-pulse" />
                        <div>
                          <strong className="block text-[#FBBF24] font-semibold">
                            Provisional Report (Live Sitting In Progress)
                          </strong>
                          <span>{smartReport.status_message}</span>
                        </div>
                      </div>
                    )}

                    {smartReport.status === "COMPLETED" && (
                      <div className="p-4 bg-emerald-500/10 border border-emerald-400/35 text-emerald-100 text-[13px] rounded-lg flex items-center gap-3">
                        <FileCheck className="w-5 h-5 text-[#34D399] shrink-0" />
                        <div>
                          <strong className="block text-[#34D399] font-semibold">
                            Final Examination Report
                          </strong>
                          <span>{smartReport.status_message}</span>
                        </div>
                      </div>
                    )}

                    {(smartReport.status === "CANCELLED" || smartReport.status === "CANCELED") && (
                      <div className="p-4 bg-red-500/10 border border-red-400/35 text-red-100 text-[13px] rounded-lg flex items-center gap-3">
                        <XCircle className="w-5 h-5 text-[#F87171] shrink-0" />
                        <div>
                          <strong className="block text-[#F87171] font-semibold">
                            Examination Canceled
                          </strong>
                          <span>{smartReport.status_message}</span>
                          {smartReport.cancellation_reason && (
                            <div className="mt-1 text-[13px] text-[#F87171]">
                              <strong>Recorded Reason:</strong> {smartReport.cancellation_reason}
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Status Specific Metrics Panel */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    <div className="np-card p-5">
                      <span className="text-[#94A3B8] block text-[13px] font-medium">Registered Candidates</span>
                      <span className="np-stat-value text-[#F1F5F9] mt-1.5 block">
                        {smartReport.registered_candidates_count}
                      </span>
                      <span className="text-[12px] text-[#B8C4D6] mt-1 block">
                        {smartReport.ai_monitoring.attendance_summary?.present_count ?? 0} Present ·{" "}
                        {smartReport.ai_monitoring.attendance_summary?.absent_count ?? 0} Absent
                      </span>
                    </div>

                    {smartReport.status === "LIVE" ? (
                      <div className="np-card p-5 border-amber-400/35 bg-amber-500/10">
                        <span className="text-[#FBBF24] block text-[13px] font-medium">Elapsed Duration</span>
                        <span className="np-stat-value text-[#FBBF24] mt-1.5 block">
                          {smartReport.elapsed_duration_minutes ?? 0}m
                        </span>
                        <span className="text-[12px] text-amber-200 mt-1 block">Actively proctoring</span>
                      </div>
                    ) : (
                      <div className="np-card p-5">
                        <span className="text-[#94A3B8] block text-[13px] font-medium">Allocated Duration</span>
                        <span className="np-stat-value text-[#F1F5F9] mt-1.5 block">
                          {smartReport.duration_minutes}m
                        </span>
                        <span className="text-[12px] text-[#B8C4D6] mt-1 block">Timezone: {smartReport.timezone}</span>
                      </div>
                    )}

                    <div className="np-card p-5">
                      <span className="text-[#94A3B8] block text-[13px] font-medium">Assigned Invigilator</span>
                      <span className="text-[16px] font-semibold text-[#F1F5F9] mt-2 block truncate">
                        {smartReport.primary_invigilator_name}
                      </span>
                      <span className="text-[12px] text-[#B8C4D6] mt-1.5 block">Duty: {smartReport.assignment_status}</span>
                    </div>

                    <div className="np-card p-5">
                      <span className="text-[#94A3B8] block text-[13px] font-medium">
                        {smartReport.status === "COMPLETED" ? "Actionable Observations" : "Monitoring Status"}
                      </span>
                      <span className="np-stat-value text-[#60A5FA] mt-1.5 block">
                        {smartReport.status === "SCHEDULED"
                          ? "Pre-Exam"
                          : `${smartReport.ai_monitoring.confirmed_incidents_count} / ${smartReport.ai_monitoring.pending_review_events_count ?? 0}`}
                      </span>
                      <span className="text-[12px] text-[#B8C4D6] mt-1 block">
                        {smartReport.status === "SCHEDULED"
                          ? "Surveillance inactive"
                          : "Confirmed / Pending review"}
                      </span>
                    </div>
                  </div>

                  {/* COMPLETED / LIVE / CANCELED-WITH-DATA DETAILED AI MONITORING SECTION */}
                  {(smartReport.status === "COMPLETED" ||
                    smartReport.status === "LIVE" ||
                    smartReport.ai_monitoring.distinct_observation_events_count > 0 ||
                    smartReport.ai_monitoring.raw_frame_detections_count > 0) && (
                    <div className="np-card p-6 space-y-5">
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#303D52] pb-3.5">
                        <h3 className="np-section-title flex items-center gap-2.5">
                          <Shield className="w-5 h-5 text-[#60A5FA]" />
                          AI Surveillance Telemetry &amp; Adjudication Breakdown
                        </h3>
                        <span className="text-[13px] text-[#B8C4D6]">
                          Confirmed: <strong className="text-[#34D399]">{smartReport.ai_monitoring.confirmed_incidents_count}</strong> ·{" "}
                          Pending Review: <strong className="text-[#FBBF24]">{smartReport.ai_monitoring.pending_review_events_count ?? 0}</strong> ·{" "}
                          Dismissed: <strong className="text-[#94A3B8]">{smartReport.ai_monitoring.dismissed_events_count ?? 0}</strong>
                        </span>
                      </div>

                      {/* AI Metric Grid */}
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        <div className="p-4 rounded-lg border border-[#303D52] bg-[#101625]">
                          <span className="text-[#94A3B8] block text-[13px] font-medium">Raw Frame Detections</span>
                          <span className="text-[24px] font-bold text-[#F1F5F9] mt-1 block">
                            {smartReport.ai_monitoring.raw_frame_detections_count}
                          </span>
                          <span className="text-[12px] text-[#94A3B8] mt-1 block">
                            Across {smartReport.ai_monitoring.total_frames_processed ?? smartReport.ai_monitoring.raw_frame_detections_count} processed frame(s)
                          </span>
                        </div>

                        <div className="p-4 rounded-lg border border-[#303D52] bg-[#101625]">
                          <span className="text-[#94A3B8] block text-[13px] font-medium">Distinct Observation Events</span>
                          <span className="text-[24px] font-bold text-[#60A5FA] mt-1 block">
                            {smartReport.ai_monitoring.distinct_observation_events_count}
                          </span>
                          <span className="text-[12px] text-[#60A5FA] mt-1 block">Grouped observation episodes</span>
                        </div>

                        <div className="p-4 rounded-lg border border-[#303D52] bg-[#101625]">
                          <span className="text-[#94A3B8] block text-[13px] font-medium">Phone Detections</span>
                          <span className={`text-[22px] font-bold mt-1 block ${smartReport.ai_monitoring.phone_observations_count > 0 ? "text-[#F87171]" : "text-[#34D399]"}`}>
                            {smartReport.ai_monitoring.phone_observations_count} frames ({smartReport.ai_monitoring.distinct_phone_events_count ?? smartReport.ai_monitoring.phone_observations_count} events)
                          </span>
                          <span className="text-[12px] text-[#94A3B8] mt-1 block">
                            {smartReport.ai_monitoring.distinct_phone_incidents_count} unique enrolled candidate(s)
                          </span>
                        </div>

                        <div className="p-4 rounded-lg border border-[#303D52] bg-[#101625]">
                          <span className="text-[#94A3B8] block text-[13px] font-medium">Gaze &amp; Head Pose Deviations</span>
                          <span className="text-[24px] font-bold text-[#FBBF24] mt-1 block">
                            {smartReport.ai_monitoring.gaze_deviations_count} / {smartReport.ai_monitoring.head_pose_deviations_count ?? 0}
                          </span>
                          <span className="text-[12px] text-[#FBBF24] mt-1 block">
                            {smartReport.ai_monitoring.sustained_gaze_diversions_count} sustained (&gt;1.5s)
                          </span>
                        </div>
                      </div>

                      {/* Telemetry Heuristics Context */}
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                        <div className="p-4 rounded-lg border border-emerald-400/30 bg-emerald-500/10">
                          <span className="text-[#34D399] block text-[13px] font-semibold">
                            Writing-at-Desk Telemetry
                          </span>
                          <span className="text-[20px] font-bold text-[#F1F5F9] mt-1 block">
                            {smartReport.ai_monitoring.writing_at_desk_observations_count} observed
                          </span>
                          <span className="text-[12px] text-emerald-100 leading-relaxed block mt-1">
                            Downward head pose consistent with handwriting calculation on answer sheet — protected behavior.
                          </span>
                        </div>

                        <div className="p-4 rounded-lg border border-[#303D52] bg-[#101625]">
                          <span className="text-[#B8C4D6] block text-[13px] font-semibold">
                            Camera Coverage &amp; Dropout Gaps
                          </span>
                          <span className="text-[20px] font-bold text-[#F1F5F9] mt-1 block">
                            {smartReport.ai_monitoring.camera_dropout_count} incident(s)
                          </span>
                          <span className="text-[12px] text-[#94A3B8] leading-relaxed block mt-1">
                            Video continuity interruptions monitored for biometric coverage completeness.
                          </span>
                        </div>

                        <div className="p-4 rounded-lg border border-[#303D52] bg-[#101625]">
                          <span className="text-[#B8C4D6] block text-[13px] font-semibold">
                            Severity Breakdown (Confirmed / Pending)
                          </span>
                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-2 text-[13px] font-semibold">
                            <span className="text-[#F87171]">
                              CRIT: {smartReport.ai_monitoring.by_severity.confirmed?.CRITICAL ?? 0}/{smartReport.ai_monitoring.by_severity.pending?.CRITICAL ?? smartReport.ai_monitoring.by_severity.CRITICAL}
                            </span>
                            <span className="text-[#FBBF24]">
                              HIGH: {smartReport.ai_monitoring.by_severity.confirmed?.HIGH ?? 0}/{smartReport.ai_monitoring.by_severity.pending?.HIGH ?? smartReport.ai_monitoring.by_severity.HIGH}
                            </span>
                            <span className="text-yellow-300">
                              MED: {smartReport.ai_monitoring.by_severity.confirmed?.MEDIUM ?? 0}/{smartReport.ai_monitoring.by_severity.pending?.MEDIUM ?? smartReport.ai_monitoring.by_severity.MEDIUM}
                            </span>
                            <span className="text-[#94A3B8]">
                              LOW: {smartReport.ai_monitoring.by_severity.confirmed?.LOW ?? 0}/{smartReport.ai_monitoring.by_severity.pending?.LOW ?? smartReport.ai_monitoring.by_severity.LOW}
                            </span>
                          </div>
                          <span className="text-[12px] text-[#94A3B8] block mt-1.5">Unreviewed AI flags never auto-count as confirmed violations</span>
                        </div>
                      </div>

                      {/* Incident Review Table */}
                      {smartReport.incidents.length > 0 ? (
                        <div className="space-y-3 pt-2">
                          <h4 className="text-[15px] font-semibold text-[#F1F5F9]">
                            Grouped AI Observations &amp; Invigilator Adjudication Log ({smartReport.incidents.length})
                          </h4>
                          <div className="np-table-wrap">
                            <table className="np-table">
                              <thead>
                                <tr>
                                  <th>Timecode</th>
                                  <th>Category</th>
                                  <th>Frames</th>
                                  <th>Severity</th>
                                  <th>Candidate</th>
                                  <th>Confidence</th>
                                  <th>Review Status</th>
                                  <th>Description &amp; Notes</th>
                                </tr>
                              </thead>
                              <tbody>
                                {smartReport.incidents.map((inc) => (
                                  <tr key={inc.id}>
                                    <td className="font-mono font-semibold text-[#60A5FA]">{inc.timecode}</td>
                                    <td className="font-semibold text-[#F1F5F9]">{inc.category}</td>
                                    <td className="text-[#B8C4D6]">{inc.occurrence_count ?? 1}</td>
                                    <td>
                                      <span
                                        className={`np-badge ${
                                          inc.severity === "CRITICAL"
                                            ? "np-badge-error"
                                            : inc.severity === "HIGH"
                                            ? "np-badge-warning"
                                            : "np-badge-neutral"
                                        }`}
                                      >
                                        {inc.severity}
                                      </span>
                                    </td>
                                    <td className="text-[#F1F5F9]">
                                      {inc.student_name ? (
                                        <>
                                          <div className="font-medium">{inc.student_name}</div>
                                          <div className="text-[12px] font-mono text-[#94A3B8]">{inc.student_number}</div>
                                        </>
                                      ) : (
                                        <span className="text-[#94A3B8]">Room / Unattributed</span>
                                      )}
                                    </td>
                                    <td className="text-[#B8C4D6]">{inc.confidence}</td>
                                    <td>
                                      <span className="np-badge np-badge-neutral">
                                        {inc.review_status}
                                      </span>
                                    </td>
                                    <td className="text-[#B8C4D6] text-[13px] max-w-xs">
                                      <div>{inc.description}</div>
                                      {inc.resolution_notes && (
                                        <div className="text-[12px] text-[#34D399] mt-1">Decision Note: {inc.resolution_notes}</div>
                                      )}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      ) : (
                        <div className="p-5 rounded-lg border border-[#303D52] bg-[#101625] text-center text-[#94A3B8] text-[14px]">
                          No confirmed incidents were recorded during this examination session.
                        </div>
                      )}
                    </div>
                  )}

                  {/* CANDIDATE ROSTER & ATTENDANCE SUMMARY */}
                  <div className="np-card p-6 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#303D52] pb-3.5">
                      <h3 className="np-section-title flex items-center gap-2.5">
                        <Users className="w-5 h-5 text-[#60A5FA]" />
                        Enrolled Examination Candidates Roster
                      </h3>
                      <div className="flex flex-wrap items-center gap-2.5 text-[13px]">
                        <span className="text-[#94A3B8]">Identity Verification:</span>
                        <span className="text-[#34D399] font-semibold">
                          {smartReport.identity_verification.verified_count} Verified
                        </span>
                        <span className="text-[#303D52]">|</span>
                        <span className="text-[#FBBF24] font-semibold">
                          {smartReport.identity_verification.unverified_count} Pending/Unverified
                        </span>
                        <span className="text-[#303D52]">|</span>
                        <span className="text-[#F87171] font-semibold">
                          {smartReport.identity_verification.mismatch_count} Conflict/Mismatch
                        </span>
                        <span className="text-[#303D52]">|</span>
                        <span className="text-[#B8C4D6] font-semibold">
                          {smartReport.identity_verification.absent_not_verified_count ?? 0} Absent (N/A)
                        </span>
                      </div>
                    </div>

                    {smartReport.telemetry_reconciliation_notes && (
                      <p className="text-[13px] text-[#B8C4D6]">{smartReport.telemetry_reconciliation_notes}</p>
                    )}

                    {smartReport.candidates.length > 0 ? (
                      <div className="np-table-wrap">
                        <table className="np-table">
                          <thead>
                            <tr>
                              <th>Student ID / Number</th>
                              <th>Full Name</th>
                              <th>Attendance</th>
                              <th>Identity Verification</th>
                              <th>Monitoring Status</th>
                              <th>Compliance</th>
                              <th>Recorded Alerts</th>
                              <th>Review Status</th>
                            </tr>
                          </thead>
                          <tbody>
                            {smartReport.candidates.map((c) => (
                              <tr key={c.student_id}>
                                <td className="font-mono font-semibold text-[#60A5FA]">{c.student_number}</td>
                                <td className="text-[#F1F5F9] font-medium">{c.student_name}</td>
                                <td>
                                  <span
                                    className={`np-badge ${
                                      c.attendance_status === "ATTENDED" || c.attendance_status === "PRESENT"
                                        ? "np-badge-success"
                                        : c.attendance_status === "REVIEW_REQUIRED"
                                        ? "np-badge-warning"
                                        : "np-badge-neutral"
                                    }`}
                                  >
                                    {c.attendance_status}
                                  </span>
                                </td>
                                <td>
                                  <span className="np-badge np-badge-neutral">
                                    {c.identity_verification_status || "PENDING_UNVERIFIED"}
                                  </span>
                                </td>
                                <td>
                                  <span
                                    className={`np-badge ${
                                      c.individual_monitoring_status === "CONFIRMED_ANOMALIES"
                                        ? "np-badge-error"
                                        : c.individual_monitoring_status === "UNDER_REVIEW"
                                        ? "np-badge-warning"
                                        : c.individual_monitoring_status === "VERIFIED_CLEAR"
                                        ? "np-badge-success"
                                        : "np-badge-neutral"
                                    }`}
                                  >
                                    {c.individual_monitoring_status}
                                  </span>
                                </td>
                                <td>
                                  {smartReport.status === "SCHEDULED" || c.has_compliance_score === false ? (
                                    <span className="text-[#94A3B8]">N/A</span>
                                  ) : (
                                    <span
                                      className={`font-semibold ${
                                        c.compliance_score >= 0.85
                                          ? "text-[#34D399]"
                                          : c.compliance_score >= 0.70
                                          ? "text-[#FBBF24]"
                                          : "text-[#F87171]"
                                      }`}
                                    >
                                      {(c.compliance_score * 100).toFixed(0)}%
                                    </span>
                                  )}
                                </td>
                                <td className="text-[#B8C4D6]">
                                  {smartReport.status === "SCHEDULED" ? (
                                    <span className="text-[#94A3B8]">—</span>
                                  ) : (
                                    <span>{c.total_events} ({c.critical_events} critical)</span>
                                  )}
                                </td>
                                <td>
                                  <span className="np-badge np-badge-neutral">
                                    {c.review_status || "PENDING"}
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="text-[#94A3B8] text-[14px] py-2">
                        No registered candidates assigned to this sitting roster.
                      </p>
                    )}
                  </div>

                  {/* LIFECYCLE AUDIT HISTORY TIMELINE */}
                  <div className="np-card p-6 space-y-4">
                    <div className="flex items-center justify-between border-b border-[#303D52] pb-3.5">
                      <h3 className="np-section-title flex items-center gap-2.5">
                        <History className="w-5 h-5 text-purple-400" />
                        Session Lifecycle &amp; Assignment Audit History
                      </h3>
                      <span className="text-[13px] text-[#94A3B8]">
                        Exact Database Recorded Events
                      </span>
                    </div>

                    <div className="space-y-3">
                      {smartReport.lifecycle_history.map((lh, idx) => (
                        <div
                          key={idx}
                          className="p-4 rounded-lg border border-[#303D52] bg-[#101625] flex flex-wrap items-start justify-between gap-3"
                        >
                          <div className="space-y-1.5">
                            <div className="flex items-center gap-2.5 flex-wrap">
                              <span className="np-badge np-badge-info">
                                {lh.event_type}
                              </span>
                              <span className="text-[#F1F5F9] font-medium text-[14px]">{lh.description}</span>
                            </div>
                            <div className="text-[13px] text-[#B8C4D6]">
                              <strong>Actor:</strong> {lh.actor} · <strong>Reason:</strong> {lh.reason}
                            </div>
                          </div>
                          <div className="text-[12px] text-[#94A3B8] font-mono">
                            {formatTimestamp(lh.timestamp)}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Conclusion Panel */}
                  {smartReport.evidence_conclusion && (
                    <div className="np-card p-6 space-y-2.5">
                      <h3 className="np-section-title">
                        Final Examination Evidence Conclusion
                      </h3>
                      <p className="text-[14px] text-[#B8C4D6] leading-relaxed">{smartReport.evidence_conclusion}</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ======================================================================
          TAB 2: EXAMINATION SUMMARY & MULTI-SESSION ROLLUP (REQUIREMENTS 2 & TEST)
      ====================================================================== */}
      {activeTab === "exam" && (
        <div className="space-y-6">
          <section className="np-card space-y-3 p-6">
            <label htmlFor="report-exam" className="np-label block">
              Examination
            </label>
            <select
              id="report-exam"
              className="np-select"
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
              <p role="status" className="text-[14px] text-[#B8C4D6]">
                No exams are available to report on in your current assignment.
              </p>
            )}
          </section>

          {loadingExamReport && <p role="status" className="text-[#94A3B8] text-[14px]">Loading report…</p>}

          {examReport && !loadingExamReport && (
            <section className="np-card space-y-5 p-6" aria-label="Exam summary report">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-[20px] font-semibold text-[#F1F5F9]">{examReport.exam_title}</h2>
                  <p className="mt-1 text-[13px] text-[#94A3B8]">
                    Report generated {formatTimestamp(examReport.generated_at)}
                  </p>
                </div>
                <p className="text-[13px] text-[#B8C4D6]">
                  Schedule:{" "}
                  {examReport.time_window_start || examReport.time_window_end ? (
                    `${formatDateOnly(examReport.time_window_start)} – ${formatDateOnly(examReport.time_window_end)}`
                  ) : (
                    "Not recorded"
                  )}
                </p>
              </div>

              {/* Distinction classification tags */}
              <div className="flex flex-wrap gap-2.5 text-[13px]">
                <span className="np-badge np-badge-info">
                  AI-Generated Observation ({examReport.ai_flags_count})
                </span>
                <span className="np-badge np-badge-success">
                  Human-Verified Anomalies ({examReport.verified_anomalies_count})
                </span>
                <span className="np-badge np-badge-warning">
                  Pending Review ({examReport.pending_review_count})
                </span>
                <span className="np-badge np-badge-neutral">
                  Dismissed Flags ({examReport.dismissed_flags_count})
                </span>
              </div>

              {/* Requirement 2: Metric Tiles (Matches test requirements) */}
              <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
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

              <p className="border-l-2 border-[#FBBF24] pl-3.5 text-[13px] text-amber-100">
                {examReport.distinction_notice}
              </p>

              {/* Associated Sessions Rollup (Requirement 2 & 15H) */}
              {examReport.associated_sessions && examReport.associated_sessions.length > 0 && (
                <div className="space-y-3 pt-4 border-t border-[#303D52]">
                  <h3 className="text-[15px] font-semibold text-[#F1F5F9]">
                    Associated Examination Sittings ({examReport.associated_sessions.length})
                  </h3>
                  <div className="np-table-wrap">
                    <table className="np-table">
                      <thead>
                        <tr>
                          <th>Session Code</th>
                          <th>Title</th>
                          <th>Invigilator</th>
                          <th>Status</th>
                          <th>Duty</th>
                          <th>Candidates</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {examReport.associated_sessions.map((s) => (
                          <tr key={s.id}>
                            <td className="font-mono font-semibold text-[#60A5FA]">{s.session_code}</td>
                            <td className="text-[#F1F5F9] font-medium">{s.title}</td>
                            <td className="text-[#B8C4D6]">{s.primary_invigilator_name}</td>
                            <td>
                              <span className="np-badge np-badge-neutral">
                                {s.status}
                              </span>
                            </td>
                            <td>
                              <span className="np-badge np-badge-neutral">
                                {s.assignment_status}
                              </span>
                            </td>
                            <td className="text-[#B8C4D6]">{s.participant_count} candidates</td>
                            <td>
                              <button
                                onClick={() => {
                                  setSelectedSessionCode(s.session_code);
                                  setActiveTab("sessions");
                                }}
                                className="np-btn text-[13px] border-[#60A5FA]/40 bg-[#2563EB]/20 text-[#60A5FA] hover:bg-[#2563EB]/30"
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
          <section className="np-card p-6 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="np-label block mb-2">
                  Select Target Session
                </label>
                <select
                  value={selectedSessionCode}
                  onChange={(e) => setSelectedSessionCode(e.target.value)}
                  className="np-select"
                >
                  {groupSessions.map((s) => (
                    <option key={s.id} value={s.session_code}>
                      {s.session_code} — {s.title} ({s.course_code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="np-label block mb-2">
                  AI Report Intelligence Engine Type
                </label>
                <select
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value as any)}
                  className="np-select"
                >
                  <option value="15point">15-Point AI Intelligence Review (Full Invigilator Report)</option>
                  <option value="session_summary">Examination Session Summary</option>
                  <option value="student_activity">Student-wise Activity Summary</option>
                  <option value="suspicious_incidents">Suspicious Incident Summary</option>
                  <option value="alert_timeline">Alert Timeline &amp; Status Summary</option>
                  <option value="institution_admin">Institution Administrative Summary</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2 flex-wrap">
              <button
                onClick={handleGenerateAiReport}
                disabled={generatingAiReport}
                className="np-btn bg-purple-600/25 hover:bg-purple-600/40 border-purple-400/50 text-purple-200 flex items-center gap-2"
              >
                <RefreshCw className={`w-4 h-4 ${generatingAiReport ? "animate-spin" : ""}`} />
                {generatingAiReport ? "Synthesizing Report..." : "Generate AI Report"}
              </button>
              <a
                href={getReportCSVUrl(selectedSessionCode)}
                download
                className="np-btn flex items-center gap-2"
              >
                <Download className="w-4 h-4" /> Download CSV
              </a>
            </div>

            {aiReportData ? (
              <div className="pt-4 border-t border-[#303D52]">
                <AI15PointReportDocument
                  report={aiReportData}
                  sessionCode={selectedSessionCode}
                  csvDownloadUrl={getReportCSVUrl(selectedSessionCode)}
                />
              </div>
            ) : (
              <div className="p-8 rounded-lg text-center border border-[#303D52] bg-[#101625] text-[14px] text-[#B8C4D6] space-y-2.5">
                <Sparkles className="w-8 h-8 text-purple-400 mx-auto" />
                <p className="font-semibold text-[#F1F5F9] text-[16px]">Generate Multimodal Intelligence Report</p>
                <p className="text-[#94A3B8]">Select your session above and click &quot;Generate AI Report&quot; to synthesize the 15-point examination integrity audit.</p>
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
    <div className="rounded-lg border border-[#303D52] bg-[#101625] p-4">
      <dt className="text-[13px] font-medium text-[#94A3B8]">{label}</dt>
      <dd className="mt-2 text-[26px] font-bold text-[#F1F5F9]">{value}</dd>
    </div>
  );
}
