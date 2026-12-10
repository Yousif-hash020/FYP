import React, { useCallback, useContext, useEffect, useState } from "react";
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
    <div className="space-y-6 flex flex-col w-full">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 shrink-0">
        <div>
          <h1 className="np-page-title flex items-center gap-3">
            <Video className="w-7 h-7 text-[#60A5FA]" /> Invigilator Examination Portal
          </h1>
          <p className="text-[14px] text-[#B8C4D6] mt-1.5">
            Review assignment invitations, accept duties, and launch examination monitoring
          </p>
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <Link
            to="/app/assistant"
            className="np-btn flex items-center gap-2"
            title="Ask AI Assistant"
          >
            <Sparkles className="w-4 h-4 text-[#FBBF24]" /> Assistant
          </Link>
          <Link
            to="/app/reports"
            className="np-btn flex items-center gap-2"
            title="Session Reports"
          >
            <FileText className="w-4 h-4 text-[#60A5FA]" /> Reports
          </Link>
          <button
            onClick={() => void fetchInvigilatorSessions()}
            disabled={loading}
            className="np-btn flex items-center gap-2"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-3.5 rounded-lg bg-red-500/10 border border-red-400/35 text-[#F87171] text-[14px] flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError("")} className="text-[#F87171] hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
      {successMsg && (
        <div data-testid="success-banner" className="p-3.5 rounded-lg bg-emerald-500/10 border border-emerald-400/35 text-[#34D399] text-[14px] flex items-center justify-between">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")} className="text-[#34D399] hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Invigilator Sections / Navigation Tabs */}
      <div className="flex border-b border-[#303D52] text-[14px] overflow-x-auto">
        <button
          onClick={() => setTab("OVERVIEW")}
          className={`px-4 py-3 border-b-2 font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "OVERVIEW"
              ? "border-[#60A5FA] text-[#60A5FA] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <Activity className="w-4 h-4" /> Dashboard Overview
        </button>
        <button
          onClick={() => setTab("PENDING")}
          className={`px-4 py-3 border-b-2 text-sm font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "PENDING"
              ? "border-[#FBBF24] text-[#FBBF24] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <Clock className="w-4 h-4" /> Pending Assignments ({pendingSessions.length})
        </button>
        <button
          onClick={() => setTab("ACCEPTED")}
          className={`px-4 py-3 border-b-2 text-sm font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "ACCEPTED"
              ? "border-[#34D399] text-[#34D399] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <CheckCircle2 className="w-4 h-4" /> Accepted Sessions ({acceptedSessions.length})
        </button>
        <button
          onClick={() => setTab("ACTIVE")}
          className={`px-4 py-3 border-b-2 text-sm font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "ACTIVE"
              ? "border-[#60A5FA] text-[#60A5FA] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <Radio className="w-4 h-4" /> Active Monitoring ({activeSessions.length})
        </button>
        <button
          onClick={() => setTab("COMPLETED")}
          className={`px-4 py-3 border-b-2 text-sm font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "COMPLETED"
              ? "border-[#60A5FA] text-[#60A5FA] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <Check className="w-4 h-4" /> Completed Sessions ({completedSessions.length})
        </button>
        <button
          onClick={() => setTab("DECLINED")}
          className={`px-4 py-3 border-b-2 text-sm font-semibold transition-colors flex items-center gap-2 shrink-0 ${
            tab === "DECLINED"
              ? "border-[#F87171] text-[#F87171] bg-[#202C42]"
              : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
          }`}
        >
          <XCircle className="w-4 h-4" /> Declined History ({declinedSessions.length})
        </button>
      </div>

      {/* Tab Contents */}
      <div className="flex-1 overflow-y-auto pb-6">
        {loading && (
          <div className="p-12 text-center text-[#94A3B8] text-sm animate-pulse">
            Loading your assigned examinations...
          </div>
        )}

        {/* 0. OVERVIEW TAB */}
        {!loading && tab === "OVERVIEW" && (
          <div className="space-y-6">
            {/* KPI Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              <div
                onClick={() => setTab("PENDING")}
                className={`p-5 rounded-xl border cursor-pointer transition-colors ${
                  pendingSessions.length > 0
                    ? "border-[#FBBF24]/55 bg-[#151D2E] hover:bg-[#202C42]"
                    : "border-[#303D52] bg-[#151D2E] hover:bg-[#202C42]"
                }`}
              >
                <div className="flex items-center justify-between text-[13px] font-medium text-[#B8C4D6] mb-2">
                  <span>Pending</span>
                  <Clock className="w-4 h-4 text-[#FBBF24]" />
                </div>
                <div className="np-stat-value">{pendingSessions.length}</div>
                <p className="text-[13px] text-[#FBBF24] mt-1.5">
                  {pendingSessions.length > 0 ? "Action required" : "Up to date"}
                </p>
              </div>

              <div
                onClick={() => setTab("ACCEPTED")}
                className="p-5 rounded-xl border border-[#303D52] bg-[#151D2E] hover:bg-[#202C42] cursor-pointer transition-colors"
              >
                <div className="flex items-center justify-between text-[13px] font-medium text-[#B8C4D6] mb-2">
                  <span>Accepted</span>
                  <CheckCircle2 className="w-4 h-4 text-[#34D399]" />
                </div>
                <div className="np-stat-value">{acceptedSessions.length}</div>
                <p className="text-[13px] text-[#94A3B8] mt-1.5">Confirmed sittings</p>
              </div>

              <div
                onClick={() => setTab("ACTIVE")}
                className="p-5 rounded-xl border border-[#60A5FA]/50 bg-[#151D2E] hover:bg-[#202C42] cursor-pointer transition-colors"
              >
                <div className="flex items-center justify-between text-[13px] font-medium text-[#B8C4D6] mb-2">
                  <span>Active Duty</span>
                  <Radio className="w-4 h-4 text-[#60A5FA]" />
                </div>
                <div className="np-stat-value">{activeSessions.length}</div>
                <p className="text-[13px] text-[#60A5FA] mt-1.5">Ready for monitoring</p>
              </div>

              <div
                onClick={() => setTab("COMPLETED")}
                className="p-5 rounded-xl border border-[#303D52] bg-[#151D2E] hover:bg-[#202C42] cursor-pointer transition-colors"
              >
                <div className="flex items-center justify-between text-[13px] font-medium text-[#B8C4D6] mb-2">
                  <span>Completed</span>
                  <Check className="w-4 h-4 text-[#60A5FA]" />
                </div>
                <div className="np-stat-value">{completedSessions.length}</div>
                <p className="text-[13px] text-[#94A3B8] mt-1.5">Archived sessions</p>
              </div>
            </div>

            {/* Quick Next Duty Banner */}
            {nextUpcoming && (
              <div className="np-card border-[#60A5FA]/50 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1.5">
                    <span className="np-badge np-badge-info font-mono">
                      {nextUpcoming.session_code}
                    </span>
                    <span className="text-[13px] text-[#B8C4D6]">
                      {nextUpcoming.course_code} · {nextUpcoming.exam_title}
                    </span>
                  </div>
                  <h3 className="np-section-title">
                    {nextUpcoming.title}
                  </h3>
                  <div className="flex flex-wrap items-center gap-4 text-[13px] text-[#B8C4D6] mt-2">
                    <span className="flex items-center gap-1.5">
                      <Clock className="w-4 h-4 text-[#60A5FA]" />
                      {fmt(nextUpcoming.scheduled_start)} ({nextUpcoming.duration_minutes} mins)
                    </span>
                    <span className="flex items-center gap-1.5">
                      <Users className="w-4 h-4 text-[#94A3B8]" />
                      {nextUpcoming.participant_count} candidates enrolled
                    </span>
                    {nextUpcoming.room_location && (
                      <span>Location: <strong className="text-[#F1F5F9]">{nextUpcoming.room_location}</strong></span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  {nextUpcoming.assignment_status === "ACCEPTED" ? (
                    <button
                      onClick={() => navigate(`/app/live-monitoring?session=${nextUpcoming.session_code}`)}
                      className="np-btn np-btn-primary np-btn-lg"
                    >
                      <Play className="w-4 h-4" /> Launch Monitoring
                    </button>
                  ) : (
                    <button
                      onClick={() => setTab("PENDING")}
                      className="np-btn bg-[#D97706] hover:bg-[#B45309] text-[#F1F5F9] font-semibold np-btn-lg"
                    >
                      <Clock className="w-4 h-4" /> Review Assignment
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* Quick Navigation Panels */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              <div
                onClick={() => navigate("/app/live-monitoring")}
                className="np-card-interactive cursor-pointer flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <Video className="w-5 h-5 text-[#60A5FA]" />
                    <ArrowRight className="w-4 h-4 text-[#94A3B8]" />
                  </div>
                  <h4 className="np-card-title">Live Monitoring</h4>
                  <p className="text-[13px] text-[#B8C4D6] mt-1.5">
                    Multi-student video surveillance grid, synthetic test feeds &amp; observation timeline.
                  </p>
                </div>
                <div className="mt-4 text-[13px] font-medium text-[#60A5FA]">
                  Open Live Monitoring →
                </div>
              </div>

              <div
                onClick={() => navigate("/app/reports")}
                className="np-card-interactive cursor-pointer flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <FileText className="w-5 h-5 text-[#34D399]" />
                    <ArrowRight className="w-4 h-4 text-[#94A3B8]" />
                  </div>
                  <h4 className="np-card-title">Reports &amp; AI Export</h4>
                  <p className="text-[13px] text-[#B8C4D6] mt-1.5">
                    Review assigned exam summaries, compliance scores &amp; download institutional audit reports.
                  </p>
                </div>
                <div className="mt-4 text-[13px] font-medium text-[#34D399]">
                  View Reports →
                </div>
              </div>

              <div
                onClick={() => navigate("/app/assistant")}
                className="np-card-interactive cursor-pointer flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <Sparkles className="w-5 h-5 text-[#FBBF24]" />
                    <ArrowRight className="w-4 h-4 text-[#94A3B8]" />
                  </div>
                  <h4 className="np-card-title">AI Assistant</h4>
                  <p className="text-[13px] text-[#B8C4D6] mt-1.5">
                    Ask session-specific questions, investigate alerts, and generate instant summaries.
                  </p>
                </div>
                <div className="mt-4 text-[13px] font-medium text-[#FBBF24]">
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
              <div className="p-12 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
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
              <div className="p-12 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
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
              <div className="p-12 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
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
              <div className="p-12 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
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
              <div className="p-12 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
                No past declined assignments recorded.
              </div>
            ) : (
              <div className="space-y-3">
                {declinedSessions.map((s) => (
                  <div
                    key={s.id}
                    className="np-card border-[#F87171]/35 flex flex-col md:flex-row md:items-center justify-between gap-4 text-sm"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="np-badge np-badge-neutral font-mono">
                          {s.session_code}
                        </span>
                        <strong className="text-[#F1F5F9]">{s.title}</strong>
                        <span className="text-[#94A3B8] text-[13px]">
                          ({s.course_code} · {s.exam_title})
                        </span>
                      </div>
                      <div className="mt-1.5 text-[#B8C4D6] text-[13px]">
                        Scheduled: {fmt(s.scheduled_start)} - {fmt(s.scheduled_end)}
                      </div>
                      {s.decline_reason && (
                        <div className="mt-1 text-[#F87171] text-[13px]">
                          Decline Reason: {s.decline_reason}
                        </div>
                      )}
                    </div>
                    <div className="md:text-right text-[13px] text-[#94A3B8] shrink-0">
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
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0D101B]/80 backdrop-blur-sm p-4">
          <div className="np-modal w-full max-w-md space-y-4">
            <h3 className="np-section-title flex items-center gap-2">
              <XCircle className="w-5 h-5 text-[#F87171]" /> Decline Examination Duty
            </h3>
            <p className="text-sm text-[#B8C4D6]">
              Are you sure you want to decline duty for session <strong className="font-mono text-[#F1F5F9]">{declineTarget.session_code}</strong> (
              {declineTarget.title})? The examinations board will be notified to reassign this session.
            </p>
            <div>
              <label className="np-label">
                Decline Reason / Explanation (Optional)
              </label>
              <textarea
                value={declineReason}
                onChange={(e) => setDeclineReason(e.target.value)}
                placeholder="e.g. Schedule clash with departmental lecture or medical leave..."
                rows={3}
                className="np-textarea"
              />
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setDeclineTarget(null)}
                className="np-btn np-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={responding}
                onClick={handleDeclineSubmit}
                className="np-btn bg-[#DC2626] hover:bg-[#B91C1C] text-[#F1F5F9] font-semibold"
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setRosterSession(null);
            }}
          >
            <div className="np-modal w-full max-w-lg max-h-[85vh] flex flex-col relative">
              <div className="flex items-center justify-between pb-3.5 border-b border-[#303D52] shrink-0">
                <div>
                  <h3 className="np-section-title flex items-center gap-2">
                    <Users className="w-5 h-5 text-[#60A5FA]" /> Authorized Candidate Roster (<span className="font-mono">{rosterSession.session_code}</span>)
                  </h3>
                  <p className="text-[13px] text-[#94A3B8] mt-0.5">
                    {rosterSession.title} · {rosterSession.course_code}
                  </p>
                </div>
                <button onClick={() => setRosterSession(null)} className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]">
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto py-4">
                <div className="divide-y divide-[#303D52] border border-[#303D52] rounded-lg bg-[#101625]">
                  {(rosterSession.participants || []).map((p, idx) => (
                    <div key={p.id} className="p-3.5 flex items-center justify-between text-sm">
                      <div className="flex items-center gap-3">
                        <span className="text-[#94A3B8] text-[13px] w-6">{idx + 1}.</span>
                        <div>
                          <div className="font-semibold text-[#F1F5F9]">{p.student_name}</div>
                          <div className="text-[13px] font-mono text-[#94A3B8]">{p.student_number}</div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2.5">
                        <span className="np-badge np-badge-neutral">
                          {p.attendance_status}
                        </span>
                        <span className="text-[13px] font-semibold text-[#34D399]">
                          Score: {(p.compliance_score * 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="pt-3.5 border-t border-[#303D52] flex justify-between items-center">
                <span className="text-[13px] text-[#94A3B8]">
                  Total Candidates: <strong className="text-[#F1F5F9]">{rosterSession.participants?.length || 0}</strong>
                </span>
                <button
                  onClick={() => setRosterSession(null)}
                  className="np-btn np-btn-secondary"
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
      className={`np-card flex flex-col justify-between transition-colors ${
        highlightActive
          ? "border-[#60A5FA]/60"
          : isPending
          ? "border-[#FBBF24]/50"
          : isAccepted
          ? "border-[#34D399]/40"
          : "border-[#303D52]"
      }`}
    >
      <div>
        {/* Top Badges */}
        <div className="flex items-start justify-between gap-2 mb-3">
          <div>
            <span
              className={`np-badge font-mono ${
                isAccepted
                  ? "np-badge-success"
                  : isPending
                  ? "np-badge-warning"
                  : "np-badge-neutral"
              }`}
            >
              {s.session_code}
            </span>
            <h3 className="np-card-title mt-2.5">
              {s.title}
            </h3>
            <div className="text-[13px] text-[#60A5FA] font-medium mt-0.5">
              {s.course_code} · {s.exam_title}
            </div>
          </div>

          <div className="shrink-0">
            {isPending && (
              <span className="np-badge np-badge-warning">
                Action Required
              </span>
            )}
            {isAccepted && (
              <span className="np-badge np-badge-success">
                <Check className="w-3.5 h-3.5" /> Confirmed
              </span>
            )}
            {isDeclined && (
              <span className="np-badge np-badge-danger">
                Declined
              </span>
            )}
          </div>
        </div>

        {/* Detailed Metadata Grid */}
        <div className="space-y-2 my-3.5 text-[13px] text-[#B8C4D6] border-t border-b border-[#303D52] py-3">
          <div className="flex justify-between gap-2">
            <span className="text-[#94A3B8]">Session Date:</span>
            <span className="text-[#F1F5F9] font-medium">
              {s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "—"}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-[#94A3B8]">Start &amp; End:</span>
            <span className="text-[#F1F5F9] font-medium">
              {s.scheduled_start
                ? new Date(s.scheduled_start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                : "—"}{" "}
              –{" "}
              {s.scheduled_end
                ? new Date(s.scheduled_end).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                : "—"}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-[#94A3B8]">Duration:</span>
            <span className="text-[#F1F5F9]">{s.duration_minutes} mins</span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-[#94A3B8]">Time Zone:</span>
            <span className="text-[#34D399] font-semibold">{s.timezone || "UTC"}</span>
          </div>
          {s.room_location && (
            <div className="flex justify-between gap-2">
              <span className="text-[#94A3B8]">Room / Location:</span>
              <span className="text-[#F1F5F9]">{s.room_location}</span>
            </div>
          )}
          <div className="flex justify-between gap-2">
            <span className="text-[#94A3B8]">Student Count:</span>
            <span className="text-[#F1F5F9] font-semibold">{s.participant_count} candidates</span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-[#94A3B8]">Session Status:</span>
            <span className="text-[#F1F5F9] font-medium">{s.status}</span>
          </div>
        </div>

        {/* Protected boundary notice when pending */}
        {isPending && (
          <p className="text-[13px] text-[#FBBF24] mb-4 flex items-center gap-2">
            <Lock className="w-4 h-4 shrink-0" />
            Protected: Student rosters and live stream feeds unlock upon assignment acceptance.
          </p>
        )}
      </div>

      {/* Action Footer */}
      <div className="pt-3 border-t border-[#303D52] flex items-center gap-2.5">
        {isPending && onAccept && onDecline && (
          <>
            <button
              onClick={onAccept}
              disabled={responding}
              className="flex-1 np-btn np-btn-sm bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
            >
              <Check className="w-4 h-4" /> Accept Duty
            </button>
            <button
              onClick={onDecline}
              disabled={responding}
              className="np-btn np-btn-sm np-btn-danger"
            >
              <X className="w-4 h-4" /> Decline
            </button>
          </>
        )}

        {s.status === "COMPLETED" ? (
          <div className="flex items-center gap-2.5 w-full">
            <Link
              to={`/app/reports?session=${s.session_code}`}
              className="flex-1 np-btn np-btn-sm np-btn-primary font-semibold"
            >
              <FileText className="w-4 h-4" /> View Report
            </Link>
            <Link
              to={`/app/alerts?session=${s.session_code}`}
              className="flex-1 np-btn np-btn-sm np-btn-secondary"
            >
              <AlertTriangle className="w-4 h-4" /> Incident Archive
            </Link>
          </div>
        ) : isAccepted ? (
          <>
            <button
              onClick={onViewRoster}
              className="flex-1 np-btn np-btn-sm np-btn-secondary"
            >
              <Users className="w-4 h-4" /> View Roster
            </button>
            {onLaunch && (
              <button
                onClick={onLaunch}
                className="flex-1 np-btn np-btn-sm np-btn-primary font-semibold"
              >
                <Play className="w-4 h-4" /> Live Monitor
              </button>
            )}
          </>
        ) : null}

        {isDeclined && (
          <span className="text-[13px] text-[#94A3B8]">
            Duty declined: {s.decline_reason || "No explanation provided"}
          </span>
        )}
      </div>
    </div>
  );
}
