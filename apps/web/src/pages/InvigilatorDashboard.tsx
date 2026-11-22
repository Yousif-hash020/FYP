import React, { useCallback, useContext, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  ExternalLink,
  Eye,
  FileText,
  Play,
  Radio,
  RefreshCw,
  Search,
  Sparkles,
  Users,
  Video,
  XCircle,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import {
  listGroupSessions,
  respondToAssignment,
  startGroupSession,
  type GroupSessionResponse,
} from "../services/groupSessionService";
import { apiErrorMessage } from "../services/httpClient";

const fmt = (d: string | null | undefined) =>
  d
    ? new Date(d).toLocaleString([], {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

const fmtTime = (d: string | null | undefined) =>
  d
    ? new Date(d).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

export default function InvigilatorDashboard() {
  const { user } = useContext(AuthContext);
  const navigate = useNavigate();

  const [sessions, setSessions] = useState<GroupSessionResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [actionSuccessMsg, setActionSuccessMsg] = useState("");
  const [activeTab, setActiveTab] = useState<"ALL" | "SCHEDULED" | "LIVE" | "COMPLETED">("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [declineTarget, setDeclineTarget] = useState<GroupSessionResponse | null>(null);
  const [declineReason, setDeclineReason] = useState("");

  const fetchDuties = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      // Backend automatically scopes listGroupSessions for invigilators to their assigned duties
      const data = await listGroupSessions();
      setSessions(data || []);
    } catch (err) {
      setError(apiErrorMessage(err));
      setSessions([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchDuties();

    // Auto-refresh on focus or every 10s to keep authoritative lifecycle states in sync
    const handleFocus = () => {
      void fetchDuties();
    };
    window.addEventListener("focus", handleFocus);
    const interval = setInterval(() => {
      if (!document.hidden) {
        void fetchDuties();
      }
    }, 10000);

    return () => {
      window.removeEventListener("focus", handleFocus);
      clearInterval(interval);
    };
  }, [fetchDuties]);

  // Handle duty assignment response
  const handleRespond = async (session: GroupSessionResponse, accept: boolean, reason?: string) => {
    setActionLoadingId(session.id);
    setActionSuccessMsg("");
    setError("");
    try {
      await respondToAssignment(session.id, {
        status: accept ? "ACCEPTED" : "DECLINED",
        decline_reason: reason,
      });
      setActionSuccessMsg(
        accept
          ? `Duty confirmed for ${session.course_code || session.title}.`
          : `Duty assignment declined.`
      );
      setDeclineTarget(null);
      setDeclineReason("");
      await fetchDuties();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setActionLoadingId(null);
    }
  };

  // Handle session start
  const handleStartExam = async (session: GroupSessionResponse) => {
    setActionLoadingId(session.id);
    setError("");
    try {
      await startGroupSession(session.id);
      navigate(`/app/live-monitoring?session=${session.session_code}`);
    } catch (err) {
      setError(apiErrorMessage(err));
      setActionLoadingId(null);
    }
  };

  // Filtered views
  const pendingDuties = sessions.filter((s) => s.assignment_status === "PENDING");
  const liveSessions = sessions.filter((s) => s.status === "LIVE");
  const scheduledSessions = sessions.filter((s) => s.status === "SCHEDULED");
  const completedSessions = sessions.filter((s) => s.status === "COMPLETED");

  const displayedSessions = sessions
    .filter((s) => {
      if (activeTab === "SCHEDULED") return s.status === "SCHEDULED";
      if (activeTab === "LIVE") return s.status === "LIVE";
      if (activeTab === "COMPLETED") return s.status === "COMPLETED";
      return true;
    })
    .filter((s) => {
      if (!searchQuery.trim()) return true;
      const q = searchQuery.toLowerCase();
      return (
        s.title.toLowerCase().includes(q) ||
        (s.session_code && s.session_code.toLowerCase().includes(q)) ||
        (s.course_code && s.course_code.toLowerCase().includes(q)) ||
        (s.room_location && s.room_location.toLowerCase().includes(q))
      );
    });

  // Calculate start permission (Allow within 15-minute early start grace window: 900 seconds)
  const now = Date.now();
  const EARLY_START_WINDOW_MS = 15 * 60 * 1000;
  const canStartSession = (s: GroupSessionResponse) => {
    if (s.status !== "SCHEDULED") return false;
    if (!s.scheduled_start) return true;
    const startMs = new Date(s.scheduled_start).getTime();
    return now >= (startMs - EARLY_START_WINDOW_MS);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Top Header */}
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-blue-500/10 border border-blue-500/30 text-blue-300">
              Invigilator Portal
            </span>
          </div>
          <h1
            className="text-2xl font-bold uppercase tracking-widest text-white mt-1 flex items-center gap-3"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            <Activity className="w-6 h-6 text-emerald-400" />
            My Examination Duties
          </h1>
          <p className="text-xs text-white/70 font-mono mt-1">
            Welcome, <strong className="text-white">{user?.name || "Invigilator"}</strong> ({user?.email}). Manage your assigned examination sittings and real-time surveillance.
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <button
            onClick={() => void fetchDuties()}
            disabled={loading}
            className="inline-flex items-center gap-2 border border-white/20 bg-white/5 hover:bg-white/10 px-4 py-2 text-xs font-mono uppercase tracking-widest text-white"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
      </header>

      {/* Notifications / Alerts */}
      {error && (
        <div role="alert" className="p-4 bg-red-950/40 border border-red-500/60 rounded-lg text-red-200 text-xs font-mono flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError("")} className="underline text-red-300 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      {actionSuccessMsg && (
        <div role="status" className="p-4 bg-emerald-950/40 border border-emerald-500/60 rounded-lg text-emerald-200 text-xs font-mono flex items-center justify-between">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" /> {actionSuccessMsg}
          </span>
          <button onClick={() => setActionSuccessMsg("")} className="underline text-emerald-300 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      {/* Live Examination Duty Banner - ONLY displays if an assigned session is LIVE */}
      {liveSessions.length > 0 && (
        <div className="p-5 bg-emerald-950/50 border border-emerald-500/80 rounded-xl flex flex-col md:flex-row md:items-center justify-between gap-4 font-mono shadow-2xl animate-fade-in">
          <div className="flex items-start gap-3">
            <Radio className="w-6 h-6 text-emerald-400 shrink-0 mt-0.5 animate-pulse" />
            <div>
              <span className="text-emerald-300 font-bold uppercase text-xs tracking-wider block">
                ● Your Examination Sitting is Currently Live
              </span>
              <h2 className="text-white text-base font-bold mt-0.5">
                {liveSessions[0].title}
              </h2>
              <div className="flex flex-wrap items-center gap-3 text-xs text-emerald-200/80 mt-1">
                <span>Code: <strong className="text-white">{liveSessions[0].session_code}</strong></span>
                <span>•</span>
                <span>Room: <strong className="text-white">{liveSessions[0].room_location || "Station Alpha"}</strong></span>
                <span>•</span>
                <span>Candidates: <strong className="text-white">{liveSessions[0].participant_count || 0}</strong></span>
                <span>•</span>
                <span>Started: <strong className="text-white">{fmtTime(liveSessions[0].actual_start || liveSessions[0].scheduled_start)}</strong></span>
              </div>
            </div>
          </div>
          <Link
            to={`/app/live-monitoring?session=${liveSessions[0].session_code}`}
            className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs uppercase tracking-widest rounded text-center shrink-0 shadow-lg shadow-emerald-900/40 transition-all flex items-center justify-center gap-2"
          >
            Launch Live Monitoring →
          </Link>
        </div>
      )}

      {/* Duty KPI Overview Cards */}
      <section aria-label="Duty Overview KPIs" className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <DutyKpiCard
          label="Pending Duties"
          value={pendingDuties.length}
          subtext={pendingDuties.length > 0 ? "Response confirmation required" : "All duties confirmed"}
          icon={Clock}
          alert={pendingDuties.length > 0}
          onClick={() => setActiveTab("ALL")}
        />
        <DutyKpiCard
          label="Scheduled Duties"
          value={scheduledSessions.length}
          subtext="Upcoming examination sittings"
          icon={Calendar}
          onClick={() => setActiveTab("SCHEDULED")}
        />
        <DutyKpiCard
          label="Active Live Exam"
          value={liveSessions.length}
          subtext={liveSessions.length > 0 ? "Surveillance stream active" : "None live right now"}
          icon={Radio}
          highlight={liveSessions.length > 0}
          onClick={() => setActiveTab("LIVE")}
        />
        <DutyKpiCard
          label="Completed Sittings"
          value={completedSessions.length}
          subtext="Verified examination history"
          icon={CheckCircle2}
          onClick={() => setActiveTab("COMPLETED")}
        />
      </section>

      {/* Action Required: Pending Duties Section */}
      {pendingDuties.length > 0 && (
        <section aria-label="Pending Duties Action List" className="p-5 bg-amber-950/20 border border-amber-500/40 rounded-xl space-y-4 font-mono">
          <div className="flex items-center gap-2 text-amber-300">
            <AlertCircle className="w-5 h-5 text-amber-400 shrink-0" />
            <h2 className="text-xs uppercase tracking-widest font-bold">
              Action Required: Confirm Duty Assignments ({pendingDuties.length})
            </h2>
          </div>
          <p className="text-[11px] text-white/60">
            You have been assigned to invigilate the following university examination sittings. Please confirm or decline your availability.
          </p>

          <div className="grid gap-3">
            {pendingDuties.map((s) => (
              <div
                key={s.id}
                className="p-4 bg-black/50 border border-amber-500/30 rounded-lg flex flex-col md:flex-row md:items-center justify-between gap-4"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-blue-400 font-bold text-xs">{s.session_code}</span>
                    <span className="text-white/40">•</span>
                    <span className="text-white font-semibold text-xs">{s.title}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-white/60">
                    <span>Course: <strong className="text-white/80">{s.course_code}</strong></span>
                    <span>•</span>
                    <span>Date: <strong className="text-white/80">{fmt(s.scheduled_start)}</strong></span>
                    <span>•</span>
                    <span>Duration: <strong className="text-white/80">{s.duration_minutes} min</strong></span>
                    <span>•</span>
                    <span>Hall: <strong className="text-white/80">{s.room_location || "Assigned Hall"}</strong></span>
                    <span>•</span>
                    <span>Roster: <strong className="text-white/80">{s.participant_count} candidates</strong></span>
                    {s.acceptance_deadline && (
                      <>
                        <span>•</span>
                        <span className="text-amber-300 font-bold">Accept before: {fmt(s.acceptance_deadline)}</span>
                      </>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => void handleRespond(s, true)}
                    disabled={actionLoadingId === s.id}
                    className="px-3.5 py-1.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-bold text-xs uppercase tracking-wider rounded flex items-center gap-1.5 transition-colors"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Accept Duty
                  </button>
                  <button
                    onClick={() => setDeclineTarget(s)}
                    disabled={actionLoadingId === s.id}
                    className="px-3.5 py-1.5 bg-red-600/20 hover:bg-red-600/40 border border-red-500/50 text-red-200 text-xs uppercase tracking-wider rounded flex items-center gap-1.5 transition-colors"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Decline
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Decline Duty Modal */}
      {declineTarget && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="glass-panel p-6 border-red-500/40 max-w-md w-full bg-black/95 rounded-xl space-y-4 font-mono">
            <h3 className="text-sm font-bold uppercase tracking-wider text-red-300 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-red-400" /> Decline Duty Assignment
            </h3>
            <p className="text-xs text-white/70">
              Please state your reason for declining <strong className="text-white">{declineTarget.title}</strong> ({declineTarget.session_code}):
            </p>
            <textarea
              value={declineReason}
              onChange={(e) => setDeclineReason(e.target.value)}
              placeholder="e.g. Schedule conflict with department meeting, out of campus..."
              rows={3}
              className="w-full p-2.5 bg-white/5 border border-white/20 text-white text-xs rounded focus:outline-none focus:border-red-400"
            />
            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => {
                  setDeclineTarget(null);
                  setDeclineReason("");
                }}
                className="px-3 py-1.5 border border-white/20 text-white/60 hover:text-white text-xs uppercase tracking-wider rounded"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleRespond(declineTarget, false, declineReason)}
                disabled={actionLoadingId === declineTarget.id}
                className="px-4 py-1.5 bg-red-600 hover:bg-red-500 text-white font-bold text-xs uppercase tracking-wider rounded"
              >
                Confirm Decline
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Assigned Examination Sessions Table / Cards */}
      <section className="glass-panel p-6 border-white/10 rounded-xl space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-white/10">
          <div>
            <h2 className="text-base font-bold tracking-wider uppercase text-white font-mono flex items-center gap-2">
              <Calendar className="w-4 h-4 text-blue-400" />
              My Assigned Examination Sessions
            </h2>
            <p className="text-xs text-white/50 font-mono mt-0.5">
              Showing sittings assigned to your staff profile
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-white/40" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search duties..."
                className="pl-8 pr-3 py-1 bg-white/5 border border-white/15 text-white text-xs font-mono rounded focus:outline-none focus:border-white/40 w-44"
              />
            </div>

            <div className="flex items-center gap-1 bg-white/5 p-1 rounded border border-white/10 font-mono text-[10px]">
              <TabBtn label="All" active={activeTab === "ALL"} count={sessions.length} onClick={() => setActiveTab("ALL")} />
              <TabBtn label="Scheduled" active={activeTab === "SCHEDULED"} count={scheduledSessions.length} onClick={() => setActiveTab("SCHEDULED")} />
              <TabBtn label="Live" active={activeTab === "LIVE"} count={liveSessions.length} onClick={() => setActiveTab("LIVE")} />
              <TabBtn label="Completed" active={activeTab === "COMPLETED"} count={completedSessions.length} onClick={() => setActiveTab("COMPLETED")} />
            </div>
          </div>
        </div>

        {displayedSessions.length === 0 ? (
          <div className="p-8 text-center border border-white/10 border-dashed rounded text-white/40 text-xs font-mono uppercase tracking-widest">
            {loading ? "Loading assigned duties..." : "No examination duties match this filter."}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="text-[10px] uppercase tracking-wider text-white/40 border-b border-white/10">
                <tr>
                  <th className="pb-3">Session Code</th>
                  <th className="pb-3">Title / Exam</th>
                  <th className="pb-3">Scheduled Time</th>
                  <th className="pb-3">Room</th>
                  <th className="pb-3">Roster</th>
                  <th className="pb-3">Duty Status</th>
                  <th className="pb-3">Session State</th>
                  <th className="pb-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {displayedSessions.map((s) => {
                  const isReadyToStart = canStartSession(s);
                  return (
                    <tr key={s.id} className="hover:bg-white/5 transition-colors">
                      <td className="py-3 font-bold text-blue-400">{s.session_code}</td>
                      <td className="py-3">
                        <div className="font-bold text-white">{s.title}</div>
                        <div className="text-[10px] text-white/40">{s.course_code} · {s.exam_title}</div>
                      </td>
                      <td className="py-3 text-white/70">
                        <div>{fmt(s.scheduled_start)}</div>
                        <div className="text-[10px] text-white/40">{s.duration_minutes} min duration</div>
                      </td>
                      <td className="py-3 text-white/80">{s.room_location || "Station Alpha"}</td>
                      <td className="py-3 text-white/80">{s.participant_count} candidates</td>
                      <td className="py-3">
                        <DutyBadge status={s.assignment_status} />
                      </td>
                      <td className="py-3">
                        <LifecycleBadge status={s.status} />
                      </td>
                      <td className="py-3 text-right">
                        {s.status === "LIVE" ? (
                          <Link
                            to={`/app/live-monitoring?session=${s.session_code}`}
                            className="px-3 py-1 bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-[10px] uppercase tracking-wider rounded inline-flex items-center gap-1 shadow-md shadow-emerald-950"
                          >
                            <Eye className="w-3 h-3" /> Monitor
                          </Link>
                        ) : s.status === "SCHEDULED" && s.assignment_status === "ACCEPTED" ? (
                          <div className="inline-flex items-center gap-2">
                            <Link
                              to={`/app/live-monitoring?session=${s.session_code}`}
                              className="px-2.5 py-1 bg-slate-700/60 hover:bg-slate-600 border border-slate-500/50 text-slate-200 text-[10px] font-mono font-bold uppercase tracking-wider rounded inline-flex items-center gap-1"
                              title="Early Camera Setup & Hardware Preparation Mode"
                            >
                              <Video className="w-3 h-3 text-cyan-400" /> Prepare Camera
                            </Link>
                            {isReadyToStart ? (
                              <button
                                onClick={() => void handleStartExam(s)}
                                disabled={actionLoadingId === s.id}
                                className="px-3 py-1 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-bold text-[10px] uppercase tracking-wider rounded inline-flex items-center gap-1"
                              >
                                <Play className="w-3 h-3" /> Start Exam
                              </button>
                            ) : (
                              <span className="text-[10px] text-amber-300/90 border border-amber-500/30 bg-amber-950/20 px-2 py-0.5 rounded font-mono">
                                Starts {fmtTime(s.scheduled_start)}
                              </span>
                            )}
                          </div>
                        ) : s.status === "COMPLETED" ? (
                          <Link
                            to={`/app/reports`}
                            className="px-2.5 py-1 text-[10px] border border-white/20 text-white/70 hover:text-white hover:bg-white/10 uppercase tracking-widest inline-flex items-center gap-1 rounded"
                          >
                            <FileText className="w-3 h-3" /> Report
                          </Link>
                        ) : s.assignment_status === "PENDING" ? (
                          <button
                            onClick={() => void handleRespond(s, true)}
                            disabled={actionLoadingId === s.id}
                            className="px-2.5 py-1 text-[10px] bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500/50 text-amber-200 uppercase tracking-widest rounded"
                          >
                            Accept
                          </button>
                        ) : s.assignment_status === "EXPIRED" ? (
                          <span className="text-[10px] text-amber-400/80 border border-amber-500/30 bg-amber-950/20 px-2 py-0.5 rounded font-mono">
                            Expired
                          </span>
                        ) : (
                          <span className="text-white/30 text-[10px]">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Invigilator Surveillance Quick Access Portals */}
      <section aria-label="Surveillance Tools" className="space-y-3">
        <h2 className="text-xs uppercase tracking-[0.3em] font-mono text-white/50">
          Proctoring & Monitoring Portals
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <InvigilatorPortalTile
            title="Live Surveillance Station"
            subtitle="Real-time multi-candidate AI HUD, roll number badges & ArcFace verification"
            icon={Video}
            to="/app/live-monitoring"
            action="Open HUD"
          />
          <InvigilatorPortalTile
            title="Assigned Alerts Center"
            subtitle="Real-time misconduct warnings, phone alerts & candidate observation flags"
            icon={AlertTriangle}
            to="/app/alerts"
            action="Review Flags"
          />
          <InvigilatorPortalTile
            title="Attendance & Reports"
            subtitle="Verified attendance logs, biometric confidence & sitting transcripts"
            icon={FileText}
            to="/app/reports"
            action="View Records"
          />
          <InvigilatorPortalTile
            title="NeuroProctor AI"
            subtitle="Direct natural-language assistant for session queries and roster checks"
            icon={Sparkles}
            to="/app/assistant"
            action="Ask Assistant"
          />
        </div>
      </section>
    </div>
  );
}

function DutyKpiCard({
  label,
  value,
  subtext,
  icon: Icon,
  highlight = false,
  alert = false,
  onClick,
}: {
  label: string;
  value: number | string;
  subtext: string;
  icon: typeof Activity;
  highlight?: boolean;
  alert?: boolean;
  onClick?: () => void;
}) {
  return (
    <div
      onClick={onClick}
      className={`glass-panel p-4 border rounded-xl transition-all duration-200 cursor-pointer ${
        alert
          ? "border-amber-500/50 bg-amber-950/20 hover:border-amber-400"
          : highlight
          ? "border-emerald-500/50 bg-emerald-950/20 hover:border-emerald-400"
          : "border-white/10 hover:border-white/30 bg-black/40"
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
              ? "bg-emerald-500/20 text-emerald-300"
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
}

function InvigilatorPortalTile({
  title,
  subtitle,
  icon: Icon,
  to,
  action,
}: {
  title: string;
  subtitle: string;
  icon: typeof Activity;
  to: string;
  action: string;
}) {
  return (
    <Link
      to={to}
      className="glass-panel p-4 border border-white/10 hover:border-white/30 hover:bg-white/5 rounded-xl transition-all flex flex-col justify-between group"
    >
      <div>
        <div className="flex items-center justify-between mb-2">
          <div className="p-2 border border-white/10 bg-white/5 rounded">
            <Icon className="w-4 h-4 text-blue-400 group-hover:text-blue-300" />
          </div>
          <span className="text-[9px] uppercase tracking-widest font-mono text-white/40 group-hover:text-white flex items-center gap-1">
            {action} <ExternalLink className="w-2.5 h-2.5" />
          </span>
        </div>
        <h3
          className="text-xs font-bold tracking-wider uppercase text-white"
          style={{ fontFamily: "'Space Grotesk', sans-serif" }}
        >
          {title}
        </h3>
        <p className="text-[10px] text-white/50 font-mono mt-1 leading-relaxed">
          {subtitle}
        </p>
      </div>
    </Link>
  );
}

function TabBtn({
  label,
  active,
  count,
  onClick,
}: {
  label: string;
  active: boolean;
  count: number;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-2.5 py-1 rounded transition-colors uppercase tracking-wider ${
        active
          ? "bg-white/20 text-white font-bold"
          : "text-white/50 hover:text-white hover:bg-white/5"
      }`}
    >
      {label} ({count})
    </button>
  );
}

function DutyBadge({ status }: { status?: string }) {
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
    default:
      return (
        <span className="px-2 py-0.5 text-[9px] font-mono uppercase text-white/50">
          {status || "Unassigned"}
        </span>
      );
  }
}

function LifecycleBadge({ status }: { status: string }) {
  switch (status) {
    case "LIVE":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-emerald-500/20 border border-emerald-400 text-emerald-300 font-bold animate-pulse">
          ● Live
        </span>
      );
    case "SCHEDULED":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-blue-500/10 border border-blue-500/30 text-blue-300">
          Scheduled
        </span>
      );
    case "COMPLETED":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-white/5 border border-white/20 text-white/50">
          Completed
        </span>
      );
    case "CANCELLED":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-red-500/10 border border-red-500/30 text-red-400">
          Cancelled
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
