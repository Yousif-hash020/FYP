import React, { useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  CalendarClock,
  Check,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Play,
  RefreshCw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Users,
  Video,
  X,
  XCircle,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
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
  const { user } = useContext(AuthContext);
  const navigate = useNavigate();

  // If Admin role, render AdminSessions
  const role = user?.role?.toLowerCase() || "";
  const isAdmin = role === "university_admin" || role === "exam_admin" || role === "admin";

  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState("PENDING"); // PENDING | ACCEPTED | DECLINED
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
      fetchInvigilatorSessions();
    }
  }, [isAdmin, fetchInvigilatorSessions]);

  // If user is Admin, render full Admin Group Session management view
  if (isAdmin) {
    return <AdminSessions />;
  }

  // Invigilator View Logic
  const pendingSessions = sessions.filter((s) => s.assignment_status === "PENDING");
  const acceptedSessions = sessions.filter((s) => s.assignment_status === "ACCEPTED");
  const declinedSessions = sessions.filter((s) => s.assignment_status === "DECLINED");

  const handleAccept = async (s) => {
    try {
      setResponding(true);
      setError("");
      await respondToAssignment(s.id, "ACCEPT");
      setSuccessMsg(`Assignment accepted for ${s.title}! You are now authorized to monitor this session.`);
      fetchInvigilatorSessions();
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
      setSuccessMsg(`Assignment declined for ${declineTarget.title}. The examinations office has been alerted.`);
      setDeclineTarget(null);
      setDeclineReason("");
      fetchInvigilatorSessions();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setResponding(false);
    }
  };

  const handleViewRoster = async (s) => {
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
          <p className="text-xs text-gray-400 tracking-[0.2em] uppercase mt-1">
            Review assignment invitations, accept duties, and launch examination monitoring
          </p>
        </div>
        <button
          onClick={fetchInvigilatorSessions}
          disabled={loading}
          className="p-2 border border-white/10 text-white/50 hover:text-white hover:bg-white/5 flex items-center gap-2 text-xs uppercase tracking-widest font-mono"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} /> Refresh
        </button>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-center justify-between font-mono">
          <span>{error}</span>
          <button onClick={() => setError("")}><X className="w-4 h-4" /></button>
        </div>
      )}
      {successMsg && (
        <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center justify-between font-mono">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")}><X className="w-4 h-4" /></button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex border-b border-white/10 text-xs font-mono uppercase tracking-widest">
        <button
          onClick={() => setTab("PENDING")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            tab === "PENDING"
              ? "border-yellow-500 text-yellow-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <Clock className="w-4 h-4" /> Pending Assignments ({pendingSessions.length})
        </button>
        <button
          onClick={() => setTab("ACCEPTED")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
            tab === "ACCEPTED"
              ? "border-emerald-500 text-emerald-400 bg-white/5"
              : "border-transparent text-white/40 hover:text-white/80"
          }`}
        >
          <CheckCircle2 className="w-4 h-4" /> Accepted Sessions ({acceptedSessions.length})
        </button>
        <button
          onClick={() => setTab("DECLINED")}
          className={`px-4 py-3 border-b-2 font-bold transition-colors flex items-center gap-2 ${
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
                  <div
                    key={s.id}
                    className="glass-panel p-5 border border-yellow-500/40 bg-yellow-950/10 flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-start justify-between mb-3">
                        <div>
                          <span className="text-[10px] font-mono font-bold px-2 py-0.5 bg-yellow-500/20 border border-yellow-500/40 text-yellow-300 uppercase">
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
                        <span className="px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border border-yellow-500 text-yellow-300 bg-yellow-500/20 animate-pulse">
                          ACTION REQUIRED
                        </span>
                      </div>

                      <div className="space-y-1.5 my-3 text-[11px] text-white/60 font-mono border-t border-b border-white/5 py-2.5">
                        <div className="flex justify-between">
                          <span className="text-white/40">Scheduled Start:</span>
                          <span className="text-white/90">{fmt(s.scheduled_start)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-white/40">Scheduled End:</span>
                          <span className="text-white/90">{fmt(s.scheduled_end)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-white/40">Duration:</span>
                          <span className="text-white/90">{s.duration_minutes} mins</span>
                        </div>
                        {s.room_location && (
                          <div className="flex justify-between">
                            <span className="text-white/40">Location:</span>
                            <span className="text-white/90">{s.room_location}</span>
                          </div>
                        )}
                        <div className="flex justify-between">
                          <span className="text-white/40">Enrolled Students:</span>
                          <span className="text-white/90 font-bold">{s.participant_count} candidates</span>
                        </div>
                      </div>

                      <p className="text-[10px] text-yellow-300 font-mono mb-4">
                        Please accept or decline this assignment. Accepting grants access to candidate records and live
                        monitoring tools.
                      </p>
                    </div>

                    <div className="pt-3 border-t border-white/10 flex items-center gap-3">
                      <button
                        onClick={() => handleAccept(s)}
                        disabled={responding}
                        className="flex-1 py-2 bg-emerald-600/30 hover:bg-emerald-600/50 border border-emerald-500 text-white text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
                      >
                        <Check className="w-4 h-4 text-emerald-400" /> Accept
                      </button>
                      <button
                        onClick={() => {
                          setDeclineTarget(s);
                          setDeclineReason("");
                        }}
                        disabled={responding}
                        className="px-4 py-2 bg-red-600/20 hover:bg-red-600/40 border border-red-500/50 text-red-300 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
                      >
                        <X className="w-4 h-4" /> Decline
                      </button>
                    </div>
                  </div>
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
                  <div
                    key={s.id}
                    className="glass-panel p-5 border border-emerald-500/30 bg-emerald-950/5 flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-start justify-between mb-3">
                        <div>
                          <span className="text-[10px] font-mono font-bold px-2 py-0.5 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 uppercase">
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
                        <span className="px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border border-emerald-500/50 text-emerald-300 bg-emerald-500/20 flex items-center gap-1">
                          <Check className="w-3 h-3 text-emerald-400" /> CONFIRMED
                        </span>
                      </div>

                      <div className="space-y-1.5 my-3 text-[11px] text-white/60 font-mono border-t border-b border-white/5 py-2.5">
                        <div className="flex justify-between">
                          <span className="text-white/40">Scheduled Start:</span>
                          <span className="text-white/90">{fmt(s.scheduled_start)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-white/40">Scheduled End:</span>
                          <span className="text-white/90">{fmt(s.scheduled_end)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-white/40">Duration:</span>
                          <span className="text-white/90">{s.duration_minutes} mins</span>
                        </div>
                        {s.room_location && (
                          <div className="flex justify-between">
                            <span className="text-white/40">Location:</span>
                            <span className="text-white/90">{s.room_location}</span>
                          </div>
                        )}
                        <div className="flex justify-between">
                          <span className="text-white/40">Enrolled Students:</span>
                          <span className="text-white/90 font-bold">{s.participant_count} candidates</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-white/40">Accepted At:</span>
                          <span className="text-emerald-400/80">{fmt(s.responded_at || s.assigned_at)}</span>
                        </div>
                      </div>
                    </div>

                    <div className="pt-3 border-t border-white/10 flex items-center gap-2">
                      <button
                        onClick={() => handleViewRoster(s)}
                        className="flex-1 py-2 bg-white/5 hover:bg-white/10 border border-white/10 text-white/80 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
                      >
                        <Users className="w-3.5 h-3.5 text-white/50" /> View Roster
                      </button>
                      <button
                        onClick={() => navigate(`/app/live-monitoring?session=${s.session_code}`)}
                        className="flex-1 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-1.5"
                      >
                        <Play className="w-3.5 h-3.5 text-blue-400" /> Launch
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 3. DECLINED TAB */}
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
                      Declined at: {fmt(s.responded_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* ======================================================================
          DECLINE REASON MODAL
      ====================================================================== */}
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

      {/* ======================================================================
          ROSTER VIEW MODAL
      ====================================================================== */}
      {rosterSession && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-lg p-6 border-white/20 max-h-[85vh] flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
              <div>
                <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                  <Users className="w-4 h-4 text-blue-400" /> Candidate Roster ({rosterSession.session_code})
                </h3>
                <p className="text-[10px] text-white/40 font-mono tracking-widest uppercase mt-0.5">
                  {rosterSession.title}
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
                    <span className="px-2 py-0.5 text-[9px] uppercase border border-white/20 text-white/70">
                      {p.attendance_status}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="pt-3 border-t border-white/10 flex justify-end">
              <button
                onClick={() => setRosterSession(null)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
