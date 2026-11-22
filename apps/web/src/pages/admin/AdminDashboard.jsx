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
import { Link, useNavigate } from "react-router-dom";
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
  const navigate = useNavigate();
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
      new Date(e.scheduled_start).getTime() >= Date.now(),
  ).length;

  const recentActivity = sessions.slice(0, 5);

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-blue-500/10 border border-blue-500/30 text-blue-300">
              University Administration Overview
            </span>
          </div>
          <h1
            className="text-2xl font-bold text-white tracking-widest uppercase flex items-center gap-3"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            <Activity className="w-6 h-6 text-blue-400" />
            Institutional Examination Operations
          </h1>
          <p className="text-xs text-white/50 tracking-[0.2em] uppercase mt-1">
            Real-time examination oversight, invigilator duty assignments, and AI telemetry
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => void fetchDashboardData()}
            disabled={loading}
            className="p-2 border border-white/10 text-white/60 hover:text-white hover:bg-white/5 flex items-center gap-2 text-xs uppercase tracking-widest font-mono"
            title="Refresh dashboard data"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <Link
            to="/app/sessions"
            className="px-4 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold flex items-center gap-2"
          >
            <Plus className="w-4 h-4" /> New Group Session
          </Link>
        </div>
      </div>

      {/* Error alert */}
      {error && (
        <div
          role="alert"
          className="p-4 bg-red-500/10 border border-red-500/30 text-red-200 text-xs font-mono flex items-center justify-between"
        >
          <span>{error}</span>
          <button
            onClick={() => void fetchDashboardData()}
            className="underline hover:text-white"
          >
            Retry
          </button>
        </div>
      )}

      {/* Primary KPI Grid (9 Metrics from Backend) */}
      <section
        aria-label="Institutional KPI Overview"
        className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-4"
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
        <h2 className="text-xs uppercase tracking-[0.3em] font-mono text-white/50">
          Management & Oversight Portals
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
            subtitle="Gemini-grounded cross-session Q&A, diagnostic checks & LMS sync"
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
      <section className="glass-panel p-6 border-white/10 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold tracking-widest uppercase text-white font-mono flex items-center gap-2">
              <Clock className="w-4 h-4 text-blue-400" />
              Recent Examination Activity
            </h2>
            <p className="text-[11px] text-white/40 font-mono mt-0.5">
              Live status of recent examination group sessions and invigilator responses
            </p>
          </div>
          <Link
            to="/app/sessions"
            className="text-xs uppercase tracking-widest text-blue-400 hover:text-blue-300 font-mono flex items-center gap-1"
          >
            All Sessions <ExternalLink className="w-3 h-3" />
          </Link>
        </div>

        {recentActivity.length === 0 ? (
          <div className="p-8 text-center border border-white/10 border-dashed text-white/30 text-xs font-mono uppercase tracking-widest">
            {loading ? "Loading examination activity..." : "No recent examination sessions found."}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="text-[10px] uppercase tracking-wider text-white/40 border-b border-white/10">
                <tr>
                  <th className="pb-3">Session Code</th>
                  <th className="pb-3">Title / Exam</th>
                  <th className="pb-3">Scheduled Start</th>
                  <th className="pb-3">Invigilator</th>
                  <th className="pb-3">Candidates</th>
                  <th className="pb-3">Session Status</th>
                  <th className="pb-3">Duty Status</th>
                  <th className="pb-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {recentActivity.map((s) => (
                  <tr key={s.id} className="hover:bg-white/5 transition-colors">
                    <td className="py-3 font-bold text-blue-400">{s.session_code}</td>
                    <td className="py-3">
                      <div className="font-bold text-white">{s.title}</div>
                      <div className="text-[10px] text-white/40">{s.course_code} · {s.exam_title}</div>
                    </td>
                    <td className="py-3 text-white/70">{fmt(s.scheduled_start)}</td>
                    <td className="py-3">
                      <span className="text-white/80">{s.primary_invigilator_name || "Unassigned"}</span>
                    </td>
                    <td className="py-3 text-white/80">{s.participant_count} candidates</td>
                    <td className="py-3">
                      <span
                        className={`inline-block px-2 py-0.5 rounded text-[9px] font-mono uppercase font-bold border ${
                          s.status === "COMPLETED"
                            ? "bg-slate-500/10 border-slate-500/30 text-slate-300"
                            : s.status === "LIVE" || s.status === "IN_PROGRESS"
                            ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-300 animate-pulse"
                            : s.status === "CANCELLED" || s.status === "CANCELED"
                            ? "bg-gray-500/10 border-gray-500/30 text-gray-400"
                            : "bg-blue-500/10 border-blue-500/30 text-blue-300"
                        }`}
                      >
                        {s.status}
                      </span>
                    </td>
                    <td className="py-3">
                      <AssignmentBadge status={s.assignment_status} />
                    </td>
                    <td className="py-3 text-right">
                      <Link
                        to={`/app/sessions`}
                        className="px-2.5 py-1 text-[10px] border border-white/20 text-white/70 hover:text-white hover:bg-white/10 uppercase tracking-widest inline-block"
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
      className={`glass-panel p-5 border transition-all duration-200 block ${
        alert
          ? "border-amber-500/40 bg-amber-950/10 hover:border-amber-400"
          : highlight
          ? "border-blue-500/40 bg-blue-950/10 hover:border-blue-400"
          : "border-white/10 hover:border-white/30"
      }`}
    >
      <div className="flex items-center justify-between mb-2">
        <span className="text-[10px] font-mono uppercase tracking-wider text-white/50">
          {label}
        </span>
        <div
          className={`p-1.5 rounded ${
            alert
              ? "bg-amber-500/20 text-amber-300"
              : highlight
              ? "bg-blue-500/20 text-blue-300"
              : "bg-white/5 text-white/60"
          }`}
        >
          <Icon className="w-4 h-4" />
        </div>
      </div>
      <div className="text-2xl font-bold font-mono text-white tracking-tight">
        {value}
      </div>
      <p className="text-[10px] text-white/40 font-mono mt-1 truncate">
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
      className="glass-panel p-5 border-white/10 hover:bg-white/5 hover:border-white/20 transition-all flex flex-col justify-between group"
    >
      <div>
        <div className="flex items-center justify-between mb-3">
          <div className="p-2 border border-white/10 bg-white/5 rounded">
            <Icon className="w-5 h-5 text-blue-400 group-hover:text-blue-300 transition-colors" />
          </div>
          <span className="text-[9px] uppercase tracking-widest font-mono text-white/40 group-hover:text-white/70 transition-colors flex items-center gap-1">
            {actionLabel} <ExternalLink className="w-2.5 h-2.5" />
          </span>
        </div>
        <h3
          className="text-sm font-bold tracking-wider uppercase text-white"
          style={{ fontFamily: "'Space Grotesk', sans-serif" }}
        >
          {title}
        </h3>
        <p className="text-[11px] text-white/50 font-mono mt-1.5 leading-relaxed">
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
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
          <CheckCircle2 className="w-2.5 h-2.5" /> Accepted
        </span>
      );
    case "PENDING":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-amber-500/10 border border-amber-500/30 text-amber-400">
          <Clock className="w-2.5 h-2.5" /> Pending
        </span>
      );
    case "EXPIRED":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-amber-500/20 border border-amber-500/50 text-amber-300">
          <Clock className="w-2.5 h-2.5" /> Expired
        </span>
      );
    case "DECLINED":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-red-500/10 border border-red-500/30 text-red-400">
          Declined
        </span>
      );
    case "REVOKED":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-white/5 border border-white/20 text-white/40">
          Revoked
        </span>
      );
    default:
      return (
        <span className="px-2 py-0.5 text-[9px] font-mono uppercase text-white/50">
          {status}
        </span>
      );
  }
}
