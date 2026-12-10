import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  Calendar,
  CalendarClock,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileText,
  GraduationCap,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Settings,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  UserCheck,
  UserCog,
  Users,
  Video,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  listExams,
  listGroupSessions,
  listInvigilators,
  listStudents,
} from "../../services/groupSessionService";
import { listAlerts } from "../../services/alertsService";
import { apiErrorMessage } from "../../services/httpClient";

const fmt = (d) =>
  d
    ? new Date(d).toLocaleString([], {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

export default function AdminDashboard() {
  const [nowTime] = useState(() => Date.now());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Live Metrics
  const [studentsCount, setStudentsCount] = useState(0);
  const [invigilatorsCount, setInvigilatorsCount] = useState(0);
  const [activeInvigilatorsCount, setActiveInvigilatorsCount] = useState(0);
  const [exams, setExams] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [alertsCount, setAlertsCount] = useState(0);

  const fetchDashboardData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [studentsData, invigilatorsData, examsData, sessionsData] =
        await Promise.allSettled([
          listStudents(undefined, 500, 0),
          listInvigilators(false),
          listExams(),
          listGroupSessions(),
        ]);

      if (studentsData.status === "fulfilled") {
        setStudentsCount(studentsData.value.length);
      }
      if (invigilatorsData.status === "fulfilled") {
        setInvigilatorsCount(invigilatorsData.value.length);
        setActiveInvigilatorsCount(
          invigilatorsData.value.filter((i) => i.status === "ACTIVE").length,
        );
      }
      if (examsData.status === "fulfilled") {
        setExams(examsData.value);
      }
      if (sessionsData.status === "fulfilled") {
        setSessions(sessionsData.value);
        // Try fetching alerts for the first exam if available
        const firstExamId = sessionsData.value[0]?.exam_id;
        if (firstExamId) {
          try {
            const alerts = await listAlerts(firstExamId, { limit: 100 });
            setAlertsCount(
              alerts.filter((a) => a.status === "UNACKNOWLEDGED").length,
            );
          } catch {
            setAlertsCount(0);
          }
        }
      }
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchDashboardData();
  }, [fetchDashboardData]);

  // Derived metrics from real group session records
  const scheduledSessions = sessions.filter(
    (s) => s.status === "SCHEDULED",
  ).length;
  const activeSessions = sessions.filter(
    (s) => s.status === "IN_PROGRESS" || s.status === "LIVE",
  ).length;
  const completedSessions = sessions.filter(
    (s) => s.status === "COMPLETED",
  ).length;
  const pendingAssignments = sessions.filter(
    (s) => s.assignment_status === "PENDING",
  ).length;
  const upcomingExams = exams.filter(
    (e) =>
      !e.scheduled_start ||
      new Date(e.scheduled_start).getTime() >= nowTime,
  ).length;

  const recentActivity = sessions.slice(0, 5);

  return (
    <div className="space-y-8 w-full">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="np-badge np-badge-info mb-2">
            University Administration Overview
          </span>
          <h1 className="np-page-title flex items-center gap-3">
            <Activity className="w-7 h-7 text-[#60A5FA]" />
            Institutional Examination Operations
          </h1>
          <p className="text-sm text-[#B8C4D6] mt-1">
            Real-time examination oversight, invigilator duty assignments, and AI telemetry
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <button
            onClick={() => void fetchDashboardData()}
            disabled={loading}
            className="np-btn np-btn-secondary"
            title="Refresh dashboard data"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <Link
            to="/app/sessions"
            className="np-btn np-btn-primary font-semibold"
          >
            <Plus className="w-4 h-4" /> New Group Session
          </Link>
        </div>
      </div>

      {/* Error alert */}
      {error && (
        <div
          role="alert"
          className="p-4 rounded-xl bg-[#F87171]/15 border border-[#F87171]/45 text-[#F87171] text-sm flex items-center justify-between gap-3"
        >
          <span>{error}</span>
          <button
            onClick={() => void fetchDashboardData()}
            className="underline text-[#F1F5F9] hover:text-[#B8C4D6] font-medium"
          >
            Retry
          </button>
        </div>
      )}

      {/* Primary KPI Grid (8 Metrics from Backend) */}
      <section
        aria-label="Institutional KPI Overview"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5"
      >
        <KpiCard
          label="Total Students"
          value={studentsCount}
          subtext="Enrolled across courses"
          icon={GraduationCap}
          to="/app/admin/students"
        />
        <KpiCard
          label="Active Invigilators"
          value={`${activeInvigilatorsCount} / ${invigilatorsCount}`}
          subtext="Verified staff ready"
          icon={UserCheck}
          to="/app/admin/invigilators"
        />
        <KpiCard
          label="Upcoming Exams"
          value={upcomingExams}
          subtext={`${exams.length} configured`}
          icon={Calendar}
          to="/app/exams"
        />
        <KpiCard
          label="Scheduled Sessions"
          value={scheduledSessions}
          subtext="Group sittings planned"
          icon={CalendarClock}
          to="/app/sessions"
        />
        <KpiCard
          label="Active Sessions"
          value={activeSessions}
          subtext={activeSessions > 0 ? "Live monitoring ongoing" : "None currently in progress"}
          icon={Radio}
          highlight={activeSessions > 0}
          to="/app/live-monitoring"
        />
        <KpiCard
          label="Completed Sessions"
          value={completedSessions}
          subtext="Finished examination sittings"
          icon={CheckCircle2}
          to="/app/sessions"
        />
        <KpiCard
          label="Pending Assignments"
          value={pendingAssignments}
          subtext={pendingAssignments > 0 ? "Awaiting invigilator acceptance" : "All assignments confirmed"}
          icon={Clock}
          alert={pendingAssignments > 0}
          to="/app/sessions"
        />
        <KpiCard
          label="Active AI Alerts"
          value={alertsCount}
          subtext="Requiring proctor review"
          icon={ShieldAlert}
          alert={alertsCount > 0}
          to="/app/alerts"
        />
      </section>

      {/* Main Navigation Portals */}
      <section aria-label="Administrative Portal Navigation" className="space-y-4">
        <h2 className="np-section-title">
          Management &amp; Oversight Portals
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          <NavTile
            title="Invigilator Management"
            subtitle="Account onboarding, credential delivery, status toggles & duty logs"
            icon={UserCog}
            to="/app/admin/invigilators"
            actionLabel="Manage Staff"
          />
          <NavTile
            title="Examination Management"
            subtitle="Courses, examination rulesets, durations & monitoring policies"
            icon={CalendarClock}
            to="/app/exams"
            actionLabel="Configure Exams"
          />
          <NavTile
            title="Group Session Management"
            subtitle="4-step scheduling wizard, multi-student rosters & conflict validation"
            icon={Users}
            to="/app/sessions"
            actionLabel="Manage Sessions"
          />
          <NavTile
            title="Live Monitoring & Feeds"
            subtitle="Real-time multi-student video tiles, face detection & biometric telemetry"
            icon={Video}
            to="/app/live-monitoring"
            actionLabel="Launch Monitoring"
          />
          <NavTile
            title="Active AI Alerts"
            subtitle="Real-time SSE event stream, severity filters, review notes & resolution"
            icon={Bell}
            to="/app/alerts"
            actionLabel="Review Alerts"
          />
          <NavTile
            title="Reports & Analytics"
            subtitle="Exam summaries, student-wise activity timelines & 15-point reports"
            icon={FileText}
            to="/app/reports"
            actionLabel="Open Reports"
          />
          <NavTile
            title="AI Intelligence Hub"
            subtitle="NeuroProctor-grounded cross-session Q&A, diagnostic checks & LMS sync"
            icon={Sparkles}
            to="/app/assistant"
            actionLabel="Ask Assistant"
          />
          <NavTile
            title="Institution & Directory"
            subtitle="Institutional identity, department rosters & demo university dataset"
            icon={GraduationCap}
            to="/app/admin/directory"
            actionLabel="View Directory"
          />
          <NavTile
            title="Settings & Governance"
            subtitle="Biometric retention policies, security controls & institution profile"
            icon={Settings}
            to="/app/settings"
            actionLabel="Configure"
          />
        </div>
      </section>

      {/* Recent Examination Activity Table */}
      <section className="np-card space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="np-section-title flex items-center gap-2.5">
              <Clock className="w-5 h-5 text-[#60A5FA]" />
              Recent Examination Activity
            </h2>
            <p className="text-[13px] text-[#94A3B8] mt-1">
              Live status of recent examination group sessions and invigilator responses
            </p>
          </div>
          <Link
            to="/app/sessions"
            className="text-sm font-medium text-[#60A5FA] hover:text-[#93C5FD] flex items-center gap-1.5"
          >
            All Sessions <ExternalLink className="w-4 h-4" />
          </Link>
        </div>

        {recentActivity.length === 0 ? (
          <div className="p-10 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
            {loading ? "Loading examination activity..." : "No recent examination sessions found."}
          </div>
        ) : (
          <div className="np-table-wrap">
            <table className="np-table">
              <thead>
                <tr>
                  <th>Session Code</th>
                  <th>Title / Exam</th>
                  <th>Scheduled Start</th>
                  <th>Invigilator</th>
                  <th>Candidates</th>
                  <th>Session Status</th>
                  <th>Duty Status</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {recentActivity.map((s) => (
                  <tr key={s.id}>
                    <td className="font-mono font-semibold text-[#60A5FA] whitespace-nowrap">{s.session_code}</td>
                    <td>
                      <div className="font-semibold text-[#F1F5F9]">{s.title}</div>
                      <div className="text-[13px] text-[#94A3B8] mt-0.5">{s.course_code} · {s.exam_title}</div>
                    </td>
                    <td className="text-[#B8C4D6]">{fmt(s.scheduled_start)}</td>
                    <td className="text-[#F1F5F9]">
                      {s.primary_invigilator_name || "Unassigned"}
                    </td>
                    <td className="text-[#B8C4D6] whitespace-nowrap">{s.participant_count} candidates</td>
                    <td>
                      <span
                        className={`np-badge ${
                          s.status === "COMPLETED"
                            ? "np-badge-neutral"
                            : s.status === "LIVE" || s.status === "IN_PROGRESS"
                            ? "np-badge-success"
                            : s.status === "CANCELLED" || s.status === "CANCELED"
                            ? "np-badge-danger"
                            : "np-badge-info"
                        }`}
                      >
                        {s.status}
                      </span>
                    </td>
                    <td>
                      <AssignmentBadge status={s.assignment_status} />
                    </td>
                    <td className="text-right whitespace-nowrap">
                      <Link
                        to={`/app/sessions`}
                        className="np-btn np-btn-sm np-btn-secondary"
                      >
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function KpiCard({
  label,
  value,
  subtext,
  icon: Icon,
  highlight = false,
  alert = false,
  to,
}) {
  const content = (
    <div
      className={`p-5 border rounded-xl transition-colors duration-150 block ${
        alert
          ? "border-[#FBBF24]/55 bg-[#151D2E] hover:bg-[#202C42]"
          : highlight
          ? "border-[#60A5FA]/55 bg-[#151D2E] hover:bg-[#202C42]"
          : "border-[#303D52] bg-[#151D2E] hover:bg-[#202C42]"
      }`}
    >
      <div className="flex items-center justify-between mb-3">
        <span className="text-[13px] font-medium text-[#B8C4D6]">
          {label}
        </span>
        <div
          className={`p-2 rounded-lg border ${
            alert
              ? "bg-[#FBBF24]/15 border-[#FBBF24]/35 text-[#FBBF24]"
              : highlight
              ? "bg-[#60A5FA]/15 border-[#60A5FA]/35 text-[#60A5FA]"
              : "bg-[#202C42] border-[#303D52] text-[#60A5FA]"
          }`}
        >
          <Icon className="w-5 h-5" />
        </div>
      </div>
      <div className="np-stat-value">
        {value}
      </div>
      <p className="text-[13px] text-[#94A3B8] mt-1.5 truncate">
        {subtext}
      </p>
    </div>
  );

  return to ? <Link to={to}>{content}</Link> : content;
}

function NavTile({
  title,
  subtitle,
  icon: Icon,
  to,
  actionLabel,
}) {
  return (
    <Link
      to={to}
      className="np-card-interactive flex flex-col justify-between group"
    >
      <div>
        <div className="flex items-center justify-between mb-3.5">
          <div className="p-2.5 border border-[#303D52] bg-[#202C42] rounded-lg">
            <Icon className="w-5 h-5 text-[#60A5FA]" />
          </div>
          <span className="text-[13px] font-medium text-[#60A5FA] group-hover:text-[#93C5FD] transition-colors flex items-center gap-1">
            {actionLabel} <ExternalLink className="w-3.5 h-3.5" />
          </span>
        </div>
        <h3 className="np-card-title">
          {title}
        </h3>
        <p className="text-[13px] text-[#B8C4D6] mt-1.5 leading-relaxed">
          {subtitle}
        </p>
      </div>
    </Link>
  );
}

function AssignmentBadge({ status }) {
  switch (status) {
    case "ACCEPTED":
      return (
        <span className="np-badge np-badge-success">
          <CheckCircle2 className="w-3.5 h-3.5" /> Accepted
        </span>
      );
    case "PENDING":
      return (
        <span className="np-badge np-badge-warning">
          <Clock className="w-3.5 h-3.5" /> Pending
        </span>
      );
    case "EXPIRED":
      return (
        <span className="np-badge np-badge-warning">
          <Clock className="w-3.5 h-3.5" /> Expired
        </span>
      );
    case "DECLINED":
      return (
        <span className="np-badge np-badge-danger">
          Declined
        </span>
      );
    case "REVOKED":
      return (
        <span className="np-badge np-badge-neutral">
          Revoked
        </span>
      );
    default:
      return (
        <span className="np-badge np-badge-neutral">
          {status}
        </span>
      );
  }
}
