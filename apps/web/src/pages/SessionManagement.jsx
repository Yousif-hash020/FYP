import React, { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Calendar,
  CalendarClock,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  FileText,
  Lock,
  Play,
  Radio,
  RefreshCw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  User,
  UserCheck,
  Users,
  Video,
  X,
  XCircle,
} from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { hasRole } from "../services/authorizationService";
import AdminSessions from "./admin/AdminSessions";
import {
  getGroupSession,
  listGroupSessions,
  respondToAssignment,
} from "../services/groupSessionService";
import { apiErrorMessage } from "../services/httpClient";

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

export default function SessionManagement() {
  const { user, authorization } = useContext(AuthContext);
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  // Role check: use authorization context assignments and user role
  const userRole = user?.role?.toLowerCase() || "";
  const isAdmin =
    hasRole(authorization, ["university_admin", "exam_admin"]) ||
    userRole === "university_admin" ||
    userRole === "exam_admin" ||
    userRole === "admin";

  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const initialTab = searchParams.get("tab") || "OVERVIEW";
  const [tab, setTab] = useState(initialTab); // OVERVIEW | PENDING | ACCEPTED | ACTIVE | COMPLETED | DECLINED
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Decline Modal
  const [declineTarget, setDeclineTarget] = useState(null);
  const [declineReason, setDeclineReason] = useState("");
  const [responding, setResponding] = useState(false);

  // Roster View Modal
  const [rosterSession, setRosterSession] = useState(null);

  const fetchInvigilatorSessions = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const data = await listGroupSessions();
      setSessions(data || []);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAdmin) {
      void fetchInvigilatorSessions();
    }
  }, [isAdmin, fetchInvigilatorSessions]);

  // If user is Admin, render full Admin Group Session management view
  if (isAdmin) {
    return <AdminSessions />;
  }

  // Invigilator categorization
  const pendingSessions = sessions.filter((s) => s.assignment_status === "PENDING");
  const acceptedSessions = sessions.filter((s) => s.assignment_status === "ACCEPTED");
  const activeSessions = acceptedSessions.filter(
    (s) => s.status === "LIVE" || s.status === "IN_PROGRESS" || s.status === "SCHEDULED",
  );
  const completedSessions = sessions.filter((s) => s.status === "COMPLETED");
  const declinedSessions = sessions.filter((s) => s.assignment_status === "DECLINED");

  const nextUpcoming = acceptedSessions[0] || pendingSessions[0];

  const handleAccept = async (s) => {
    try {
      setResponding(true);
      setError("");
      await respondToAssignment(s.id, "ACCEPT");
      setSuccessMsg(`Assignment accepted for ${s.title}! You are now authorized to monitor this session.`);
      void fetchInvigilatorSessions();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setResponding(false);
    }
  };

  const handleDeclineSubmit = async () => {
    if (!declineTarget) return;
    try {
      setResponding(true);
      setError("");
      await respondToAssignment(declineTarget.id, "DECLINE", declineReason || undefined);
      setSuccessMsg(
        `Assignment declined for ${declineTarget.title}. The examinations office has been alerted for reassignment.`,
      );
      setDeclineTarget(null);
      setDeclineReason("");
      void fetchInvigilatorSessions();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setResponding(false);
    }
  };

  const handleViewRoster = async (s) => {
    // Security check: Only accepted assignments unlock student rosters!
    if (s.assignment_status !== "ACCEPTED") {
      setError("Protected data notice: Student roster is strictly locked until assignment acceptance.");
      return;
    }
    try {
      const full = await getGroupSession(s.id);
      setRosterSession(full);
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6 flex flex-col min-h-[calc(100vh-120px)]">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 shrink-0">
        <div>
          <h1
            className="text-2xl font-bold text-white tracking-widest uppercase flex items-center gap-3"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            <Video className="w-6 h-6 text-blue-400" /> Invigilator Examination Portal
          </h1>
          <p className="text-xs text-white/50 tracking-[0.2em] uppercase mt-1">
            Review assignment invitations, accept duties, and launch examination monitoring
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/app/assistant"
            className="p-2 border border-white/10 text-white/70 hover:text-white hover:bg-white/5 flex items-center gap-1.5 text-xs uppercase tracking-widest font-mono"
            title="Ask AI Assistant"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-400" /> Assistant
          </Link>
          <Link
            to="/app/reports"
            className="p-2 border border-white/10 text-white/70 hover:text-white hover:bg-white/5 flex items-center gap-1.5 text-xs uppercase tracking-widest font-mono"
            title="Session Reports"
          >
            <FileText className="w-3.5 h-3.5 text-blue-400" /> Reports
          </Link>
          <button
            onClick={() => void fetchInvigilatorSessions()}
            disabled={loading}
            className="p-2 border border-white/10 text-white/50 hover:text-white hover:bg-white/5 flex items-center gap-2 text-xs uppercase tracking-widest font-mono"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-center justify-between font-mono">
          <span>{error}</span>
          <button onClick={() => setError("")}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
      {successMsg && (
        <div data-testid="success-banner" className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center justify-between font-mono">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Invigilator Sections / Navigation Tabs */}
      <div className="flex border-b border-white/10 text-xs font-mono uppercase tracking-widest overflow-x-auto">
        <button
          onClick={() => setTab("OVERVIEW")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "OVERVIEW"
              ? "border-blue-500 text-blue-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Activity className="w-4 h-4" /> Dashboard Overview
        </button>
        <button
          onClick={() => setTab("PENDING")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "PENDING"
              ? "border-yellow-500 text-yellow-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Clock className="w-4 h-4" /> Pending Assignments ({pendingSessions.length})
        </button>
        <button
          onClick={() => setTab("ACCEPTED")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "ACCEPTED"
              ? "border-emerald-500 text-emerald-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <CheckCircle2 className="w-4 h-4" /> Accepted Sessions ({acceptedSessions.length})
        </button>
        <button
          onClick={() => setTab("ACTIVE")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "ACTIVE"
              ? "border-blue-500 text-blue-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Radio className="w-4 h-4" /> Active Monitoring ({activeSessions.length})
        </button>
        <button
          onClick={() => setTab("COMPLETED")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "COMPLETED"
              ? "border-purple-500 text-purple-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Check className="w-4 h-4" /> Completed Sessions ({completedSessions.length})
        </button>
        <button
          onClick={() => setTab("DECLINED")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "DECLINED"
              ? "border-red-500 text-red-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <XCircle className="w-4 h-4" /> Declined History ({declinedSessions.length})
        </button>
      </div>

      {/* Tab Contents */}
      <div className="flex-1 overflow-y-auto pb-6">
        {loading && (
          <div className="p-12 text-center text-white/40 font-mono text-xs uppercase tracking-widest animate-pulse">
            Loading your assigned examinations...
          </div>
        )}

        {/* 0. OVERVIEW TAB */}
        {!loading && tab === "OVERVIEW" && (
          <div className="space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div
                onClick={() => setTab("PENDING")}
                className={`glass-panel p-4 border cursor-pointer transition-all ${
                  pendingSessions.length > 0
                    ? "border-yellow-500/50 bg-yellow-950/20 hover:border-yellow-400"
                    : "border-white/10 hover:border-white/30"
                }`}
              >
                <div className="flex items-center justify-between text-xs font-mono text-white/50 mb-1">
                  <span>Pending</span>
                  <Clock className="w-3.5 h-3.5 text-yellow-400" />
                </div>
                <div className="text-2xl font-bold font-mono text-white">{pendingSessions.length}</div>
                <p className="text-[10px] text-yellow-400/80 font-mono mt-1">
                  {pendingSessions.length > 0 ? "Action required" : "Up to date"}
                </p>
              </div>

              <div
                onClick={() => setTab("ACCEPTED")}
                className="glass-panel p-4 border border-white/10 hover:border-white/30 cursor-pointer transition-all"
              >
                <div className="flex items-center justify-between text-xs font-mono text-white/50 mb-1">
                  <span>Accepted</span>
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                </div>
                <div className="text-2xl font-bold font-mono text-white">{acceptedSessions.length}</div>
                <p className="text-[10px] text-white/40 font-mono mt-1">Confirmed sittings</p>
              </div>

              <div
                onClick={() => setTab("ACTIVE")}
                className="glass-panel p-4 border border-blue-500/40 bg-blue-950/10 hover:border-blue-400 cursor-pointer transition-all"
              >
                <div className="flex items-center justify-between text-xs font-mono text-white/50 mb-1">
                  <span>Active Duty</span>
                  <Radio className="w-3.5 h-3.5 text-blue-400" />
                </div>
                <div className="text-2xl font-bold font-mono text-white">{activeSessions.length}</div>
                <p className="text-[10px] text-blue-300 font-mono mt-1">Ready for monitoring</p>
              </div>

              <div
                onClick={() => setTab("COMPLETED")}
                className="glass-panel p-4 border border-white/10 hover:border-white/30 cursor-pointer transition-all"
              >
                <div className="flex items-center justify-between text-xs font-mono text-white/50 mb-1">
                  <span>Completed</span>
                  <Check className="w-3.5 h-3.5 text-purple-400" />
                </div>
                <div className="text-2xl font-bold font-mono text-white">{completedSessions.length}</div>
                <p className="text-[10px] text-white/40 font-mono mt-1">Archived sessions</p>
              </div>
            </div>

            {/* Quick Next Duty Banner */}
            {nextUpcoming && (
              <div className="glass-panel p-6 border-blue-500/40 bg-blue-950/20 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] font-mono px-2 py-0.5 bg-blue-500/20 border border-blue-500/40 text-blue-300 uppercase font-bold">
                      {nextUpcoming.session_code}
                    </span>
                    <span className="text-xs text-white/50 font-mono">
                      {nextUpcoming.course_code} · {nextUpcoming.exam_title}
                    </span>
                  </div>
                  <h3
                    className="text-lg font-bold text-white uppercase tracking-wider"
                    style={{ fontFamily: "'Space Grotesk', sans-serif" }}
                  >
                    {nextUpcoming.title}
                  </h3>
                  <div className="flex flex-wrap items-center gap-4 text-xs font-mono text-white/70 mt-2">
                    <span className="flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-blue-400" />
                      {fmt(nextUpcoming.scheduled_start)} ({nextUpcoming.duration_minutes} mins)
                    </span>
                    <span className="flex items-center gap-1.5">
                      <Users className="w-3.5 h-3.5 text-white/40" />
                      {nextUpcoming.participant_count} candidates enrolled
                    </span>
                    {nextUpcoming.room_location && (
                      <span className="text-white/60">Location: {nextUpcoming.room_location}</span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  {nextUpcoming.assignment_status === "ACCEPTED" ? (
                    <button
                      onClick={() => navigate(`/app/live-monitoring?session=${nextUpcoming.session_code}`)}
                      className="px-5 py-2.5 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold flex items-center gap-2"
                    >
                      <Play className="w-4 h-4 text-blue-400" /> Launch Monitoring
                    </button>
                  ) : (
                    <button
                      onClick={() => setTab("PENDING")}
                      className="px-5 py-2.5 bg-yellow-600/30 hover:bg-yellow-600/50 border border-yellow-500 text-yellow-300 text-xs uppercase tracking-widest font-bold flex items-center gap-2"
                    >
                      <Clock className="w-4 h-4" /> Review Assignment
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* Quick Navigation Panels */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div
                onClick={() => navigate("/app/live-monitoring")}
                className="glass-panel p-5 border border-white/10 hover:bg-white/5 cursor-pointer transition-all flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <Video className="w-5 h-5 text-blue-400" />
                    <ArrowRight className="w-4 h-4 text-white/40" />
                  </div>
                  <h4 className="text-sm font-bold uppercase tracking-wider text-white">Live Monitoring</h4>
                  <p className="text-xs text-white/50 font-mono mt-1">
                    Multi-student video surveillance grid, synthetic test feeds & observation timeline.
                  </p>
                </div>
                <div className="mt-4 text-[10px] uppercase font-mono tracking-widest text-blue-400">
                  Open Live Monitoring →
                </div>
              </div>

              <div
                onClick={() => navigate("/app/reports")}
                className="glass-panel p-5 border border-white/10 hover:bg-white/5 cursor-pointer transition-all flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <FileText className="w-5 h-5 text-emerald-400" />
                    <ArrowRight className="w-4 h-4 text-white/40" />
                  </div>
                  <h4 className="text-sm font-bold uppercase tracking-wider text-white">Reports & AI Export</h4>
                  <p className="text-xs text-white/50 font-mono mt-1">
                    Review assigned exam summaries, compliance scores & download 15-point AI reports.
                  </p>
                </div>
                <div className="mt-4 text-[10px] uppercase font-mono tracking-widest text-emerald-400">
                  View Reports →
                </div>
              </div>

              <div
                onClick={() => navigate("/app/assistant")}
                className="glass-panel p-5 border border-white/10 hover:bg-white/5 cursor-pointer transition-all flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <Sparkles className="w-5 h-5 text-amber-400" />
                    <ArrowRight className="w-4 h-4 text-white/40" />
                  </div>
                  <h4 className="text-sm font-bold uppercase tracking-wider text-white">AI Assistant</h4>
                  <p className="text-xs text-white/50 font-mono mt-1">
                    Ask session-specific questions, investigate alerts, and generate instant summaries.
                  </p>
                </div>
                <div className="mt-4 text-[10px] uppercase font-mono tracking-widest text-amber-400">
                  Open Assistant →
                </div>
              </div>
            </div>
          </div>
        )}

        {/* 1. PENDING TAB */}
        {!loading && tab === "PENDING" && (
          <div>
            {pendingSessions.length === 0 ? (
              <div className="p-12 text-center border border-white/10 border-dashed text-white/30 font-mono text-xs uppercase tracking-widest">
                No pending examination assignments awaiting your response.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                {pendingSessions.map((s) => (
                  <SessionCard
                    key={s.id}
                    session={s}
                    onAccept={() => void handleAccept(s)}
                    onDecline={() => {
                      setDeclineTarget(s);
                      setDeclineReason("");
                    }}
                    onViewRoster={() => void handleViewRoster(s)}
                    responding={responding}
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {/* 2. ACCEPTED TAB */}
        {!loading && tab === "ACCEPTED" && (
          <div>
            {acceptedSessions.length === 0 ? (
              <div className="p-12 text-center border border-white/10 border-dashed text-white/30 font-mono text-xs uppercase tracking-widest">
                No active or scheduled sessions currently accepted.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                {acceptedSessions.map((s) => (
                  <SessionCard
                    key={s.id}
                    session={s}
                    onViewRoster={() => void handleViewRoster(s)}
                    onLaunch={() => navigate(`/app/live-monitoring?session=${s.session_code}`)}
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {/* 3. ACTIVE MONITORING TAB */}
        {!loading && tab === "ACTIVE" && (
          <div>
            {activeSessions.length === 0 ? (
              <div className="p-12 text-center border border-white/10 border-dashed text-white/30 font-mono text-xs uppercase tracking-widest">
                No accepted sessions are currently active or scheduled for today.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                {activeSessions.map((s) => (
                  <SessionCard
                    key={s.id}
                    session={s}
                    onViewRoster={() => void handleViewRoster(s)}
                    onLaunch={() => navigate(`/app/live-monitoring?session=${s.session_code}`)}
                    highlightActive
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {/* 4. COMPLETED TAB */}
        {!loading && tab === "COMPLETED" && (
          <div>
            {completedSessions.length === 0 ? (
              <div className="p-12 text-center border border-white/10 border-dashed text-white/30 font-mono text-xs uppercase tracking-widest">
                No past completed examination sessions recorded.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                {completedSessions.map((s) => (
                  <SessionCard
                    key={s.id}
                    session={s}
                    onViewRoster={() => void handleViewRoster(s)}
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {/* 5. DECLINED TAB */}
        {!loading && tab === "DECLINED" && (
          <div>
            {declinedSessions.length === 0 ? (
              <div className="p-12 text-center border border-white/10 border-dashed text-white/30 font-mono text-xs uppercase tracking-widest">
                No past declined assignments recorded.
              </div>
            ) : (
              <div className="space-y-3">
                {declinedSessions.map((s) => (
                  <div
                    key={s.id}
                    className="p-4 glass-panel border border-red-500/20 flex flex-col md:flex-row md:items-center justify-between gap-4 font-mono text-xs"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 text-[10px] bg-white/10 border border-white/20 text-white/70">
                          {s.session_code}
                        </span>
                        <strong className="text-white">{s.title}</strong>
                        <span className="text-white/40">
                          ({s.course_code} · {s.exam_title})
                        </span>
                      </div>
                      <div className="mt-1 text-white/50 text-[11px]">
                        Scheduled: {fmt(s.scheduled_start)} - {fmt(s.scheduled_end)}
                      </div>
                      {s.decline_reason && (
                        <div className="mt-1 text-red-300 text-[11px]">
                          Decline Reason: {s.decline_reason}
                        </div>
                      )}
                    </div>
                    <div className="text-right text-[11px] text-white/40 shrink-0">
                      Declined at: {fmt(s.responded_at || s.assigned_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Decline Reason Modal */}
      {declineTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border-white/20 space-y-4">
            <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
              <XCircle className="w-4 h-4 text-red-400" /> Decline Examination Duty
            </h3>
            <p className="text-xs text-white/70 font-mono">
              Are you sure you want to decline duty for session <strong>{declineTarget.session_code}</strong> (
              {declineTarget.title})? The examinations board will be notified to reassign this session.
            </p>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                Decline Reason / Explanation (Optional)
              </label>
              <textarea
                value={declineReason}
                onChange={(e) => setDeclineReason(e.target.value)}
                placeholder="e.g. Schedule clash with departmental lecture or medical leave..."
                rows={3}
                className="bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono w-full focus:outline-none focus:border-white/60"
              />
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setDeclineTarget(null)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={responding}
                onClick={handleDeclineSubmit}
                className="px-5 py-2 bg-red-600/30 border border-red-500 text-white text-xs uppercase tracking-widest font-bold hover:bg-red-600/50 disabled:opacity-30"
              >
                {responding ? "Submitting..." : "Confirm Decline"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Candidate Roster Modal (Strictly unlocked only when accepted) */}
      {rosterSession &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Authorized Candidate Roster"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setRosterSession(null);
            }}
          >
            <div className="glass-panel w-full max-w-lg p-6 border-white/20 max-h-[85vh] flex flex-col shadow-2xl relative">
              <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
                <div>
                  <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                    <Users className="w-4 h-4 text-blue-400" /> Authorized Candidate Roster ({rosterSession.session_code})
                  </h3>
                  <p className="text-[10px] text-white/40 font-mono tracking-widest uppercase mt-0.5">
                    {rosterSession.title} · {rosterSession.course_code}
                  </p>
                </div>
                <button onClick={() => setRosterSession(null)} className="text-white/40 hover:text-white">
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto py-4">
                <div className="divide-y divide-white/5 border border-white/10">
                  {(rosterSession.participants || []).map((p, idx) => (
                    <div key={p.id} className="p-3 flex items-center justify-between text-xs font-mono">
                      <div className="flex items-center gap-3">
                        <span className="text-white/30 text-[10px] w-5">{idx + 1}.</span>
                        <div>
                          <div className="font-bold text-white">{p.student_name}</div>
                          <div className="text-[10px] text-white/40">{p.student_number}</div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 text-[9px] uppercase border border-white/20 text-white/70">
                          {p.attendance_status}
                        </span>
                        <span className="text-[10px] text-emerald-400">
                          Score: {(p.compliance_score * 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="pt-3 border-t border-white/10 flex justify-between items-center">
                <span className="text-[10px] text-white/40 font-mono">
                  Total Candidates: {rosterSession.participants?.length || 0}
                </span>
                <button
                  onClick={() => setRosterSession(null)}
                  className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
                >
                  Close
                </button>
              </div>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}

function SessionCard({
  session: s,
  onAccept,
  onDecline,
  onViewRoster,
  onLaunch,
  responding,
  highlightActive,
}) {
  const isAccepted = s.assignment_status === "ACCEPTED";
  const isPending = s.assignment_status === "PENDING";
  const isDeclined = s.assignment_status === "DECLINED";

  return (
    <div
      className={`glass-panel p-5 border flex flex-col justify-between transition-all ${
        highlightActive
          ? "border-blue-500/50 bg-blue-950/15"
          : isPending
          ? "border-yellow-500/40 bg-yellow-950/10"
          : isAccepted
          ? "border-emerald-500/30 bg-emerald-950/5"
          : "border-white/10"
      }`}
    >
      <div>
        {/* Top Badges */}
        <div className="flex items-start justify-between mb-3">
          <div>
            <span
              className={`text-[10px] font-mono font-bold px-2 py-0.5 border uppercase ${
                isAccepted
                  ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                  : isPending
                  ? "bg-yellow-500/20 border-yellow-500/40 text-yellow-300"
                  : "bg-white/10 border-white/20 text-white/60"
              }`}
            >
              {s.session_code}
            </span>
            <h3
              className="text-sm font-bold tracking-wider uppercase text-white mt-2"
              style={{ fontFamily: "'Space Grotesk', sans-serif" }}
            >
              {s.title}
            </h3>
            <div className="text-[10px] text-blue-400 font-mono mt-0.5">
              {s.course_code} · {s.exam_title}
            </div>
          </div>

          <div>
            {isPending && (
              <span className="px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border border-yellow-500 text-yellow-300 bg-yellow-500/20 animate-pulse">
                ACTION REQUIRED
              </span>
            )}
            {isAccepted && (
              <span className="px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border border-emerald-500/50 text-emerald-300 bg-emerald-500/20 flex items-center gap-1">
                <Check className="w-3 h-3 text-emerald-400" /> CONFIRMED
              </span>
            )}
            {isDeclined && (
              <span className="px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border border-red-500/50 text-red-300 bg-red-500/20">
                DECLINED
              </span>
            )}
          </div>
        </div>

        {/* Detailed Metadata Grid */}
        <div className="space-y-1.5 my-3 text-[11px] text-white/60 font-mono border-t border-b border-white/5 py-2.5">
          <div className="flex justify-between">
            <span className="text-white/40">Session Date:</span>
            <span className="text-white/90">
              {s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "—"}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">Start & End:</span>
            <span className="text-white/90">
              {s.scheduled_start
                ? new Date(s.scheduled_start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                : "—"}{" "}
              –{" "}
              {s.scheduled_end
                ? new Date(s.scheduled_end).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                : "—"}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">Duration:</span>
            <span className="text-white/90">{s.duration_minutes} mins</span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">Time Zone:</span>
            <span className="text-emerald-400 font-bold">{s.timezone || "UTC"}</span>
          </div>
          {s.room_location && (
            <div className="flex justify-between">
              <span className="text-white/40">Room / Location:</span>
              <span className="text-white/90">{s.room_location}</span>
            </div>
          )}
          <div className="flex justify-between">
            <span className="text-white/40">Student Count:</span>
            <span className="text-white/90 font-bold">{s.participant_count} candidates</span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">Session Status:</span>
            <span className="text-white/90 uppercase">{s.status}</span>
          </div>
        </div>

        {/* Protected boundary notice when pending */}
        {isPending && (
          <p className="text-[10px] text-yellow-300 font-mono mb-4 flex items-center gap-1.5">
            <Lock className="w-3 h-3 text-yellow-400 shrink-0" />
            Protected: Student rosters and live stream feeds unlock upon assignment acceptance.
          </p>
        )}
      </div>

      {/* Action Footer */}
      <div className="pt-3 border-t border-white/10 flex items-center gap-2">
        {isPending && onAccept && onDecline && (
          <>
            <button
              onClick={onAccept}
              disabled={responding}
              className="flex-1 py-2 bg-emerald-600/30 hover:bg-emerald-600/50 border border-emerald-500 text-white text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
            >
              <Check className="w-4 h-4 text-emerald-400" /> Accept Duty
            </button>
            <button
              onClick={onDecline}
              disabled={responding}
              className="px-4 py-2 bg-red-600/20 hover:bg-red-600/40 border border-red-500/50 text-red-300 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
            >
              <X className="w-4 h-4" /> Decline
            </button>
          </>
        )}

        {s.status === "COMPLETED" ? (
          <div className="flex items-center gap-2 w-full">
            <Link
              to={`/app/reports?session=${s.session_code}`}
              className="flex-1 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-blue-200 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
            >
              <FileText className="w-3.5 h-3.5" /> View Report
            </Link>
            <Link
              to={`/app/alerts?session=${s.session_code}`}
              className="flex-1 py-2 bg-slate-700/40 hover:bg-slate-700/60 border border-slate-500 text-slate-200 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
            >
              <AlertTriangle className="w-3.5 h-3.5" /> Incident Archive
            </Link>
          </div>
        ) : isAccepted ? (
          <>
            <button
              onClick={onViewRoster}
              className="flex-1 py-2 bg-white/5 hover:bg-white/10 border border-white/10 text-white/80 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
            >
              <Users className="w-3.5 h-3.5 text-white/50" /> View Roster
            </button>
            {onLaunch && (
              <button
                onClick={onLaunch}
                className="flex-1 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
              >
                <Play className="w-3.5 h-3.5 text-blue-400" /> Live Monitor
              </button>
            )}
          </>
        ) : null}

        {isDeclined && (
          <span className="text-[10px] text-white/40 font-mono italic">
            Duty declined: {s.decline_reason || "No explanation provided"}
          </span>
        )}
      </div>
    </div>
  );
}
