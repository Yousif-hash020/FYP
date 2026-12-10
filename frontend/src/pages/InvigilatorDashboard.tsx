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
import { ViewportModal } from "../components/ui/ViewportOverlay";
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
  const [declineTrigger, setDeclineTrigger] = useState<HTMLElement | null>(null);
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
    <div className="w-full space-y-6">
      {/* Top Header */}
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="np-badge np-badge-info">
            Invigilator Portal
          </span>
          <h1 className="np-page-title mt-2 flex items-center gap-3">
            <Activity className="w-7 h-7 text-[#34D399]" />
            My Examination Duties
          </h1>
          <p className="text-sm text-[#B8C4D6] mt-1">
            Welcome, <strong className="text-[#F1F5F9] font-semibold">{user?.name || "Invigilator"}</strong> ({user?.email}). Manage your assigned examination sittings and real-time surveillance.
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <button
            onClick={() => void fetchDuties()}
            disabled={loading}
            className="np-btn np-btn-secondary"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
      </header>

      {/* Notifications / Alerts */}
      {error && (
        <div role="alert" className="p-4 bg-[#F87171]/15 border border-[#F87171]/45 rounded-xl text-[#F87171] text-sm flex items-center justify-between gap-3">
          <span>{error}</span>
          <button onClick={() => setError("")} className="underline text-[#F1F5F9] hover:text-[#B8C4D6] text-[13px] font-medium shrink-0">
            Dismiss
          </button>
        </div>
      )}

      {actionSuccessMsg && (
        <div role="status" className="p-4 bg-[#34D399]/15 border border-[#34D399]/45 rounded-xl text-[#34D399] text-sm flex items-center justify-between gap-3">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-[#34D399] shrink-0" /> {actionSuccessMsg}
          </span>
          <button onClick={() => setActionSuccessMsg("")} className="underline text-[#F1F5F9] hover:text-[#B8C4D6] text-[13px] font-medium shrink-0">
            Dismiss
          </button>
        </div>
      )}

      {/* Live Examination Duty Banner - ONLY displays if an assigned session is LIVE */}
      {liveSessions.length > 0 && (
        <div className="p-5 bg-[#151D2E] border border-[#34D399]/60 rounded-xl flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-lg">
          <div className="flex items-start gap-3.5">
            <div className="p-2.5 rounded-lg bg-[#34D399]/15 border border-[#34D399]/40 shrink-0 mt-0.5">
              <Radio className="w-5 h-5 text-[#34D399] animate-pulse" />
            </div>
            <div>
              <span className="text-[#34D399] font-semibold text-xs uppercase tracking-wider block">
                ● Your Examination Sitting is Currently Live
              </span>
              <h2 className="text-[#F1F5F9] text-lg font-semibold mt-0.5">
                {liveSessions[0].title}
              </h2>
              <div className="flex flex-wrap items-center gap-3 text-[13px] text-[#B8C4D6] mt-1.5">
                <span>Code: <strong className="font-mono text-[#F1F5F9]">{liveSessions[0].session_code}</strong></span>
                <span className="text-[#303D52]">•</span>
                <span>Room: <strong className="text-[#F1F5F9]">{liveSessions[0].room_location || "Station Alpha"}</strong></span>
                <span className="text-[#303D52]">•</span>
                <span>Candidates: <strong className="text-[#F1F5F9]">{liveSessions[0].participant_count || 0}</strong></span>
                <span className="text-[#303D52]">•</span>
                <span>Started: <strong className="text-[#F1F5F9]">{fmtTime(liveSessions[0].actual_start || liveSessions[0].scheduled_start)}</strong></span>
              </div>
            </div>
          </div>
          <Link
            to={`/app/live-monitoring?session=${liveSessions[0].session_code}`}
            className="np-btn np-btn-lg bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold shrink-0"
          >
            Launch Live Monitoring →
          </Link>
        </div>
      )}

      {/* Duty KPI Overview Cards */}
      <section aria-label="Duty Overview KPIs" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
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
        <section aria-label="Pending Duties Action List" className="p-5 bg-[#151D2E] border border-[#FBBF24]/50 rounded-xl space-y-4">
          <div className="flex items-center gap-2.5 text-[#FBBF24]">
            <AlertCircle className="w-5 h-5 text-[#FBBF24] shrink-0" />
            <h2 className="text-lg font-semibold text-[#F1F5F9]">
              Action Required: Confirm Duty Assignments ({pendingDuties.length})
            </h2>
          </div>
          <p className="text-[13px] text-[#B8C4D6]">
            You have been assigned to invigilate the following university examination sittings. Please confirm or decline your availability.
          </p>

          <div className="grid gap-3">
            {pendingDuties.map((s) => (
              <div
                key={s.id}
                className="p-4 bg-[#101625] border border-[#303D52] rounded-xl flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[#60A5FA] font-semibold text-sm">{s.session_code}</span>
                    <span className="text-[#94A3B8]">•</span>
                    <span className="text-[#F1F5F9] font-semibold text-[15px]">{s.title}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-[13px] text-[#B8C4D6]">
                    <span>Course: <strong className="text-[#F1F5F9] font-medium">{s.course_code}</strong></span>
                    <span className="text-[#303D52]">•</span>
                    <span>Date: <strong className="text-[#F1F5F9] font-medium">{fmt(s.scheduled_start)}</strong></span>
                    <span className="text-[#303D52]">•</span>
                    <span>Duration: <strong className="text-[#F1F5F9] font-medium">{s.duration_minutes} min</strong></span>
                    <span className="text-[#303D52]">•</span>
                    <span>Hall: <strong className="text-[#F1F5F9] font-medium">{s.room_location || "Assigned Hall"}</strong></span>
                    <span className="text-[#303D52]">•</span>
                    <span>Roster: <strong className="text-[#F1F5F9] font-medium">{s.participant_count} candidates</strong></span>
                    {s.acceptance_deadline && (
                      <>
                        <span className="text-[#303D52]">•</span>
                        <span className="text-[#FBBF24] font-semibold">Accept before: {fmt(s.acceptance_deadline)}</span>
                      </>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2.5 shrink-0">
                  <button
                    onClick={() => void handleRespond(s, true)}
                    disabled={actionLoadingId === s.id}
                    className="np-btn bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
                  >
                    <CheckCircle2 className="w-4 h-4" /> Accept Duty
                  </button>
                  <button
                    onClick={(e) => {
                      setDeclineTrigger(e.currentTarget);
                      setDeclineTarget(s);
                    }}
                    disabled={actionLoadingId === s.id}
                    className="np-btn np-btn-danger"
                  >
                    <XCircle className="w-4 h-4" /> Decline
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Decline Duty Modal */}
      {declineTarget && (
        <ViewportModal
          title="Decline Duty Assignment"
          ariaLabel="Decline Duty Assignment"
          closeLabel="Close decline duty modal"
          icon={<AlertTriangle className="w-5 h-5 text-[#F87171]" />}
          borderClass="border-[#F87171]/50"
          maxWidthClass="max-w-md"
          hasUnsavedChanges={!actionLoadingId && declineReason.trim().length > 0}
          returnFocusTo={declineTrigger}
          onClose={() => {
            setDeclineTarget(null);
            setDeclineReason("");
            setDeclineTrigger(null);
          }}
          footer={({ requestClose }) => (
            <>
              <button
                type="button"
                onClick={requestClose}
                className="np-btn np-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleRespond(declineTarget, false, declineReason)}
                disabled={actionLoadingId === declineTarget.id}
                className="np-btn bg-[#DC2626] hover:bg-[#B91C1C] text-[#F1F5F9] font-semibold"
              >
                Confirm Decline
              </button>
            </>
          )}
        >
          <p className="text-sm text-[#B8C4D6]">
            Please state your reason for declining <strong className="text-[#F1F5F9]">{declineTarget.title}</strong> (<span className="font-mono text-[#60A5FA]">{declineTarget.session_code}</span>):
          </p>
          <textarea
            value={declineReason}
            onChange={(e) => setDeclineReason(e.target.value)}
            placeholder="e.g. Schedule conflict with department meeting, out of campus..."
            rows={3}
            className="np-textarea"
          />
        </ViewportModal>
      )}

      {/* Assigned Examination Sessions Table / Cards */}
      <section className="np-card space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-[#303D52]">
          <div>
            <h2 className="np-section-title flex items-center gap-2.5">
              <Calendar className="w-5 h-5 text-[#60A5FA]" />
              My Assigned Examination Sessions
            </h2>
            <p className="text-[13px] text-[#94A3B8] mt-1">
              Showing sittings assigned to your staff profile
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative">
              <Search className="w-4 h-4 absolute left-3 top-3 text-[#94A3B8]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search duties..."
                className="h-10 pl-9 pr-3.5 bg-[#0D101B] border border-[#303D52] text-[#F1F5F9] placeholder-[#94A3B8] text-sm rounded-lg focus:outline-none focus:border-[#60A5FA] w-56"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1 bg-[#101625] p-1 rounded-lg border border-[#303D52] text-[13px]">
              <TabBtn label="All" active={activeTab === "ALL"} count={sessions.length} onClick={() => setActiveTab("ALL")} />
              <TabBtn label="Scheduled" active={activeTab === "SCHEDULED"} count={scheduledSessions.length} onClick={() => setActiveTab("SCHEDULED")} />
              <TabBtn label="Live" active={activeTab === "LIVE"} count={liveSessions.length} onClick={() => setActiveTab("LIVE")} />
              <TabBtn label="Completed" active={activeTab === "COMPLETED"} count={completedSessions.length} onClick={() => setActiveTab("COMPLETED")} />
            </div>
          </div>
        </div>

        {displayedSessions.length === 0 ? (
          <div className="p-10 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
            {loading ? "Loading assigned duties..." : "No examination duties match this filter."}
          </div>
        ) : (
          <div className="np-table-wrap">
            <table className="np-table">
              <thead>
                <tr>
                  <th>Session Code</th>
                  <th>Title / Exam</th>
                  <th>Scheduled Time</th>
                  <th>Room</th>
                  <th>Roster</th>
                  <th>Duty Status</th>
                  <th>Session State</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {displayedSessions.map((s) => {
                  const isReadyToStart = canStartSession(s);
                  return (
                    <tr key={s.id}>
                      <td className="font-mono font-semibold text-[#60A5FA] whitespace-nowrap">{s.session_code}</td>
                      <td>
                        <div className="font-semibold text-[#F1F5F9]">{s.title}</div>
                        <div className="text-[13px] text-[#94A3B8] mt-0.5">{s.course_code} · {s.exam_title}</div>
                      </td>
                      <td>
                        <div className="text-[#F1F5F9]">{fmt(s.scheduled_start)}</div>
                        <div className="text-[13px] text-[#94A3B8] mt-0.5">{s.duration_minutes} min duration</div>
                      </td>
                      <td className="text-[#B8C4D6]">{s.room_location || "Station Alpha"}</td>
                      <td className="text-[#B8C4D6] whitespace-nowrap">{s.participant_count} candidates</td>
                      <td>
                        <DutyBadge status={s.assignment_status} />
                      </td>
                      <td>
                        <LifecycleBadge status={s.status} />
                      </td>
                      <td className="text-right whitespace-nowrap">
                        {s.status === "LIVE" ? (
                          <Link
                            to={`/app/live-monitoring?session=${s.session_code}`}
                            className="np-btn np-btn-sm bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
                          >
                            <Eye className="w-4 h-4" /> Monitor
                          </Link>
                        ) : s.status === "SCHEDULED" && s.assignment_status === "ACCEPTED" ? (
                          <div className="inline-flex items-center gap-2">
                            <Link
                              to={`/app/live-monitoring?session=${s.session_code}`}
                              className="np-btn np-btn-sm np-btn-secondary"
                              title="Early Camera Setup & Hardware Preparation Mode"
                            >
                              <Video className="w-4 h-4 text-[#60A5FA]" /> Prepare Camera
                            </Link>
                            {isReadyToStart ? (
                              <button
                                onClick={() => void handleStartExam(s)}
                                disabled={actionLoadingId === s.id}
                                className="np-btn np-btn-sm np-btn-primary font-semibold"
                              >
                                <Play className="w-4 h-4" /> Start Exam
                              </button>
                            ) : (
                              <span className="np-badge np-badge-warning">
                                Starts {fmtTime(s.scheduled_start)}
                              </span>
                            )}
                          </div>
                        ) : s.status === "COMPLETED" ? (
                          <Link
                            to={`/app/reports`}
                            className="np-btn np-btn-sm np-btn-secondary"
                          >
                            <FileText className="w-4 h-4 text-[#60A5FA]" /> Report
                          </Link>
                        ) : s.assignment_status === "PENDING" ? (
                          <button
                            onClick={() => void handleRespond(s, true)}
                            disabled={actionLoadingId === s.id}
                            className="np-btn np-btn-sm bg-[#FBBF24]/15 hover:bg-[#FBBF24]/25 border border-[#FBBF24]/45 text-[#FBBF24] font-semibold"
                          >
                            Accept
                          </button>
                        ) : s.assignment_status === "EXPIRED" ? (
                          <span className="np-badge np-badge-warning">
                            Expired
                          </span>
                        ) : (
                          <span className="text-[#94A3B8] text-sm">—</span>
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
      <section aria-label="Surveillance Tools" className="space-y-4">
        <h2 className="np-section-title">
          Proctoring &amp; Monitoring Portals
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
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
      className={`p-5 border rounded-xl transition-colors duration-150 cursor-pointer ${
        alert
          ? "border-[#FBBF24]/55 bg-[#151D2E] hover:bg-[#202C42]"
          : highlight
            ? "border-[#34D399]/55 bg-[#151D2E] hover:bg-[#202C42]"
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
                ? "bg-[#34D399]/15 border-[#34D399]/35 text-[#34D399]"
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
      className="np-card-interactive flex flex-col justify-between group"
    >
      <div>
        <div className="flex items-center justify-between mb-3.5">
          <div className="p-2.5 border border-[#303D52] bg-[#202C42] rounded-lg">
            <Icon className="w-5 h-5 text-[#60A5FA]" />
          </div>
          <span className="text-[13px] font-medium text-[#60A5FA] group-hover:text-[#93C5FD] flex items-center gap-1">
            {action} <ExternalLink className="w-3.5 h-3.5" />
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
      className={`px-3 py-1.5 rounded-md text-[13px] transition-colors ${
        active
          ? "bg-[#202C42] text-[#F1F5F9] font-semibold border border-[#303D52]"
          : "text-[#B8C4D6] hover:text-[#F1F5F9] hover:bg-[#202C42]/60 font-medium"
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
    default:
      return (
        <span className="np-badge np-badge-neutral">
          {status || "Unassigned"}
        </span>
      );
  }
}

function LifecycleBadge({ status }: { status: string }) {
  switch (status) {
    case "LIVE":
      return (
        <span className="np-badge np-badge-success">
          ● Live
        </span>
      );
    case "SCHEDULED":
      return (
        <span className="np-badge np-badge-info">
          Scheduled
        </span>
      );
    case "COMPLETED":
      return (
        <span className="np-badge np-badge-neutral">
          Completed
        </span>
      );
    case "CANCELLED":
      return (
        <span className="np-badge np-badge-danger">
          Cancelled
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
