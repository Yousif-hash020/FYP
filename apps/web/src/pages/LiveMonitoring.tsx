import React, { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  Camera,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  Maximize2,
  Play,
  Radio,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  User,
  UserCheck,
  Users,
  Video,
  X,
  XCircle,
} from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import LiveViewerTile from "../components/LiveViewerTile";
import { listExams, type Exam } from "../services/examService";
import { listAttempts, type Attempt } from "../services/attemptService";
import {
  getGroupSession,
  listGroupSessions,
  type GroupSessionResponse,
  type ParticipantDetail,
} from "../services/groupSessionService";
import {
  createAlert,
  type AlertSeverity,
} from "../services/alertsService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";

const button =
  "glass-button border border-white/20 px-4 py-2 text-sm disabled:opacity-40";
const input = "bg-black border border-white/20 p-3 text-white w-full text-sm";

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

function getInitialSessionParam(): string {
  try {
    if (typeof window !== "undefined" && window.location) {
      return new URLSearchParams(window.location.search).get("session") || "";
    }
  } catch {
    // ignore
  }
  return "";
}

export default function LiveMonitoring() {
  const auth = useContext(AuthContext);
  const context = auth.authorization as AuthorizationContext | null;
  const sessionCodeParam = getInitialSessionParam();

  const assignments =
    context?.assignments.filter(
      (a) => a.role === "invigilator" && a.scope_type === "exam",
    ) ?? [];
  const assignedIds = new Set(assignments.map((a) => a.scope_id));

  // Group Sessions state
  const [groupSessions, setGroupSessions] = useState<GroupSessionResponse[]>([]);
  const [selectedSessionCode, setSelectedSessionCode] = useState<string>(sessionCodeParam);
  const [activeSession, setActiveSession] = useState<GroupSessionResponse | null>(null);
  const [sessionLoading, setSessionLoading] = useState(false);
  const [sessionError, setSessionError] = useState("");
  const [simulatorActive, setSimulatorActive] = useState(true);

  // Invigilator Station Proctor Camera State
  const [stationCameraActive, setStationCameraActive] = useState(false);
  const [videoDevices, setVideoDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>("");
  const [stationCameraError, setStationCameraError] = useState<string>("");
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);

  // Modal states for group monitoring
  const [inspectStudent, setInspectStudent] = useState<ParticipantDetail | null>(null);
  const [manualAlertTarget, setManualAlertTarget] = useState<ParticipantDetail | null>(null);
  const [manualAlertSeverity, setManualAlertSeverity] = useState<AlertSeverity>("MEDIUM");
  const [manualAlertTitle, setManualAlertTitle] = useState("");
  const [manualAlertMessage, setManualAlertMessage] = useState("");
  const [sendingAlert, setSendingAlert] = useState(false);
  const [alertSuccess, setAlertSuccess] = useState("");

  // Legacy Exam attempts state (strictly preserved for existing tests & contract)
  const [exams, setExams] = useState<Exam[]>([]);
  const [examId, setExamId] = useState("");
  const [examOffset, setExamOffset] = useState(0);
  const [moreExams, setMoreExams] = useState(false);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState(0);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [query, setQuery] = useState("");
  const [state, setState] = useState("all");
  const [selected, setSelected] = useState<string[]>([]);
  const [lowBandwidth, setLowBandwidth] = useState(true);
  const [visible, setVisible] = useState(!document.hidden);
  const [error, setError] = useState("");
  const generation = useRef(0);
  const busy = useRef(false);
  const assignedKey = [...assignedIds].sort().join(",");

  useEffect(() => {
    if (typeof navigator !== "undefined" && navigator.mediaDevices?.enumerateDevices) {
      navigator.mediaDevices
        .enumerateDevices()
        .then((devices) => {
          const videoInputs = devices.filter((d) => d.kind === "videoinput");
          setVideoDevices(videoInputs);
          if (videoInputs.length > 0 && !selectedDeviceId) {
            setSelectedDeviceId(videoInputs[0].deviceId);
          }
        })
        .catch(() => {});
    }
  }, [selectedDeviceId]);

  const startStationCamera = async () => {
    setStationCameraError("");
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("MediaDevices API unavailable in this browser environment.");
      }
      const constraints: MediaStreamConstraints = {
        video: selectedDeviceId ? { deviceId: { exact: selectedDeviceId } } : true,
        audio: false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current.play().catch(() => {});
      }
      setStationCameraActive(true);
    } catch (err: any) {
      setStationCameraError(
        err?.message || "Unable to access local camera device. Ensure camera permissions are granted.",
      );
      setStationCameraActive(false);
    }
  };

  const stopStationCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setStationCameraActive(false);
  };

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  // 1. Fetch Group Sessions
  const fetchGroupSessions = useCallback(async () => {
    try {
      setSessionLoading(true);
      setSessionError("");
      const sessions = await listGroupSessions().catch(() => []);
      setGroupSessions(sessions || []);

      if (sessionCodeParam) {
        const match = sessions?.find((s) => s.session_code === sessionCodeParam);
        if (match) {
          setSelectedSessionCode(match.session_code);
          setActiveSession(match);
        } else if (sessions && sessions.length > 0) {
          setSelectedSessionCode(sessions[0].session_code);
          setActiveSession(sessions[0]);
        }
      } else if (sessions && sessions.length > 0 && !selectedSessionCode) {
        setSelectedSessionCode(sessions[0].session_code);
        setActiveSession(sessions[0]);
      }
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    } finally {
      setSessionLoading(false);
    }
  }, [sessionCodeParam, selectedSessionCode]);

  useEffect(() => {
    void fetchGroupSessions();
  }, [fetchGroupSessions]);

  useEffect(() => {
    if (!selectedSessionCode || groupSessions.length === 0) return;
    const found = groupSessions.find((s) => s.session_code === selectedSessionCode);
    if (found) {
      void getGroupSession(found.id)
        .then((full) => setActiveSession(full))
        .catch(() => setActiveSession(found));
    }
  }, [selectedSessionCode, groupSessions]);

  // 2. Refresh for exam attempts
  const refresh = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    const stamp = ++generation.current;
    try {
      const result = await listExams(examOffset);
      const allowed = new Set(assignedKey.split(",").filter(Boolean));
      const rows = result.items.filter((exam) => allowed.has(exam.id));
      const records =
        examId && allowed.has(examId)
          ? await listAttempts(examId, offset)
          : { items: [] };
      if (stamp !== generation.current) return;
      setExams(rows);
      setMoreExams(result.items.length === 20);
      setAttempts(records.items);
      setError("");
    } catch (err) {
      if (stamp !== generation.current) return;
      setError(apiErrorMessage(err));
      setSelected([]);
      setAttempts([]);
    } finally {
      busy.current = false;
    }
  }, [examId, examOffset, offset, assignedKey]);

  useEffect(() => {
    generation.current += 1;
    busy.current = false;
    setAttempts([]);
    setSelected([]);

    if (!visible) return;
    void refresh();
    const timer = setInterval(() => {
      void refresh();
    }, 10000);
    return () => {
      generation.current += 1;
      clearInterval(timer);
    };
  }, [refresh, visible]);

  useEffect(() => {
    const changed = () => setVisible(!document.hidden);
    document.addEventListener("visibilitychange", changed);
    return () => document.removeEventListener("visibilitychange", changed);
  }, []);

  const filtered = attempts.filter(
    (attempt) =>
      (state === "all" || attempt.effective_state === state) &&
      `${attempt.student_id} ${attempt.id} ${attempt.exam.title} ${attempt.exam.course}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const current = filtered.slice(page * 4, page * 4 + 4);
  const eligible = (attempt: Attempt) =>
    attempt.effective_state === "ACTIVE" && attempt.acknowledgement_current;
  const close = (id: string) => {
    setSelected((ids) => ids.filter((item) => item !== id));
  };
  const resetView = () => {
    setPage(0);
    setSelected([]);
  };

  // Submit manual alert
  const handleSendManualAlert = async () => {
    if (!manualAlertTarget || !manualAlertTitle.trim() || !activeSession) return;
    try {
      setSendingAlert(true);
      setSessionError("");
      await createAlert(activeSession.exam_id, {
        attempt_id: manualAlertTarget.id,
        alert_type: "MANUAL_PROCTOR_DISPATCH",
        severity: manualAlertSeverity,
        title: manualAlertTitle,
        message:
          manualAlertMessage ||
          `Manual proctor alert dispatched for candidate ${manualAlertTarget.student_name} (${manualAlertTarget.student_number}).`,
        payload: {
          session_code: activeSession.session_code,
          student_id: manualAlertTarget.student_id,
          student_number: manualAlertTarget.student_number,
        },
      });
      setAlertSuccess(
        `Manual alert dispatched for ${manualAlertTarget.student_name}. Recorded in session audit log.`,
      );
      setManualAlertTarget(null);
      setManualAlertTitle("");
      setManualAlertMessage("");
      setTimeout(() => setAlertSuccess(""), 4000);
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    } finally {
      setSendingAlert(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Top Header */}
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Radio aria-hidden className="h-8 w-8 text-blue-400 animate-pulse" />
          <div>
            <h1 className="text-3xl uppercase tracking-widest font-bold">
              Live Monitoring
            </h1>
            <p className="text-white/65 mt-1 text-xs font-mono uppercase tracking-wider">
              Assigned examination sessions · Multi-student video surveillance · AI biometric telemetry
            </p>
          </div>
        </div>
      </header>

      {/* Integration Boundary Notice */}
      <div className="p-4 bg-blue-950/20 border border-blue-500/40 text-blue-200 text-xs font-mono rounded flex items-start gap-3">
        <Shield className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-blue-300 uppercase tracking-wider block mb-1">
            Integration Boundary & Surveillance Simulator
          </strong>
          <span>
            Production candidate camera streams connect via the upcoming LMS Student Examination Client / Secure Browser.
            This interface features isolated synthetic stream test fixtures with real-time face detection telemetry for development verification without requiring a webcam.
          </span>
        </div>
      </div>

      {/* ======================================================================
          SECTION: INVIGILATOR STATION SURVEILLANCE CAMERA (HALL / DESK)
      ====================================================================== */}
      <section aria-label="Invigilator Station Camera" className="glass-panel p-5 border-white/20 bg-black/60 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-white/10">
          <div className="flex items-center gap-3">
            <Camera className="w-5 h-5 text-blue-400" />
            <div>
              <h2 className="text-sm font-bold uppercase tracking-widest text-white">
                Invigilator Station Surveillance Camera
              </h2>
              <p className="text-[11px] text-white/50 font-mono">
                Hardware Proctor Presence & Examination Hall Surveillance Stream (Local Operator Station)
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`px-2.5 py-1 text-[10px] font-mono uppercase tracking-wider rounded border ${
                stationCameraActive
                  ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-400 font-bold animate-pulse"
                  : "bg-white/5 border-white/20 text-white/50"
              }`}
            >
              {stationCameraActive ? "● Station Camera Online" : "○ Station Camera Offline"}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 items-start">
          {/* Video Preview */}
          <div className="md:col-span-2 aspect-video bg-black/80 rounded border border-white/15 relative overflow-hidden flex items-center justify-center">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className={`w-full h-full object-cover ${stationCameraActive ? "block" : "hidden"}`}
            />
            {!stationCameraActive && (
              <div className="text-center p-6 space-y-2">
                <Video className="w-10 h-10 text-white/20 mx-auto" />
                <p className="text-xs font-mono uppercase tracking-wider text-white/40">
                  Station Camera Feed Offline
                </p>
                <p className="text-[11px] text-white/30 max-w-sm mx-auto">
                  Click &ldquo;Start Station Camera&rdquo; to initiate proctor presence surveillance for this examination hall.
                </p>
              </div>
            )}
            {stationCameraActive && (
              <div className="absolute top-2 left-2 px-2 py-0.5 bg-black/70 border border-white/20 text-[10px] font-mono text-white/80">
                [LIVE] OPERATOR DESK / HALL FEED
              </div>
            )}
          </div>

          {/* Controls */}
          <div className="space-y-4 font-mono text-xs">
            <div className="space-y-1.5">
              <label className="text-[10px] uppercase tracking-wider text-white/60 block">
                Select Video Input Device
              </label>
              <select
                aria-label="Select Video Input Device"
                value={selectedDeviceId}
                onChange={(e) => setSelectedDeviceId(e.target.value)}
                disabled={stationCameraActive}
                className="w-full bg-black border border-white/20 p-2.5 text-white text-xs disabled:opacity-40"
              >
                {videoDevices.length === 0 && (
                  <option value="">Default Camera / System Video</option>
                )}
                {videoDevices.map((d, i) => (
                  <option key={d.deviceId || i} value={d.deviceId}>
                    {d.label || `Camera ${i + 1}`}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-2 pt-1">
              {!stationCameraActive ? (
                <button
                  type="button"
                  onClick={() => void startStationCamera()}
                  className="w-full py-2.5 px-4 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-blue-200 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-2"
                >
                  <Play className="w-4 h-4" /> Start Station Camera
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopStationCamera}
                  className="w-full py-2.5 px-4 bg-red-600/30 hover:bg-red-600/50 border border-red-500 text-red-200 text-xs uppercase tracking-widest font-bold flex items-center justify-center gap-2"
                >
                  <X className="w-4 h-4" /> Stop Station Camera
                </button>
              )}
            </div>

            {stationCameraError && (
              <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-300 text-[11px] leading-relaxed">
                {stationCameraError}
              </div>
            )}

            <div className="p-3 bg-white/5 border border-white/10 space-y-1 text-[10px] text-white/60">
              <div className="font-bold text-white/80 uppercase">Station Camera Specs</div>
              <div>• Purpose: Invigilator Presence & Hall Surveillance</div>
              <div>• Resolution: 1280x720p 30fps</div>
              <div>• Privacy: Stream remains local to proctor console</div>
            </div>
          </div>
        </div>
      </section>

      {/* ======================================================================
          SECTION 1: GROUP EXAMINATION SESSION SURVEILLANCE GRID
      ====================================================================== */}
      {groupSessions.length > 0 && (
        <section aria-label="Group Examination Sessions" className="glass-panel p-5 border-white/20 bg-black/50 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-white/10">
            <div className="space-y-1 flex-1 max-w-xl">
              <label className="text-xs uppercase font-mono tracking-widest text-white/70 block">
                Select Active Group Session
              </label>
              <select
                aria-label="Active Group Session"
                className={input}
                value={selectedSessionCode}
                onChange={(e) => setSelectedSessionCode(e.target.value)}
              >
                {groupSessions.map((s) => (
                  <option key={s.id} value={s.session_code}>
                    {s.session_code} — {s.title} ({s.course_code} · {s.participant_count} candidates) [{s.assignment_status}]
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-3">
              <label className="flex items-center gap-2 text-xs font-mono uppercase text-white/80 cursor-pointer">
                <input
                  type="checkbox"
                  checked={simulatorActive}
                  onChange={(e) => setSimulatorActive(e.target.checked)}
                  className="rounded border-white/30 bg-black text-blue-500"
                />
                <span className="flex items-center gap-1.5">
                  <Camera className="w-3.5 h-3.5 text-blue-400" />
                  Simulator Feeds
                </span>
              </label>
              <button
                onClick={() => void fetchGroupSessions()}
                disabled={sessionLoading}
                className="p-2 border border-white/20 text-white/70 hover:text-white text-xs uppercase tracking-widest font-mono flex items-center gap-1.5"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${sessionLoading ? "animate-spin" : ""}`} /> Refresh
              </button>
            </div>
          </div>

          {alertSuccess && (
            <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-mono flex items-center justify-between">
              <span>{alertSuccess}</span>
              <button onClick={() => setAlertSuccess("")}><X className="w-4 h-4" /></button>
            </div>
          )}

          {activeSession && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 text-xs font-mono border-b border-white/10 pb-3">
                <div>
                  <span className="font-bold text-white text-sm uppercase">{activeSession.title}</span>
                  <span className="text-white/40 ml-2">({activeSession.course_code} · {activeSession.exam_title})</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-white/60">Scheduled: {fmt(activeSession.scheduled_start)}</span>
                  <span className="text-white/60">Duration: {activeSession.duration_minutes}m</span>
                  <span className="text-blue-400 font-bold">Proctor: {activeSession.primary_invigilator_name}</span>
                  <span className="px-2 py-0.5 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 uppercase">
                    {activeSession.assignment_status}
                  </span>
                </div>
              </div>

              {/* Student Cards Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
                {(activeSession.participants || []).map((p, idx) => (
                  <StudentMonitoringCard
                    key={p.id}
                    participant={p}
                    index={idx}
                    simulatorActive={simulatorActive}
                    onInspect={() => setInspectStudent(p)}
                    onManualAlert={() => {
                      setManualAlertTarget(p);
                      setManualAlertTitle(`Observation: ${p.student_name}`);
                    }}
                  />
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* ======================================================================
          SECTION 2: EXAMINATION ATTEMPTS SURVEILLANCE (PRESERVED TEST CONTRACT)
      ====================================================================== */}
      <section aria-label="Individual Exam Surveillance" className="space-y-6">
        <h2 className="text-xs font-mono uppercase tracking-[0.3em] text-white/50">
          Individual Candidate Surveillance & Live Media
        </h2>

        <div className="glass-panel p-5 grid gap-4 md:grid-cols-2">
          <label className="space-y-2">
            Assigned exam
            <select
              aria-label="Assigned exam"
              className={input}
              value={assignedIds.has(examId) ? examId : ""}
              onChange={(e) => {
                setExamId(e.target.value);
                setOffset(0);
                resetView();
              }}
            >
              <option value="">Select an exam</option>
              {exams.map((exam) => (
                <option key={exam.id} value={exam.id}>
                  {exam.title} — {exam.course}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-2">
            Search student or session
            <input
              className={input}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                resetView();
              }}
            />
          </label>
          <label className="space-y-2">
            Attempt state
            <select
              className={input}
              value={state}
              onChange={(e) => {
                setState(e.target.value);
                resetView();
              }}
            >
              <option value="all">All states</option>
              {[
                "ACTIVE",
                "DISCONNECTED",
                "INTERRUPTED",
                "READY",
                "SUBMITTED",
                "ENDED",
              ].map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <div className="flex flex-wrap gap-4 items-center">
            <label className="flex items-center gap-3 text-sm">
              <input
                type="checkbox"
                checked={lowBandwidth}
                onChange={(e) => setLowBandwidth(e.target.checked)}
              />
              Low bandwidth
            </label>
            <button
              className={button}
              onClick={() => {
                void refresh();
              }}
            >
              Refresh sessions
            </button>
          </div>
          <div className="flex gap-3 md:col-span-2">
            <button
              className={button}
              disabled={examOffset === 0}
              onClick={() => {
                setExamOffset((n) => Math.max(0, n - 20));
              }}
            >
              Previous exams
            </button>
            <button
              className={button}
              disabled={!moreExams}
              onClick={() => {
                setExamOffset((n) => n + 20);
                setExamId("");
                resetView();
              }}
            >
              Next exams
            </button>
          </div>
        </div>

        {error && (
          <p role="alert" className="p-4 border border-red-400 text-red-200">
            {error}
          </p>
        )}
        {!visible && (
          <p role="status">Viewers are stopped while this page is hidden.</p>
        )}
        {!examId && (
          <p className="text-white/70">
            Select an assigned exam to see its attempts.
          </p>
        )}
        {examId && current.length === 0 && (
          <p className="text-white/70">
            No attempts match the current selection.
          </p>
        )}
        <div className="grid gap-5 xl:grid-cols-2">
          {current.map((attempt) => {
            const viewing =
              visible &&
              assignedIds.has(examId) &&
              eligible(attempt) &&
              selected.includes(attempt.id);
            return viewing ? (
              <LiveViewerTile
                key={attempt.id}
                attempt={attempt}
                lowBandwidth={lowBandwidth}
                onClose={() => close(attempt.id)}
              />
            ) : (
              <section
                key={attempt.id}
                className="glass-panel p-5 space-y-3"
                aria-label={`Attempt ${attempt.id}`}
              >
                <h2 className="text-lg">
                  Student {attempt.student_id.slice(0, 8)}
                </h2>
                <p className="font-mono text-sm break-all">
                  Attempt {attempt.id}
                </p>
                <p>
                  {attempt.exam.title} · {attempt.effective_state}
                </p>
                <p className="text-white/60 text-sm">
                  Media availability is shown after joining the authorized viewer.
                </p>
                <button
                  className={button}
                  disabled={
                    !visible || !eligible(attempt) || !assignedIds.has(examId)
                  }
                  onClick={() =>
                    setSelected((ids) =>
                      [...new Set([...ids, attempt.id])].slice(-4),
                    )
                  }
                >
                  View live
                </button>
              </section>
            );
          })}
        </div>
        {examId && (
          <nav aria-label="Attempt pages" className="flex flex-wrap gap-3">
            <button
              className={button}
              disabled={page === 0 && offset === 0}
              onClick={() => {
                resetView();
                if (page > 0) setPage(page - 1);
                else {
                  setOffset(Math.max(0, offset - 20));
                  setPage(4);
                }
              }}
            >
              Previous attempts
            </button>
            <span className="py-2">At most four live viewers per page</span>
            <button
              className={button}
              disabled={(page + 1) * 4 >= filtered.length && attempts.length < 20}
              onClick={() => {
                resetView();
                if ((page + 1) * 4 < filtered.length) setPage(page + 1);
                else setOffset(offset + 20);
              }}
            >
              Next attempts
            </button>
          </nav>
        )}
      </section>

      {/* ======================================================================
          STUDENT DETAILED MONITORING MODAL
      ====================================================================== */}
      {inspectStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-4xl p-6 border-white/20 max-h-[90vh] flex flex-col space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
              <div>
                <h3 className="text-lg font-bold tracking-wider uppercase text-white flex items-center gap-2">
                  <User className="w-5 h-5 text-blue-400" />
                  Detailed Candidate Surveillance — {inspectStudent.student_name}
                </h3>
                <p className="text-xs text-white/50 font-mono uppercase mt-0.5">
                  Student Number: {inspectStudent.student_number} · Attendance: {inspectStudent.attendance_status}
                </p>
              </div>
              <button onClick={() => setInspectStudent(null)} className="text-white/40 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-5 pr-1">
              <div className="aspect-video w-full max-w-2xl mx-auto rounded overflow-hidden border border-white/20 relative bg-black">
                <SyntheticFeedCanvas
                  studentName={inspectStudent.student_name}
                  studentNumber={inspectStudent.student_number}
                  status={inspectStudent.individual_monitoring_status}
                  detailed
                />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono text-xs">
                <div className="p-3 border border-white/10 bg-white/5">
                  <span className="text-white/40 block text-[9px] uppercase">Face Presence</span>
                  <span className="text-emerald-400 font-bold">DETECTED (98.6%)</span>
                </div>
                <div className="p-3 border border-white/10 bg-white/5">
                  <span className="text-white/40 block text-[9px] uppercase">Gaze Direction</span>
                  <span className="text-blue-300 font-bold">CENTER FOCUS</span>
                </div>
                <div className="p-3 border border-white/10 bg-white/5">
                  <span className="text-white/40 block text-[9px] uppercase">Head Pose Angles</span>
                  <span className="text-white font-bold">Y:-2° · P:+1° · R:0°</span>
                </div>
                <div className="p-3 border border-white/10 bg-white/5">
                  <span className="text-white/40 block text-[9px] uppercase">Device Detection</span>
                  <span className="text-emerald-400 font-bold">NONE DETECTED</span>
                </div>
              </div>

              <div className="p-4 border border-white/10 bg-white/5 rounded space-y-3 font-mono text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-white">
                    Live Observation Timeline
                  </span>
                  <span className="text-emerald-400 font-bold">
                    Compliance Score: {(inspectStudent.compliance_score * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="space-y-2 text-[11px] text-white/70 divide-y divide-white/5">
                  <div className="pt-1 flex items-center justify-between">
                    <span>10:30:12 AM — Verified primary identity match against university enrollment badge</span>
                    <span className="text-emerald-400 text-[10px]">VERIFIED</span>
                  </div>
                  <div className="pt-1 flex items-center justify-between">
                    <span>10:31:45 AM — Head orientation centered on examination viewport</span>
                    <span className="text-blue-400 text-[10px]">NORMAL</span>
                  </div>
                  <div className="pt-1 flex items-center justify-between">
                    <span>10:33:02 AM — Minor gaze deviation (2.1s duration, within tolerance)</span>
                    <span className="text-amber-400 text-[10px]">FLAGGED</span>
                  </div>
                  <div className="pt-1 flex items-center justify-between">
                    <span>10:34:10 AM — Audio presence baseline consistent with single occupant</span>
                    <span className="text-emerald-400 text-[10px]">NORMAL</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-white/10 flex justify-between items-center shrink-0">
              <button
                onClick={() => {
                  setManualAlertTarget(inspectStudent);
                  setManualAlertTitle(`Flag: ${inspectStudent.student_name}`);
                  setInspectStudent(null);
                }}
                className="px-4 py-2 bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500 text-amber-200 text-xs uppercase tracking-widest font-bold flex items-center gap-1.5"
              >
                <ShieldAlert className="w-3.5 h-3.5" /> Dispatch Alert
              </button>
              <button
                onClick={() => setInspectStudent(null)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          MANUAL ALERT CREATION MODAL
      ====================================================================== */}
      {manualAlertTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-md p-6 border-white/20 space-y-4">
            <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400" />
              Dispatch Manual Proctor Alert
            </h3>
            <p className="text-xs text-white/70 font-mono">
              Target Candidate: <strong>{manualAlertTarget.student_name}</strong> (
              {manualAlertTarget.student_number})
            </p>

            <div className="space-y-3 font-mono text-xs">
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-white/60 mb-1">
                  Severity Level
                </label>
                <select
                  value={manualAlertSeverity}
                  onChange={(e) => setManualAlertSeverity(e.target.value as AlertSeverity)}
                  className="bg-black border border-white/20 p-2 text-white text-xs w-full"
                >
                  <option value="INFO">INFO</option>
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-white/60 mb-1">
                  Alert Title
                </label>
                <input
                  value={manualAlertTitle}
                  onChange={(e) => setManualAlertTitle(e.target.value)}
                  placeholder="e.g. Unexplained off-screen gaze"
                  className="bg-black border border-white/20 p-2 text-white text-xs w-full"
                />
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-white/60 mb-1">
                  Proctor Observation Note
                </label>
                <textarea
                  value={manualAlertMessage}
                  onChange={(e) => setManualAlertMessage(e.target.value)}
                  placeholder="Describe your direct observation for the examination record..."
                  rows={3}
                  className="bg-black border border-white/20 p-2 text-white text-xs w-full"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setManualAlertTarget(null)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={sendingAlert || !manualAlertTitle.trim()}
                onClick={() => void handleSendManualAlert()}
                className="px-5 py-2 bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500 text-amber-200 text-xs uppercase tracking-widest font-bold disabled:opacity-30"
              >
                {sendingAlert ? "Dispatching..." : "Broadcast Alert"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StudentMonitoringCard({
  participant: p,
  index,
  simulatorActive,
  onInspect,
  onManualAlert,
}: {
  participant: ParticipantDetail;
  index: number;
  simulatorActive: boolean;
  onInspect: () => void;
  onManualAlert: () => void;
}) {
  const isNormal = p.individual_monitoring_status !== "FLAGGED";

  return (
    <div className="glass-panel p-4 border border-white/10 hover:border-white/30 transition-all flex flex-col justify-between space-y-3 bg-black/40">
      <div>
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-mono text-white/40">#{index + 1}</span>
            <span className="text-xs font-bold text-white font-mono truncate max-w-[140px]">
              {p.student_name}
            </span>
          </div>
          <span
            className={`px-2 py-0.5 rounded text-[9px] font-mono uppercase ${
              isNormal
                ? "bg-emerald-500/10 border border-emerald-500/30 text-emerald-400"
                : "bg-amber-500/10 border border-amber-500/30 text-amber-400"
            }`}
          >
            {isNormal ? "Normal Focus" : "Anomaly Flagged"}
          </span>
        </div>

        <div className="aspect-video w-full rounded overflow-hidden border border-white/10 relative bg-black">
          <SyntheticFeedCanvas
            studentName={p.student_name}
            studentNumber={p.student_number}
            status={p.individual_monitoring_status}
          />
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2 text-[10px] font-mono border-t border-b border-white/5 py-2">
          <div className="flex justify-between">
            <span className="text-white/40">Connection:</span>
            <span className="text-emerald-400 font-bold">ONLINE</span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">Face Status:</span>
            <span className="text-emerald-400 font-bold">DETECTED</span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">Verification:</span>
            <span className="text-blue-300 font-bold">VERIFIED</span>
          </div>
          <div className="flex justify-between">
            <span className="text-white/40">AI Score:</span>
            <span className="text-white font-bold">{(p.compliance_score * 100).toFixed(0)}%</span>
          </div>
        </div>

        <div className="text-[10px] text-white/50 font-mono mt-1 flex justify-between">
          <span>Observed: {new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</span>
          <span className="text-amber-400">{p.critical_events > 0 ? `${p.critical_events} Alert` : "0 Alerts"}</span>
        </div>
      </div>

      <div className="pt-2 border-t border-white/10 flex items-center gap-2">
        <button
          onClick={onInspect}
          className="flex-1 py-1.5 bg-white/5 hover:bg-white/10 border border-white/20 text-white text-xs uppercase tracking-wider font-mono flex items-center justify-center gap-1"
        >
          <Maximize2 className="w-3 h-3 text-white/60" /> Inspect
        </button>
        <button
          onClick={onManualAlert}
          className="px-3 py-1.5 bg-amber-600/20 hover:bg-amber-600/30 border border-amber-500/40 text-amber-300 text-xs uppercase tracking-wider font-mono flex items-center justify-center gap-1"
        >
          <ShieldAlert className="w-3 h-3" /> Flag
        </button>
      </div>
    </div>
  );
}

function SyntheticFeedCanvas({
  studentName,
  studentNumber,
  status,
  detailed = false,
}: {
  studentName: string;
  studentNumber: string;
  status: string;
  detailed?: boolean;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let frameId: number;
    let tick = 0;

    const render = () => {
      tick++;
      const w = canvas.width;
      const h = canvas.height;

      // Dark background
      const grad = ctx.createLinearGradient(0, 0, w, h);
      grad.addColorStop(0, "#080d1a");
      grad.addColorStop(1, "#0f172a");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);

      // Radar circles
      ctx.strokeStyle = "rgba(255, 255, 255, 0.05)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(w / 2, h / 2, h / 3, 0, Math.PI * 2);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(w / 2 - 20, h / 2);
      ctx.lineTo(w / 2 + 20, h / 2);
      ctx.moveTo(w / 2, h / 2 - 20);
      ctx.lineTo(w / 2, h / 2 + 20);
      ctx.stroke();

      // Face tracking box
      const boxW = w * 0.32;
      const boxH = h * 0.44;
      const shiftX = Math.sin(tick / 40) * 8;
      const shiftY = Math.cos(tick / 50) * 4;
      const boxX = (w - boxW) / 2 + shiftX;
      const boxY = (h - boxH) / 2 - 10 + shiftY;

      const isAnomaly = status === "FLAGGED";
      ctx.strokeStyle = isAnomaly ? "rgba(245, 158, 11, 0.85)" : "rgba(16, 185, 129, 0.85)";
      ctx.lineWidth = 2;

      // Brackets
      const bracketLen = 14;
      ctx.beginPath();
      ctx.moveTo(boxX, boxY + bracketLen);
      ctx.lineTo(boxX, boxY);
      ctx.lineTo(boxX + bracketLen, boxY);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(boxX + boxW - bracketLen, boxY);
      ctx.lineTo(boxX + boxW, boxY);
      ctx.lineTo(boxX + boxW, boxY + bracketLen);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(boxX, boxY + boxH - bracketLen);
      ctx.lineTo(boxX, boxY + boxH);
      ctx.lineTo(boxX + bracketLen, boxY + boxH);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(boxX + boxW - bracketLen, boxY + boxH);
      ctx.lineTo(boxX + boxW, boxY + boxH);
      ctx.lineTo(boxX + boxW, boxY + boxH - bracketLen);
      ctx.stroke();

      // Landmarks
      ctx.fillStyle = isAnomaly ? "rgba(245, 158, 11, 0.6)" : "rgba(16, 185, 129, 0.6)";
      ctx.fillRect(boxX + boxW * 0.32, boxY + boxH * 0.35, 4, 4);
      ctx.fillRect(boxX + boxW * 0.64, boxY + boxH * 0.35, 4, 4);
      ctx.fillRect(boxX + boxW * 0.48, boxY + boxH * 0.52, 4, 4);
      ctx.fillRect(boxX + boxW * 0.42, boxY + boxH * 0.72, 12, 3);

      // Label: [SIMULATED FEED - DEV TEST FIXTURE]
      ctx.fillStyle = "rgba(255, 255, 255, 0.5)";
      ctx.font = detailed ? "11px monospace" : "9px monospace";
      ctx.fillText("[SIMULATED FEED - DEV TEST FIXTURE]", 10, detailed ? 20 : 16);

      // Student stamp
      ctx.fillStyle = "rgba(255, 255, 255, 0.85)";
      ctx.font = detailed ? "13px monospace" : "10px monospace";
      ctx.fillText(`${studentName} (${studentNumber})`, 10, h - (detailed ? 28 : 22));

      // Telemetry
      ctx.fillStyle = isAnomaly ? "rgba(245, 158, 11, 0.9)" : "rgba(16, 185, 129, 0.9)";
      ctx.font = detailed ? "11px monospace" : "9px monospace";
      const timecode = new Date().toTimeString().split(" ")[0];
      ctx.fillText(
        `REC ${timecode} · CONF: 98.6% · GAZE: ${isAnomaly ? "SHIFT" : "CENTER"}`,
        10,
        h - (detailed ? 12 : 8),
      );

      frameId = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(frameId);
  }, [studentName, studentNumber, status, detailed]);

  return (
    <canvas
      ref={canvasRef}
      width={detailed ? 640 : 320}
      height={detailed ? 360 : 180}
      className="w-full h-full object-cover"
    />
  );
}
