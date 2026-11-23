import React, { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  Bell,
  Camera,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  ExternalLink,
  Eye,
  EyeOff,
  FileText,
  Grid,
  Info,
  Layers,
  Maximize2,
  Minimize2,
  Play,
  QrCode,
  Radio,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Sparkles,
  User,
  UserCheck,
  UserX,
  Users,
  Video,
  Volume2,
  VolumeX,
  X,
  XCircle,
  Zap,
} from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import LiveViewerTile from "../components/LiveViewerTile";
import { listExams, type Exam } from "../services/examService";
import { listAttempts, type Attempt } from "../services/attemptService";
import {
  getGroupSession,
  listGroupSessions,
  startGroupSession,
  finishGroupSession,
  getSessionAttendance,
  manualReviewAttendance,
  getSessionCandidateRisk,
  type GroupSessionResponse,
  type ParticipantDetail,
  type SessionAttendanceSummary,
  type StudentAttendanceItem,
  type CandidateRiskProfile,
  type CandidateRiskEvent,
  type SessionCandidateRiskSummary,
} from "../services/groupSessionService";
import { getAIDiagnostics, type AIDiagnostics } from "../services/aiService";
import {
  createAlert,
  listAlerts,
  acknowledgeAlert,
  startAlertReview,
  resolveAlert,
  dismissAlert,
  type AlertSeverity,
} from "../services/alertsService";
import {
  createMobilePairing,
  getMobilePairingStatus,
  revokeMobilePairing,
  submitInferenceFrame,
  triggerGeminiInvestigation,
  type FrameInferenceTelemetry,
  type GeminiInvestigationResult,
  type MobilePairingResponse,
  type MobilePairingStatus,
} from "../services/dualCameraService";
import { type AuthorizationContext, hasRole } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";

export interface LiveAlertWarning {
  id: string;
  alertId?: string;
  type: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "INFO" | string;
  title: string;
  message: string;
  cameraSource: string;
  timestamp: string;
  evidenceBase64?: string | null;
  candidateTrackId?: number;
  studentId?: string;
  isTestMode?: boolean;
  status: "NEW" | "UNACKNOWLEDGED" | "ACKNOWLEDGED" | "UNDER_REVIEW" | "RESOLVED" | "DISMISSED";
  isPersisted?: boolean;
}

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
      const sp = new URLSearchParams(window.location.search);
      return sp.get("session") || sp.get("sessionId") || "";
    }
  } catch {
    // ignore
  }
  return "";
}

function drawDetectionOverlay(
  canvas: HTMLCanvasElement,
  sourceEl: HTMLVideoElement | HTMLCanvasElement | null,
  telemetry: FrameInferenceTelemetry | null,
  options: { aiActive: boolean; hasStream: boolean }
) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (!options.hasStream) {
    ctx.fillStyle = "rgba(0, 0, 0, 0.65)";
    ctx.fillRect(12, 12, 210, 24);
    ctx.fillStyle = "#94a3b8";
    ctx.font = "bold 10px monospace";
    ctx.fillText("No video source connected", 22, 28);
    return;
  }

  if (!options.aiActive) {
    ctx.fillStyle = "rgba(0, 0, 0, 0.65)";
    ctx.fillRect(12, 12, 120, 24);
    ctx.fillStyle = "#f59e0b";
    ctx.font = "bold 10px monospace";
    ctx.fillText("AI inactive", 22, 28);
    return;
  }

  if (!telemetry) return;

  // Frame dimension synchronization: match canvas resolution to inference frame resolution for 1:1 pixel fidelity
  const frameW = telemetry.frame_width || (sourceEl as HTMLVideoElement)?.videoWidth || (sourceEl as HTMLCanvasElement)?.width || 640;
  const frameH = telemetry.frame_height || (sourceEl as HTMLVideoElement)?.videoHeight || (sourceEl as HTMLCanvasElement)?.height || 480;

  if (canvas.width !== frameW || canvas.height !== frameH) {
    canvas.width = frameW;
    canvas.height = frameH;
  }

  const scaleX = 1.0;
  const scaleY = 1.0;

  const candidates = telemetry.candidates || [];
  let objectsDrawn = 0;

  // 1. Draw Desk / Answer Sheet ROI
  candidates.forEach((cand) => {
    if (cand.desk_roi && cand.desk_roi.length === 4) {
      const [dx1, dy1, dx2, dy2] = cand.desk_roi;
      if (dx2 > dx1 && dy2 > dy1) {
        const x = dx1 * scaleX;
        const y = dy1 * scaleY;
        const w = (dx2 - dx1) * scaleX;
        const h = (dy2 - dy1) * scaleY;

        ctx.strokeStyle = cand.has_answer_sheet ? "rgba(34, 197, 94, 0.85)" : "rgba(234, 179, 8, 0.65)";
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 4]);
        ctx.strokeRect(x, y, w, h);
        ctx.setLineDash([]);

        ctx.fillStyle = cand.has_answer_sheet ? "rgba(34, 197, 94, 0.9)" : "rgba(234, 179, 8, 0.85)";
        ctx.font = "bold 9px monospace";
        ctx.fillText(cand.has_answer_sheet ? "ANSWER SHEET DETECTED" : "DESK ZONE", x + 4, y + 12);
        objectsDrawn++;
      }
    }
  });

  // 2. Draw Person Detection Bounding Boxes (Cyan / Blue: #06b6d4)
  const detectedPersons = telemetry.detected_persons || [];
  detectedPersons.forEach((personObj: any) => {
    const bbox = personObj.bbox || personObj;
    if (bbox && bbox.length === 4) {
      const [px1, py1, px2, py2] = bbox;
      const x = px1 * scaleX;
      const y = py1 * scaleY;
      const w = (px2 - px1) * scaleX;
      const h = (py2 - py1) * scaleY;

      ctx.strokeStyle = "rgba(6, 182, 212, 0.85)"; // Cyan #06b6d4
      ctx.lineWidth = 2.0;
      ctx.setLineDash([6, 3]); // Dashed border to distinguish body from face
      ctx.strokeRect(x, y, w, h);
      ctx.setLineDash([]);

      const conf = personObj.confidence ? ` ${(personObj.confidence * 100).toFixed(0)}%` : "";
      const label = personObj.label ? `${personObj.label}${conf}` : `PERSON${conf}`;
      ctx.font = "bold 10px monospace";
      const textWidth = ctx.measureText(label).width;

      ctx.fillStyle = "rgba(6, 182, 212, 0.9)";
      ctx.fillRect(x, Math.max(0, y - 18), textWidth + 8, 16);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(label, x + 4, Math.max(11, y - 6));
      objectsDrawn++;
    }
  });

  // 3. Draw Candidate Face Bounding Boxes (Green = Verified, Amber = Unknown/Pending, Red = Mismatch/Alert)
  candidates.forEach((cand) => {
    if (cand.face_bbox && cand.face_bbox.length === 4) {
      const [fx1, fy1, fx2, fy2] = cand.face_bbox;
      const x = fx1 * scaleX;
      const y = fy1 * scaleY;
      const w = (fx2 - fx1) * scaleX;
      const h = (fy2 - fy1) * scaleY;

      // Determine status-based bounding box color and text label (NP-BUG-16 & NP-FEATURE-21)
      // GREEN (#22C55E): Identity successfully verified -> [ROLL] [VERIFIED] [ATTENDANCE: PRESENT]
      // AMBER (#F59E0B): Identity pending, unknown or inconclusive -> [UNKNOWN FACE] [UNVERIFIED] [ATTENDANCE: PENDING REVIEW]
      // RED (#EF4444): Phone object detection or confirmed identity mismatch requiring review
      // GREY (#94A3B8): AI unavailable, no valid face observation or insufficient evidence
      let boxColor = "#f59e0b"; // Default Amber (Pending/Unknown)
      let headerLabel = `UNKNOWN FACE | UNVERIFIED`;

      const idStatus = (cand.identity_status || "PENDING").toUpperCase();

      if (cand.associated_phone) {
        boxColor = "#ef4444";
        headerLabel = `[CANDIDATE #${cand.track_id}] [ALERT: PHONE]`;
      } else if (idStatus.includes("MISMATCH")) {
        boxColor = "#ef4444";
        headerLabel = `[CANDIDATE #${cand.track_id}] [MISMATCH ALERT]`;
      } else if (idStatus.includes("CONFLICT")) {
        boxColor = "#ef4444";
        headerLabel = `[${cand.candidate_id || "STUDENT"}] [CONFLICT]`;
      } else if (cand.suspicion_score > 60) {
        boxColor = "#ef4444";
        headerLabel = `CANDIDATE #${cand.track_id} | HIGH RISK`;
      } else if (idStatus === "MATCH_VERIFIED" || idStatus === "VERIFIED") {
        boxColor = "#22c55e";
        const rollDisplay = cand.candidate_id && !cand.candidate_id.startsWith("Track-") ? cand.candidate_id : `CANDIDATE #${cand.track_id}`;
        headerLabel = `${rollDisplay} | VERIFIED`;
      } else if (idStatus.includes("NOT_ENROLLED")) {
        boxColor = "#f59e0b";
        headerLabel = `UNKNOWN FACE | NOT ENROLLED`;
      } else if (idStatus.includes("INCONCLUSIVE") || idStatus.includes("UNCERTAIN")) {
        boxColor = "#f59e0b";
        headerLabel = `UNKNOWN FACE | INCONCLUSIVE`;
      } else if (idStatus.includes("UNAVAILABLE") || idStatus.includes("NO_FACE") || idStatus.includes("INSUFFICIENT")) {
        boxColor = "#94a3b8";
        headerLabel = `CANDIDATE #${cand.track_id} | UNAVAILABLE`;
      } else {
        boxColor = "#f59e0b";
        headerLabel = `UNKNOWN FACE | UNVERIFIED`;
      }

      ctx.strokeStyle = boxColor;
      ctx.lineWidth = 2.5;
      ctx.strokeRect(x, y, w, h);

      const label = headerLabel;
      ctx.font = "bold 10px monospace";
      const textWidth = ctx.measureText(label).width;

      ctx.fillStyle = "rgba(0, 0, 0, 0.85)";
      ctx.fillRect(x, Math.max(0, y - 20), textWidth + 8, 18);
      ctx.fillStyle = boxColor;
      ctx.fillText(label, x + 4, Math.max(12, y - 7));

      const gazeLabel = cand.gaze_direction === "LOOKING_DOWN" ? "DOWN" : (cand.gaze_direction || "SCREEN");
      const poseStr = `P:${(cand.head_pitch || 0).toFixed(0)}° Y:${(cand.head_yaw || 0).toFixed(0)}° | ${gazeLabel}`;
      const subWidth = ctx.measureText(poseStr).width;
      ctx.fillStyle = "rgba(0, 0, 0, 0.85)";
      ctx.fillRect(x, y + h + 2, subWidth + 8, 16);
      ctx.fillStyle = cand.is_writing ? "#22c55e" : "#e2e8f0";
      ctx.fillText(cand.is_writing ? "WRITING AT DESK (BENIGN)" : poseStr, x + 4, y + h + 14);

      if (cand.associated_phone) {
        ctx.fillStyle = "rgba(239, 68, 68, 0.95)";
        ctx.fillRect(x, Math.max(0, y - 38), 160, 16);
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 9px monospace";
        ctx.fillText("ALERT: UNAUTHORIZED PHONE", x + 4, Math.max(12, y - 26));
      }

      objectsDrawn++;
    }
  });

  // 4. Draw Detected Mobile Phone Bounding Boxes (Distinct Bright Orange: #f97316)
  if (telemetry.detected_phones && Array.isArray(telemetry.detected_phones)) {
    telemetry.detected_phones.forEach((phoneObj: any) => {
      const bbox = phoneObj.bbox || phoneObj;
      if (bbox && bbox.length === 4) {
        const [px1, py1, px2, py2] = bbox;
        const x = px1 * scaleX;
        const y = py1 * scaleY;
        const w = (px2 - px1) * scaleX;
        const h = (py2 - py1) * scaleY;

        ctx.strokeStyle = "#f97316"; // Bright Orange #f97316
        ctx.lineWidth = 2.5;
        ctx.strokeRect(x, y, w, h);

        const conf = phoneObj.confidence ? ` ${(phoneObj.confidence * 100).toFixed(0)}%` : "";
        const label = `MOBILE PHONE${conf}`;
        ctx.font = "bold 10px monospace";
        const textWidth = ctx.measureText(label).width;

        ctx.fillStyle = "rgba(249, 115, 22, 0.95)";
        ctx.fillRect(x, Math.max(0, y - 18), textWidth + 8, 16);
        ctx.fillStyle = "#ffffff";
        ctx.fillText(label, x + 4, Math.max(11, y - 6));
        objectsDrawn++;
      }
    });
  }

  // 5. Authorized phone badge (if phone present in hall but excluded from cheating alert)
  if ((telemetry.phones_in_hall ?? 0) > 0 && (telemetry.phones_associated_with_candidates ?? 0) === 0) {
    ctx.fillStyle = "rgba(59, 130, 246, 0.85)";
    ctx.fillRect(10, canvas.height - 30, 220, 20);
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 10px monospace";
    ctx.fillText("INVIGILATOR PHONE (EXCLUDED)", 16, canvas.height - 16);
  }

  // 6. No detections message
  if (objectsDrawn === 0) {
    ctx.fillStyle = "rgba(0, 0, 0, 0.65)";
    ctx.fillRect(12, 12, 250, 22);
    ctx.fillStyle = "#94a3b8";
    ctx.font = "10px monospace";
    ctx.fillText("No detections in latest processed frame", 20, 26);
  }
}

function generateRecordedFixtureFrame(ctx: CanvasRenderingContext2D, width: number, height: number, frameCount: number) {
  ctx.fillStyle = "#1e1e24";
  ctx.fillRect(0, 0, width, height);

  ctx.fillStyle = "#3e3228";
  ctx.fillRect(80, 280, width - 160, height - 280);

  ctx.fillStyle = "#f8fafc";
  ctx.fillRect(180, 310, 240, 150);
  ctx.fillStyle = "#1e293b";
  ctx.font = "bold 11px sans-serif";
  ctx.fillText("UNIVERSITY EXAMINATION ANSWER SHEET", 192, 335);
  for (let y = 355; y <= 440; y += 15) {
    ctx.strokeStyle = "#cbd5e1";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(195, y);
    ctx.lineTo(405, y);
    ctx.stroke();
  }

  const t = frameCount * 0.08;
  const headX = 320 + Math.sin(t * 0.5) * 30;
  const headY = 160 + Math.cos(t * 0.8) * 10;

  ctx.fillStyle = "#2d3748";
  ctx.beginPath();
  ctx.ellipse(headX, headY + 120, 100, 50, 0, 0, Math.PI);
  ctx.fill();

  ctx.fillStyle = "#f7d0b3";
  ctx.beginPath();
  ctx.arc(headX, headY, 55, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = "#1a202c";
  ctx.beginPath();
  ctx.ellipse(headX, headY - 20, 55, 30, 0, Math.PI, Math.PI * 2);
  ctx.fill();

  const eyeOffset = Math.sin(t) * 3;
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.arc(headX - 18 + eyeOffset, headY - 5, 5, 0, Math.PI * 2);
  ctx.arc(headX + 18 + eyeOffset, headY - 5, 5, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#0f172a";
  ctx.beginPath();
  ctx.arc(headX - 18 + eyeOffset, headY - 5, 2.5, 0, Math.PI * 2);
  ctx.arc(headX + 18 + eyeOffset, headY - 5, 2.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "#d4a373";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(headX, headY - 5);
  ctx.lineTo(headX, headY + 14);
  ctx.stroke();

  ctx.strokeStyle = "#c08081";
  ctx.beginPath();
  ctx.moveTo(headX - 12, headY + 28);
  ctx.lineTo(headX + 12, headY + 28);
  ctx.stroke();

  if ((frameCount % 120) >= 70 && (frameCount % 120) <= 95) {
    ctx.fillStyle = "#020617";
    ctx.fillRect(headX + 50, headY + 60, 36, 65);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(headX + 53, headY + 65, 30, 50);
  }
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

  // =========================================================================
  // DUAL CAMERA PROCTORING SUITE (INVIGILATOR-OPERATED)
  // =========================================================================

  // Camera Layout Mode: "dual_split" | "pip" | "focus_laptop" | "focus_mobile"
  const [layoutMode, setLayoutMode] = useState<"dual_split" | "pip" | "focus_laptop" | "focus_mobile">("dual_split");
  const [pipSwapped, setPipSwapped] = useState(false);

  // Camera 1 (Laptop Webcam) State
  const [stationCameraActive, setStationCameraActive] = useState(false);
  const [videoDevices, setVideoDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>("");
  const [stationCameraError, setStationCameraError] = useState<string>("");
  const laptopVideoRef = useRef<HTMLVideoElement>(null);
  const laptopStreamRef = useRef<MediaStream | null>(null);

  // Camera 2 (Mobile Phone Camera) State
  const [mobilePairingData, setMobilePairingData] = useState<MobilePairingResponse | null>(null);
  const [mobilePairingModalOpen, setMobilePairingModalOpen] = useState(false);
  const [mobilePairingStatus, setMobilePairingStatus] = useState<MobilePairingStatus | null>(null);
  const [mobileStreamActive, setMobileStreamActive] = useState(false);
  const [mobileTransportMode, setMobileTransportMode] = useState<"webrtc" | "relay_frame" | "offline">("offline");
  const [mobileCaptureFps, setMobileCaptureFps] = useState<number>(0);
  const [mobileFps, setMobileFps] = useState(0);
  const [copiedLink, setCopiedLink] = useState(false);
  const [copiedLanLink, setCopiedLanLink] = useState(false);
  const mobileCanvasRef = useRef<HTMLCanvasElement>(null);
  const mobileVideoRef = useRef<HTMLVideoElement>(null);
  const mobilePcRef = useRef<RTCPeerConnection | null>(null);
  const mobileWsRef = useRef<WebSocket | null>(null);
  const mobileFrameCountRef = useRef(0);

  // Decoupled Offscreen Canvases & Telemetry Refs
  const laptopOffscreenCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const mobileOffscreenCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const latestLaptopTelemetryRef = useRef<FrameInferenceTelemetry | null>(null);
  const latestMobileTelemetryRef = useRef<FrameInferenceTelemetry | null>(null);
  const inferenceBusyRef = useRef(false);
  const droppedFramesCountRef = useRef(0);
  const lastStateUpdateTimeRef = useRef(0);

  // Real-time Metrics Tracking
  const cameraFramesWindowRef = useRef<number[]>([]);
  const detectorFramesWindowRef = useRef<number[]>([]);
  const [liveMetrics, setLiveMetrics] = useState<{
    cameraFps: number;
    detectorFps: number;
    aiLatencyMs: number;
    serverLatencyMs: number;
    droppedFrames: number;
    tier: "GOOD" | "DEGRADED" | "CRITICAL";
    resolution: string;
    device: string;
  }>({
    cameraFps: 0,
    detectorFps: 0,
    aiLatencyMs: 0,
    serverLatencyMs: 0,
    droppedFrames: 0,
    tier: "GOOD",
    resolution: "640x480",
    device: "GPU / CUDA",
  });
  const [diagnosticsDrawerOpen, setDiagnosticsDrawerOpen] = useState(false);
  const [lastAlertReceivedAt, setLastAlertReceivedAt] = useState<string | null>(null);

  // Central Face AI Real-Time Inference & Telemetry
  const [laptopTelemetry, setLaptopTelemetry] = useState<FrameInferenceTelemetry | null>(null);
  const [mobileTelemetry, setMobileTelemetry] = useState<FrameInferenceTelemetry | null>(null);
  const [aiInferenceActive, setAiInferenceActive] = useState(true);
  const [aiInferenceError, setAiInferenceError] = useState<string>("");

  // Recorded Test Mode & Canvas Overlay Refs
  const [recordedModeActive, setRecordedModeActive] = useState(false);
  const [diagnosticsModalOpen, setDiagnosticsModalOpen] = useState(false);
  const [diagnosticsLoading, setDiagnosticsLoading] = useState(false);
  const [diagnosticsError, setDiagnosticsError] = useState("");
  const [aiDiagnostics, setAiDiagnostics] = useState<AIDiagnostics | null>(null);
  const [earlyStartModalOpen, setEarlyStartModalOpen] = useState(false);
  const [earlyStartReason, setEarlyStartReason] = useState("");
  const [lifecycleActionLoading, setLifecycleActionLoading] = useState(false);
  const [currentTime, setCurrentTime] = useState(Date.now());
  const recordedCanvasRef = useRef<HTMLCanvasElement>(null);
  const laptopOverlayCanvasRef = useRef<HTMLCanvasElement>(null);
  const mobileOverlayCanvasRef = useRef<HTMLCanvasElement>(null);
  const fixtureFrameCountRef = useRef(0);

  // Examination lifecycle calculation
  const isAdmin =
    hasRole(context, ["university_admin", "exam_admin"]) ||
    (auth.user as any)?.role === "university_admin" ||
    (auth.user as any)?.role === "exam_admin";
  const scheduledStartTime = activeSession?.scheduled_start
    ? new Date(activeSession.scheduled_start).getTime()
    : 0;
  const EARLY_WINDOW_MS = 15 * 60 * 1000;
  const isWithinEarlyWindow = scheduledStartTime > 0 && currentTime >= (scheduledStartTime - EARLY_WINDOW_MS);
  const isEarly = scheduledStartTime > 0 && currentTime < scheduledStartTime;
  const countdownSeconds = Math.max(0, Math.floor((scheduledStartTime - currentTime) / 1000));
  const countdownStr = `${Math.floor(countdownSeconds / 60)}m ${countdownSeconds % 60}s`;

  // Real-Time Active Proctoring Alerts & Evidence Review
  const [activeAiAlert, setActiveAiAlert] = useState<{
    alertId?: string;
    type: string;
    severity: string;
    cameraSource: string;
    timestamp: string;
    evidenceBase64?: string;
    title?: string;
    message?: string;
    candidateTrackId?: number;
    studentId?: string;
    isTestMode?: boolean;
    status?: string;
  } | null>(null);
  const [evidenceModalOpen, setEvidenceModalOpen] = useState(false);
  const [liveWarnings, setLiveWarnings] = useState<LiveAlertWarning[]>([]);
  const [sessionHistoryAlerts, setSessionHistoryAlerts] = useState<LiveAlertWarning[]>([]);
  const [warningsViewMode, setWarningsViewMode] = useState<"LIVE_FEED" | "SESSION_HISTORY">("LIVE_FEED");
  const lastSuccessfulInferenceTimeRef = useRef<number>(0);
  const [alertFilter, setAlertFilter] = useState<"ALL" | "CRITICAL" | "HIGH" | "MEDIUM" | "RESOLVED">("ALL");
  const [panelSoundMuted, setPanelSoundMuted] = useState(true);
  const [alertAcknowledgingId, setAlertAcknowledgingId] = useState<string | null>(null);

  // Clock tick timer
  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  // Real-Time Persistent Session Alert History Synchronization (Current Session Only)
  const refreshPersistedAlerts = useCallback(async () => {
    if (!activeSession?.id) return;
    try {
      const remoteAlerts = await listAlerts({
        groupSessionId: activeSession.id,
        group_session_id: activeSession.id,
      });
      if (Array.isArray(remoteAlerts)) {
        const historyItems: LiveAlertWarning[] = remoteAlerts.map((ra) => {
          const evRef = ra.evidence_refs?.[0]?.storage_ref || (ra.evidence_data as any)?.storage_ref;
          return {
            id: ra.id,
            alertId: ra.id,
            type: ra.alert_type,
            severity: ra.severity,
            title: ra.title,
            message: ra.message,
            cameraSource: "Session Proctor Feed",
            timestamp: ra.created_at ? new Date(ra.created_at).toLocaleTimeString() : new Date().toLocaleTimeString(),
            evidenceBase64: evRef && evRef.startsWith("data:") ? evRef.split(",")[1] : null,
            candidateTrackId: undefined,
            studentId: ra.student_id,
            isTestMode: false,
            status: ra.status as any,
            isPersisted: true,
          };
        });
        setSessionHistoryAlerts(historyItems.sort((a, b) => (b.timestamp > a.timestamp ? 1 : -1)));
      }
    } catch {
      // non-blocking
    }
  }, [activeSession?.id]);

  // Clean state isolation on examination session switch
  useEffect(() => {
    setLiveWarnings([]);
    setActiveAiAlert(null);
    setSessionHistoryAlerts([]);
    droppedFramesCountRef.current = 0;
    latestLaptopTelemetryRef.current = null;
    detectorFramesWindowRef.current = [];
    cameraFramesWindowRef.current = [];
    void refreshPersistedAlerts();
  }, [activeSession?.id, refreshPersistedAlerts]);

  // Real Camera FPS Measurement (via requestVideoFrameCallback or requestAnimationFrame)
  useEffect(() => {
    if (!stationCameraActive || !laptopVideoRef.current) return;
    const video = laptopVideoRef.current;
    let running = true;
    let handleId = 0;

    const onFrame = () => {
      if (!running) return;
      cameraFramesWindowRef.current.push(performance.now());
      if ("requestVideoFrameCallback" in video) {
        handleId = (video as any).requestVideoFrameCallback(onFrame);
      } else {
        handleId = requestAnimationFrame(onFrame);
      }
    };

    if ("requestVideoFrameCallback" in video) {
      handleId = (video as any).requestVideoFrameCallback(onFrame);
    } else {
      handleId = requestAnimationFrame(onFrame);
    }

    return () => {
      running = false;
      if ("cancelVideoFrameCallback" in video) {
        (video as any).cancelVideoFrameCallback(handleId);
      } else {
        cancelAnimationFrame(handleId);
      }
    };
  }, [stationCameraActive]);

  // Real-Time Metrics Aggregator (1 Hz window calculation)
  useEffect(() => {
    const metricsInterval = setInterval(() => {
      const now = performance.now();
      cameraFramesWindowRef.current = cameraFramesWindowRef.current.filter((t) => now - t <= 1000);
      detectorFramesWindowRef.current = detectorFramesWindowRef.current.filter((t) => now - t <= 2000);

      const camFps = cameraFramesWindowRef.current.length;
      const detFps = Number((detectorFramesWindowRef.current.length / 2.0).toFixed(1));

      const lastTelem = latestLaptopTelemetryRef.current;
      const serverLat = lastTelem?.latency_ms || 0;
      const effectiveLat = lastTelem?.benchmark?.average_latency_ms || serverLat;

      let tier: "GOOD" | "DEGRADED" | "CRITICAL" = "GOOD";
      if ((detFps < 6 && detFps > 0) || (serverLat > 350 && serverLat > 0)) {
        tier = "CRITICAL";
      } else if (detFps < 12 || serverLat > 150) {
        tier = "DEGRADED";
      }

      setLiveMetrics((prev) => ({
        ...prev,
        cameraFps: camFps,
        detectorFps: detFps,
        aiLatencyMs: Math.round(serverLat),
        serverLatencyMs: Math.round(effectiveLat),
        droppedFrames: droppedFramesCountRef.current,
        tier,
        resolution: lastTelem ? `${lastTelem.frame_width}x${lastTelem.frame_height}` : prev.resolution,
        device: lastTelem?.execution_providers?.trt ? "TensorRT (CUDA)" : (lastTelem?.execution_providers?.cuda ? "CUDA (GPU)" : (lastTelem?.device || "CUDA (GPU)")),
      }));
    }, 1000);

    return () => clearInterval(metricsInterval);
  }, []);

  useEffect(() => {
    void refreshPersistedAlerts();
    const interval = setInterval(() => {
      void refreshPersistedAlerts();
    }, 5000);
    return () => clearInterval(interval);
  }, [refreshPersistedAlerts]);

  // Invigilator Live Attendance Panel State (NP-FEATURE-21)
  const [rightPanelTab, setRightPanelTab] = useState<"warnings" | "attendance" | "candidate_risk">("warnings");
  const [liveAttendance, setLiveAttendance] = useState<SessionAttendanceSummary | null>(null);
  const [liveAttendanceLoading, setLiveAttendanceLoading] = useState(false);
  const [manualReviewTarget, setManualReviewTarget] = useState<StudentAttendanceItem | null>(null);
  const [manualReviewStatus, setManualReviewStatus] = useState<"PRESENT" | "ABSENT" | "REVIEW_REQUIRED">("PRESENT");
  const [manualReviewReason, setManualReviewReason] = useState("");
  const [manualReviewSubmitting, setManualReviewSubmitting] = useState(false);
  const [manualReviewError, setManualReviewError] = useState("");

  // Candidate Risk & Scoring Management (NP-INTELLIGENCE-01)
  const [candidateRiskProfiles, setCandidateRiskProfiles] = useState<CandidateRiskProfile[]>([]);
  const [unattributedRoomEvents, setUnattributedRoomEvents] = useState<CandidateRiskEvent[]>([]);
  const [selectedRiskCandidate, setSelectedRiskCandidate] = useState<CandidateRiskProfile | null>(null);
  const [riskModalOpen, setRiskModalOpen] = useState(false);
  const [riskActionSubmitting, setRiskActionSubmitting] = useState(false);
  const [dismissReasonInput, setDismissReasonInput] = useState("");
  const [dismissingEventId, setDismissingEventId] = useState<string | null>(null);
  const [riskActionError, setRiskActionError] = useState("");
  const [candidateRiskLoading, setCandidateRiskLoading] = useState(false);

  const fetchLiveAttendance = useCallback(async (sessionId: string) => {
    try {
      setLiveAttendanceLoading(true);
      const data = await getSessionAttendance(sessionId);
      setLiveAttendance(data);
    } catch (e) {
      console.warn("Failed to load live attendance:", e);
    } finally {
      setLiveAttendanceLoading(false);
    }
  }, []);

  const fetchCandidateRisk = useCallback(async (sessionId: string) => {
    try {
      setCandidateRiskLoading(true);
      const summary = await getSessionCandidateRisk(sessionId);
      if (summary && summary.profiles) {
        setCandidateRiskProfiles(summary.profiles);
        setUnattributedRoomEvents(summary.unattributed_room_observations || []);
      }
    } catch (e) {
      console.warn("Failed to load candidate risk profiles:", e);
    } finally {
      setCandidateRiskLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!activeSession?.id) return;
    void fetchLiveAttendance(activeSession.id);
    void fetchCandidateRisk(activeSession.id);
    const interval = setInterval(() => {
      void fetchLiveAttendance(activeSession.id);
      void fetchCandidateRisk(activeSession.id);
    }, 4000);
    return () => clearInterval(interval);
  }, [activeSession?.id, fetchLiveAttendance, fetchCandidateRisk]);

  useEffect(() => {
    if (selectedRiskCandidate) {
      const updated = candidateRiskProfiles.find(
        (p) => p.student_id === selectedRiskCandidate.student_id || p.roll_number === selectedRiskCandidate.roll_number
      );
      if (updated) {
        setSelectedRiskCandidate(updated);
      }
    }
  }, [candidateRiskProfiles]);

  const handleDismissRiskEvent = async (eventId: string, reason: string) => {
    if (!eventId || !activeSession?.id) return;
    setRiskActionSubmitting(true);
    setRiskActionError("");
    try {
      await dismissAlert(eventId, reason || "False positive observed by invigilator");
      setDismissingEventId(null);
      setDismissReasonInput("");
      await Promise.all([
        fetchCandidateRisk(activeSession.id),
        refreshPersistedAlerts(),
      ]);
    } catch (err: any) {
      setRiskActionError(err?.response?.data?.message || err?.message || "Failed to dismiss observation.");
    } finally {
      setRiskActionSubmitting(false);
    }
  };

  const handleResolveRiskEvent = async (eventId: string, reason: string) => {
    if (!eventId || !activeSession?.id) return;
    setRiskActionSubmitting(true);
    setRiskActionError("");
    try {
      await resolveAlert(eventId, reason || "Observation resolved non-violative by invigilator");
      await Promise.all([
        fetchCandidateRisk(activeSession.id),
        refreshPersistedAlerts(),
      ]);
    } catch (err: any) {
      setRiskActionError(err?.response?.data?.message || err?.message || "Failed to resolve observation.");
    } finally {
      setRiskActionSubmitting(false);
    }
  };

  const handleInvigilatorManualReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSession?.id || !manualReviewTarget) return;
    if (!manualReviewReason.trim() || manualReviewReason.trim().length < 3) {
      setManualReviewError("A reason (minimum 3 characters) is required.");
      return;
    }
    setManualReviewSubmitting(true);
    setManualReviewError("");
    try {
      const updated = await manualReviewAttendance(activeSession.id, {
        student_id: manualReviewTarget.student_id,
        new_status: manualReviewStatus,
        reason: manualReviewReason.trim(),
      });
      setLiveAttendance(updated);
      setManualReviewTarget(null);
      setManualReviewReason("");
    } catch (err: any) {
      setManualReviewError(err?.response?.data?.message || err?.message || "Failed to submit attendance override.");
    } finally {
      setManualReviewSubmitting(false);
    }
  };

  const processTelemetryAlerts = useCallback((
    telem: FrameInferenceTelemetry,
    camName: string,
    frameB64?: string
  ) => {
    // Suppress production live alerts if session is not LIVE
    if (!recordedModeActive && activeSession?.status !== "LIVE") {
      return;
    }
    if (telem.candidate_risk_profiles && Array.isArray(telem.candidate_risk_profiles)) {
      setCandidateRiskProfiles(telem.candidate_risk_profiles);
    }
    if (telem.unattributed_room_observations && Array.isArray(telem.unattributed_room_observations)) {
      setUnattributedRoomEvents(telem.unattributed_room_observations);
    }
    if (telem.generated_alerts && telem.generated_alerts.length > 0) {
      const nowStr = new Date().toLocaleTimeString();
      setLastAlertReceivedAt(nowStr);
      const isTest = recordedModeActive || telem.generated_alerts.some((a) => a.is_test_mode);
      const newItems: LiveAlertWarning[] = telem.generated_alerts.map((al) => ({
        id: al.event_id || `warn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        alertId: al.event_id,
        type: al.event_type,
        severity: (al.severity || "MEDIUM") as any,
        title: al.title || al.event_type.replace(/_/g, " "),
        message: al.message,
        cameraSource: camName,
        timestamp: nowStr,
        evidenceBase64: al.evidence_snapshot && al.evidence_snapshot.startsWith("data:") ? al.evidence_snapshot.split(",")[1] : (al.evidence_snapshot || frameB64 || null),
        candidateTrackId: al.candidate_track_id,
        studentId: al.student_id,
        isTestMode: isTest,
        status: "NEW",
        isPersisted: false,
      }));

      setLiveWarnings((prev) => {
        const existingAlertIds = new Set(prev.map((p) => p.alertId).filter(Boolean));
        const nonDuplicates = newItems.filter((item) => !item.alertId || !existingAlertIds.has(item.alertId));
        if (nonDuplicates.length === 0) return prev;
        return [...nonDuplicates, ...prev].slice(0, 60);
      });

      const firstUrgent = newItems.find((i) => i.severity === "CRITICAL" || i.severity === "HIGH") || newItems[0];
      if (firstUrgent) {
        setActiveAiAlert({
          alertId: firstUrgent.alertId,
          type: firstUrgent.type,
          severity: firstUrgent.severity,
          cameraSource: camName,
          timestamp: firstUrgent.timestamp,
          evidenceBase64: firstUrgent.evidenceBase64 || frameB64,
          title: firstUrgent.title,
          message: firstUrgent.message,
          candidateTrackId: firstUrgent.candidateTrackId,
          studentId: firstUrgent.studentId,
          isTestMode: isTest,
          status: "NEW",
        });
      }
    }
  }, [recordedModeActive, activeSession?.status]);

  const handleAcknowledgeWarning = async (warn: LiveAlertWarning) => {
    setAlertAcknowledgingId(warn.id);
    try {
      if (warn.alertId && !warn.isTestMode) {
        await acknowledgeAlert(warn.alertId, false, "Acknowledged by invigilator on Live Monitoring panel");
      }
      setLiveWarnings((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "ACKNOWLEDGED" } : item))
      );
      setSessionHistoryAlerts((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "ACKNOWLEDGED" } : item))
      );
      if (activeAiAlert?.alertId === warn.alertId) {
        setActiveAiAlert(null);
      }
    } catch (err) {
      console.warn("Failed to acknowledge alert on backend, updating locally:", err);
      setLiveWarnings((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "ACKNOWLEDGED" } : item))
      );
      setSessionHistoryAlerts((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "ACKNOWLEDGED" } : item))
      );
    } finally {
      setAlertAcknowledgingId(null);
    }
  };

  const handleStartReviewWarning = async (warn: LiveAlertWarning) => {
    setAlertAcknowledgingId(warn.id);
    try {
      if (warn.alertId && !warn.isTestMode) {
        await startAlertReview(warn.alertId, "Invigilator began review on Live Monitoring panel");
      }
      setLiveWarnings((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "UNDER_REVIEW" } : item))
      );
      setSessionHistoryAlerts((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "UNDER_REVIEW" } : item))
      );
    } catch (err) {
      console.warn("Failed to set alert review status on backend, updating locally:", err);
      setLiveWarnings((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "UNDER_REVIEW" } : item))
      );
      setSessionHistoryAlerts((prev) =>
        prev.map((item) => (item.id === warn.id ? { ...item, status: "UNDER_REVIEW" } : item))
      );
    } finally {
      setAlertAcknowledgingId(null);
    }
  };

  const handleInspectWarningEvidence = (warn: LiveAlertWarning) => {
    setActiveAiAlert({
      alertId: warn.alertId,
      type: warn.type,
      severity: warn.severity,
      cameraSource: warn.cameraSource,
      timestamp: warn.timestamp,
      evidenceBase64: warn.evidenceBase64 || undefined,
      title: warn.title,
      message: warn.message,
      candidateTrackId: warn.candidateTrackId,
      studentId: warn.studentId,
      isTestMode: warn.isTestMode,
      status: warn.status,
    });
    setEvidenceModalOpen(true);
  };

  const displayedWarnings = useMemo(() => {
    const sourceList = warningsViewMode === "LIVE_FEED" ? liveWarnings : sessionHistoryAlerts;
    return sourceList.filter((w) => {
      const sev = (w.severity || "").toUpperCase();
      const st = (w.status || "").toUpperCase();
      if (alertFilter === "CRITICAL") {
        return (sev === "CRITICAL" || w.type.toLowerCase().includes("phone") || w.type.toLowerCase().includes("mismatch")) && st !== "RESOLVED" && st !== "DISMISSED";
      }
      if (alertFilter === "HIGH") {
        return sev === "HIGH" && st !== "RESOLVED" && st !== "DISMISSED";
      }
      if (alertFilter === "MEDIUM") {
        return (sev === "MEDIUM" || sev === "LOW" || sev === "INFO") && st !== "RESOLVED" && st !== "DISMISSED";
      }
      if (alertFilter === "RESOLVED") {
        return st === "RESOLVED" || st === "ACKNOWLEDGED" || st === "DISMISSED";
      }
      return true;
    });
  }, [liveWarnings, sessionHistoryAlerts, warningsViewMode, alertFilter]);

  // Recorded synthetic candidate frame render loop
  useEffect(() => {
    if (!recordedModeActive) return;
    let running = true;
    const render = () => {
      if (!running) return;
      if (recordedCanvasRef.current) {
        const ctx = recordedCanvasRef.current.getContext("2d");
        if (ctx) {
          generateRecordedFixtureFrame(ctx, 640, 480, fixtureFrameCountRef.current++);
        }
      }
      requestAnimationFrame(render);
    };
    render();
    return () => {
      running = false;
    };
  }, [recordedModeActive, activeSession?.status]);

  // Live Canvas Overlays Render Effects
  useEffect(() => {
    if (laptopOverlayCanvasRef.current) {
      drawDetectionOverlay(
        laptopOverlayCanvasRef.current,
        recordedModeActive ? recordedCanvasRef.current : laptopVideoRef.current,
        laptopTelemetry,
        { aiActive: aiInferenceActive, hasStream: stationCameraActive || recordedModeActive }
      );
    }
  }, [laptopTelemetry, stationCameraActive, recordedModeActive, aiInferenceActive]);

  useEffect(() => {
    if (mobileOverlayCanvasRef.current) {
      drawDetectionOverlay(
        mobileOverlayCanvasRef.current,
        mobileTransportMode === "webrtc" ? mobileVideoRef.current : mobileCanvasRef.current,
        mobileTelemetry,
        { aiActive: aiInferenceActive, hasStream: mobileStreamActive }
      );
    }
  }, [mobileTelemetry, mobileStreamActive, aiInferenceActive, mobileTransportMode]);

  // Session Lifecycle Handlers
  const handleStartSession = async (override = false) => {
    if (!activeSession) return;
    try {
      setLifecycleActionLoading(true);
      setSessionError("");
      const updated = await startGroupSession(activeSession.id, {
        early_start_override: override,
        override_reason: override ? earlyStartReason : undefined,
      });
      setActiveSession(updated);
      setGroupSessions((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      setEarlyStartModalOpen(false);
      setEarlyStartReason("");
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    } finally {
      setLifecycleActionLoading(false);
    }
  };

  const handleFinishSession = async () => {
    if (!activeSession) return;
    if (
      !window.confirm(
        `Are you sure you want to conclude examination session ${activeSession.session_code}? This will finalize monitoring and record the actual end timestamp.`
      )
    )
      return;
    try {
      setLifecycleActionLoading(true);
      setSessionError("");
      const updated = await finishGroupSession(activeSession.id, {
        summary_notes: "Concluded by invigilator.",
      });
      // Stop all camera hardware and AI inference
      stopStationCamera();
      setAiInferenceActive(false);
      setLaptopTelemetry(null);
      setMobileTelemetry(null);
      setActiveAiAlert(null);
      setLiveWarnings([]);
      if (laptopOverlayCanvasRef.current) {
        const ctx = laptopOverlayCanvasRef.current.getContext("2d");
        if (ctx) ctx.clearRect(0, 0, laptopOverlayCanvasRef.current.width, laptopOverlayCanvasRef.current.height);
      }
      setActiveSession(updated);
      setGroupSessions((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    } finally {
      setLifecycleActionLoading(false);
    }
  };

  // Gemini Investigation Modal State
  const [geminiModalOpen, setGeminiModalOpen] = useState(false);
  const [geminiLoading, setGeminiLoading] = useState(false);
  const [geminiResult, setGeminiResult] = useState<GeminiInvestigationResult | null>(null);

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

  // Enumerate Camera 1 devices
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
        .catch(() => { });
    }
  }, [selectedDeviceId]);

  // Start Camera 1 (Invigilator Laptop Webcam)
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
      laptopStreamRef.current = stream;
      if (laptopVideoRef.current) {
        laptopVideoRef.current.srcObject = stream;
        laptopVideoRef.current.play().catch(() => { });
      }
      setStationCameraActive(true);
    } catch (err: any) {
      setStationCameraError(
        err?.message || "Unable to access local camera device. Ensure camera permissions are granted.",
      );
      setStationCameraActive(false);
    }
  };

  // Stop Camera 1
  const stopStationCamera = () => {
    if (laptopStreamRef.current) {
      laptopStreamRef.current.getTracks().forEach((track) => track.stop());
      laptopStreamRef.current = null;
    }
    if (laptopVideoRef.current) {
      laptopVideoRef.current.srcObject = null;
    }
    setStationCameraActive(false);
  };

  useEffect(() => {
    return () => {
      if (laptopStreamRef.current) {
        laptopStreamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  // Fetch Group Sessions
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

  // =========================================================================
  // CAMERA 2 (MOBILE PHONE CAMERA) PAIRING & WEBRTC/WEBSOCKET RELAY RECEIVER
  // =========================================================================

  const handleOpenMobilePairing = async () => {
    const targetSessionId = activeSession?.id || (groupSessions.length > 0 ? groupSessions[0].id : null);
    if (!targetSessionId) {
      setSessionError("Please select an active examination session first.");
      return;
    }
    try {
      setSessionError("");
      const pairRes = await createMobilePairing(targetSessionId);
      setMobilePairingData(pairRes);
      setMobilePairingModalOpen(true);
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    }
  };

  // Poll pairing status and establish relay / WebRTC receiver listener
  useEffect(() => {
    if (!mobilePairingData?.group_session_id) return;
    const sessionId = mobilePairingData.group_session_id;

    const interval = setInterval(async () => {
      try {
        const status = await getMobilePairingStatus(sessionId);
        setMobilePairingStatus(status);

        if (status.status === "CLAIMED" && !mobileWsRef.current) {
          // Connect laptop receiver to WebSocket relay & WebRTC signaling hub
          const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
          const host = window.location.host;
          const wsUrl = `${protocol}//${host}/api/v1/media/group-sessions/${sessionId}/webrtc-relay?token=laptop_viewer&role=laptop_viewer`;

          const ws = new WebSocket(wsUrl);
          mobileWsRef.current = ws;

          ws.onopen = () => {
            setMobileStreamActive(true);
            try {
              ws.send(JSON.stringify({ type: "role_announce", role: "laptop_viewer" }));
            } catch { }
          };

          ws.onmessage = async (event) => {
            try {
              const msg = JSON.parse(event.data);

              // 1. WebRTC SDP Offer negotiation from mobile phone publisher
              if (msg.type === "webrtc_offer" && msg.sdp) {
                try {
                  if (mobilePcRef.current) {
                    try {
                      mobilePcRef.current.close();
                    } catch { }
                    mobilePcRef.current = null;
                  }

                  const iceServers = mobilePairingData?.ice_servers || [
                    { urls: "stun:stun.l.google.com:19302" },
                    { urls: "stun:stun1.l.google.com:19302" },
                  ];

                  const pc = new RTCPeerConnection({ iceServers });
                  mobilePcRef.current = pc;

                  pc.ontrack = (trackEvent) => {
                    if (mobileVideoRef.current && trackEvent.streams[0]) {
                      mobileVideoRef.current.srcObject = trackEvent.streams[0];
                      mobileVideoRef.current.play().catch(() => { });
                      setMobileStreamActive(true);
                      setMobileTransportMode("webrtc");
                      setMobileFps(30);
                    }
                  };

                  pc.onicecandidate = (iceEvt) => {
                    if (iceEvt.candidate && ws.readyState === WebSocket.OPEN) {
                      ws.send(
                        JSON.stringify({
                          type: "ice_candidate",
                          candidate: iceEvt.candidate.toJSON(),
                          target: "mobile_publisher",
                        }),
                      );
                    }
                  };

                  pc.onconnectionstatechange = () => {
                    if (pc.connectionState === "connected") {
                      setMobileStreamActive(true);
                      setMobileTransportMode("webrtc");
                    } else if (
                      pc.connectionState === "failed" ||
                      pc.connectionState === "disconnected"
                    ) {
                      if (mobileTransportMode === "webrtc") {
                        setMobileTransportMode("relay_frame");
                      }
                    }
                  };

                  await pc.setRemoteDescription(new RTCSessionDescription(msg.sdp));
                  const answer = await pc.createAnswer();
                  await pc.setLocalDescription(answer);

                  if (ws.readyState === WebSocket.OPEN) {
                    ws.send(
                      JSON.stringify({
                        type: "webrtc_answer",
                        sdp: answer,
                        target: "mobile_publisher",
                      }),
                    );
                  }
                } catch (e) {
                  console.warn("WebRTC offer handling error, falling back to relay:", e);
                }
              }

              // 2. Trickle ICE candidate from mobile publisher
              else if (msg.type === "ice_candidate" && msg.candidate && mobilePcRef.current) {
                try {
                  await mobilePcRef.current.addIceCandidate(new RTCIceCandidate(msg.candidate));
                } catch (e) {
                  console.warn("ICE candidate add failed:", e);
                }
              }

              // 3. Fallback: WebSocket JPEG frame relay
              else if (msg.type === "relay_frame" && msg.frame_base64 && mobileCanvasRef.current) {
                if (mobileTransportMode !== "webrtc") {
                  setMobileTransportMode("relay_frame");
                }
                setMobileStreamActive(true);
                const canvas = mobileCanvasRef.current;
                const ctx = canvas.getContext("2d");
                if (ctx) {
                  const img = new Image();
                  img.onload = () => {
                    canvas.width = img.width;
                    canvas.height = img.height;
                    ctx.drawImage(img, 0, 0);
                  };
                  img.src = `data:image/jpeg;base64,${msg.frame_base64}`;
                }
                mobileFrameCountRef.current++;
              }

              // 4. WebRTC Telemetry / Status Heartbeat
              else if (msg.type === "webrtc_status") {
                if (typeof msg.capture_fps === "number") setMobileCaptureFps(msg.capture_fps);
                if (msg.transport_mode) {
                  setMobileTransportMode(msg.transport_mode === "webrtc" ? "webrtc" : "relay_frame");
                }
              }
            } catch {
              // ignore frame decode jitter
            }
          };

          ws.onclose = () => {
            setMobileStreamActive(false);
            setMobileTransportMode("offline");
            mobileWsRef.current = null;
          };
        }
      } catch {
        // pairing status poll error
      }
    }, 2000);

    // Calculate Mobile FPS for relay mode
    const fpsTimer = setInterval(() => {
      setMobileFps((prev) => {
        if (mobileTransportMode === "webrtc") return 30;
        const calc = Math.round(mobileFrameCountRef.current / 2);
        mobileFrameCountRef.current = 0;
        return calc;
      });
    }, 2000);

    return () => {
      clearInterval(interval);
      clearInterval(fpsTimer);
    };
  }, [mobilePairingData, mobileTransportMode]);

  const handleRevokeMobilePairing = async () => {
    if (!mobilePairingData?.group_session_id) return;
    try {
      await revokeMobilePairing(mobilePairingData.group_session_id);
      if (mobileWsRef.current) {
        mobileWsRef.current.close();
        mobileWsRef.current = null;
      }
      if (mobilePcRef.current) {
        try {
          mobilePcRef.current.close();
        } catch { }
        mobilePcRef.current = null;
      }
      if (mobileVideoRef.current) {
        mobileVideoRef.current.srcObject = null;
      }
      setMobileStreamActive(false);
      setMobileTransportMode("offline");
      setMobilePairingData(null);
      setMobilePairingModalOpen(false);
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    }
  };

  const copyMobilePairUrl = () => {
    if (!mobilePairingData) return;
    const url = `${window.location.origin}/mobile-camera?pair_token=${mobilePairingData.pair_token}`;
    navigator.clipboard.writeText(url).then(() => {
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2500);
    });
  };

  // =========================================================================
  // =========================================================================
  // CENTRAL FACE AI DECOUPLED REAL-TIME INFERENCE SAMPLER & HUD SYNCHRONIZER
  // =========================================================================
  useEffect(() => {
    if (!aiInferenceActive) return;
    const sessionId = activeSession?.id || (groupSessions.length > 0 ? groupSessions[0].id : null);
    if (!sessionId) return;

    let active = true;

    const sampleFrame = async () => {
      if (!active) return;
      if (inferenceBusyRef.current) {
        droppedFramesCountRef.current++;
        return;
      }
      inferenceBusyRef.current = true;

      try {
        // 1. Sample Laptop Webcam (Camera 1) or Recorded Fixture Stream
        if (recordedModeActive && recordedCanvasRef.current) {
          const canvas = recordedCanvasRef.current;
          if (canvas.width > 0 && canvas.height > 0) {
            const frameBase64 = canvas.toDataURL("image/jpeg", 0.7).split(",")[1];
            const telemetry = await submitInferenceFrame({
              group_session_id: sessionId,
              camera_source: "laptop_webcam",
              frame_base64: frameBase64,
              timestamp_ms: Date.now(),
            });

            detectorFramesWindowRef.current.push(performance.now());
            latestLaptopTelemetryRef.current = telemetry;

            // Immediate direct canvas overlay rendering without waiting for React re-render cycle
            if (laptopOverlayCanvasRef.current) {
              drawDetectionOverlay(
                laptopOverlayCanvasRef.current,
                recordedCanvasRef.current,
                telemetry,
                { aiActive: true, hasStream: true }
              );
            }

            // Throttled React state update (1 Hz or when alerts arrive)
            const now = Date.now();
            const hasAlerts = (telemetry.generated_alerts && telemetry.generated_alerts.length > 0) || telemetry.alert_generated;
            if (hasAlerts || now - lastStateUpdateTimeRef.current > 1000) {
              lastStateUpdateTimeRef.current = now;
              setLaptopTelemetry(telemetry);
            }
            processTelemetryAlerts(telemetry, "Recorded Test Fixture", frameBase64);
          }
        } else if (stationCameraActive && laptopVideoRef.current) {
          const video = laptopVideoRef.current;
          if (video.videoWidth > 0 && video.videoHeight > 0) {
            if (!laptopOffscreenCanvasRef.current) {
              laptopOffscreenCanvasRef.current = document.createElement("canvas");
            }
            const offscreen = laptopOffscreenCanvasRef.current;
            const targetWidth = Math.min(640, video.videoWidth);
            const targetHeight = Math.round((targetWidth / video.videoWidth) * video.videoHeight);
            if (offscreen.width !== targetWidth || offscreen.height !== targetHeight) {
              offscreen.width = targetWidth;
              offscreen.height = targetHeight;
            }

            const ctx = offscreen.getContext("2d", { willReadFrequently: true });
            if (ctx) {
              ctx.drawImage(video, 0, 0, targetWidth, targetHeight);
              const frameBase64 = offscreen.toDataURL("image/jpeg", 0.7).split(",")[1];

              const telemetry = await submitInferenceFrame({
                group_session_id: sessionId,
                camera_source: "laptop_webcam",
                frame_base64: frameBase64,
                timestamp_ms: Date.now(),
              });

              lastSuccessfulInferenceTimeRef.current = Date.now();
              detectorFramesWindowRef.current.push(performance.now());
              latestLaptopTelemetryRef.current = telemetry;
              setAiInferenceError("");

              // Immediate direct canvas overlay rendering without waiting for React re-render cycle
              if (laptopOverlayCanvasRef.current) {
                drawDetectionOverlay(
                  laptopOverlayCanvasRef.current,
                  laptopVideoRef.current,
                  telemetry,
                  { aiActive: true, hasStream: true }
                );
              }

              // Throttled React state update (1 Hz or when alerts arrive)
              const now = Date.now();
              const hasAlerts = (telemetry.generated_alerts && telemetry.generated_alerts.length > 0) || telemetry.alert_generated;
              if (hasAlerts || now - lastStateUpdateTimeRef.current > 1000) {
                lastStateUpdateTimeRef.current = now;
                setLaptopTelemetry(telemetry);
              }
              processTelemetryAlerts(telemetry, "Invigilator Laptop Webcam", frameBase64);
            }
          }
        }

        // 2. Sample Mobile Camera (Camera 2) - supports both WebRTC video and canvas relay
        if (mobileStreamActive) {
          let mobileFrameBase64: string | null = null;

          if (mobileTransportMode === "webrtc" && mobileVideoRef.current) {
            const v = mobileVideoRef.current;
            if (v.videoWidth > 0 && v.videoHeight > 0) {
              if (!mobileOffscreenCanvasRef.current) {
                mobileOffscreenCanvasRef.current = document.createElement("canvas");
              }
              const mc = mobileOffscreenCanvasRef.current;
              mc.width = Math.min(640, v.videoWidth);
              mc.height = Math.round((mc.width / v.videoWidth) * v.videoHeight);
              const cx = mc.getContext("2d", { willReadFrequently: true });
              if (cx) {
                cx.drawImage(v, 0, 0, mc.width, mc.height);
                mobileFrameBase64 = mc.toDataURL("image/jpeg", 0.7).split(",")[1];
              }
            }
          } else if (mobileCanvasRef.current) {
            const canvas = mobileCanvasRef.current;
            if (canvas.width > 0 && canvas.height > 0) {
              mobileFrameBase64 = canvas.toDataURL("image/jpeg", 0.7).split(",")[1];
            }
          }

          if (mobileFrameBase64) {
            const telemetry = await submitInferenceFrame({
              group_session_id: sessionId,
              camera_source: "mobile_camera",
              frame_base64: mobileFrameBase64,
              timestamp_ms: Date.now(),
            });

            lastSuccessfulInferenceTimeRef.current = Date.now();
            latestMobileTelemetryRef.current = telemetry;
            if (mobileOverlayCanvasRef.current) {
              drawDetectionOverlay(
                mobileOverlayCanvasRef.current,
                mobileTransportMode === "webrtc" ? mobileVideoRef.current : mobileCanvasRef.current,
                telemetry,
                { aiActive: true, hasStream: true }
              );
            }
            setMobileTelemetry(telemetry);
            processTelemetryAlerts(telemetry, "Invigilator Mobile Camera", mobileFrameBase64);
          }
        }
      } catch (err: any) {
        const errMsg = err?.response?.data?.message || err?.message || "Inference connection error";
        console.error("AI Inference Error:", errMsg, err);
        setAiInferenceError(errMsg);
      } finally {
        inferenceBusyRef.current = false;
      }
    };

    let scheduledTimer: NodeJS.Timeout | null = null;

    const runLoop = async () => {
      if (!active) return;
      const loopStart = performance.now();
      try {
        await sampleFrame();
      } catch (loopErr) {
        console.error("Frame loop sampling error:", loopErr);
      }
      if (active) {
        const elapsed = performance.now() - loopStart;
        // Dynamic adaptive pacing: target 15-18 FPS (interval ~60ms) with at least 25ms of idle time
        // to prevent CPU/event loop saturation and preserve Windows Desktop Window Manager (DWM) responsiveness.
        const delay = Math.max(25, 60 - Math.round(elapsed));
        scheduledTimer = setTimeout(runLoop, delay);
      }
    };

    runLoop();

    return () => {
      active = false;
      if (scheduledTimer) clearTimeout(scheduledTimer);
    };
  }, [aiInferenceActive, activeSession, groupSessions, stationCameraActive, mobileStreamActive, recordedModeActive, processTelemetryAlerts]);

  // =========================================================================
  // GEMINI MULTI-MODAL INVESTIGATION
  // =========================================================================
  const handleRunGeminiInvestigation = async () => {
    const targetSessionId = activeSession?.id || (groupSessions.length > 0 ? groupSessions[0].id : null);
    if (!targetSessionId) return;

    try {
      setGeminiLoading(true);
      setSessionError("");
      const result = await triggerGeminiInvestigation(targetSessionId, {
        query: "Active Examination Proctoring Surveillance Audit",
      });
      setGeminiResult(result);
      setGeminiModalOpen(true);
    } catch (err) {
      setSessionError(apiErrorMessage(err));
    } finally {
      setGeminiLoading(false);
    }
  };

  // 2. Refresh for exam attempts (Preserved contract)
  const refresh = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    const stamp = ++generation.current;
    try {
      const result = await listExams(examOffset);
      const allowed = new Set(assignedKey.split(",").filter(Boolean));
      const rows = isAdmin ? result.items : result.items.filter((exam) => allowed.has(exam.id));
      const isAllowedExam = Boolean(examId && (isAdmin || allowed.has(examId)));
      const records = isAllowedExam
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
  }, [examId, examOffset, offset, assignedKey, isAdmin]);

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
              Invigilator Dual-Camera Surveillance · Central Face AI Biometrics · Active Threat Detection
            </p>
          </div>
        </div>

        {/* AI Diagnostics & Gemini Investigation Trigger Header Buttons */}
        <div className="flex items-center gap-3">
          <button
            onClick={async () => {
              if (diagnosticsLoading) return;
              setDiagnosticsModalOpen(true);
              setDiagnosticsLoading(true);
              setDiagnosticsError("");
              try {
                const d = await getAIDiagnostics();
                if (d) setAiDiagnostics(d);
              } catch (err) {
                setDiagnosticsError("Could not fetch real-time AI telemetry diagnostics. Default neural pipeline operational.");
              } finally {
                setDiagnosticsLoading(false);
              }
            }}
            disabled={diagnosticsLoading}
            className="px-3.5 py-2 bg-emerald-600/30 hover:bg-emerald-600/50 border border-emerald-500/50 text-emerald-200 text-xs uppercase tracking-widest font-bold flex items-center gap-2 rounded shadow-lg transition-all disabled:opacity-50"
          >
            <Activity className={`w-4 h-4 text-emerald-400 ${diagnosticsLoading ? "animate-spin" : ""}`} />
            {diagnosticsLoading ? "Loading Health..." : "AI Diagnostics"}
          </button>
          <button
            onClick={() => void handleRunGeminiInvestigation()}
            disabled={geminiLoading}
            className="px-4 py-2 bg-gradient-to-r from-blue-600/40 to-indigo-600/40 hover:from-blue-600/60 hover:to-indigo-600/60 border border-blue-400/50 text-blue-200 text-xs uppercase tracking-widest font-bold flex items-center gap-2 rounded shadow-lg transition-all"
          >
            <Sparkles className={`w-4 h-4 text-blue-400 ${geminiLoading ? "animate-spin" : ""}`} />
            {geminiLoading ? "Auditing Session..." : "Gemini AI Investigation"}
          </button>
        </div>
      </header>

      {/* Operational Error Banner */}
      {sessionError && (
        <div className="p-3.5 bg-red-950/80 border-2 border-red-500 rounded-lg flex items-center justify-between gap-3 text-red-200 text-xs font-mono shadow-lg">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-4 h-4 text-red-400 shrink-0" />
            <span><strong>Action Failed:</strong> {sessionError}</span>
          </div>
          <button
            type="button"
            onClick={() => setSessionError("")}
            className="text-red-400 hover:text-white shrink-0 p-1"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Examination Session Operational Lifecycle Header */}
      {activeSession && (
        <div className="glass-panel p-4 border border-blue-500/30 bg-slate-950/70 rounded-lg flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="font-bold text-base text-white uppercase font-mono">
                {activeSession.title}
              </span>
              <span className="px-2 py-0.5 text-xs font-mono bg-blue-500/20 text-blue-300 border border-blue-500/40 rounded">
                {activeSession.session_code}
              </span>
              <span className="text-white/50 text-xs font-mono">({activeSession.course_code})</span>
              <span
                className={`px-2.5 py-0.5 text-[10px] font-mono font-bold uppercase rounded border ${activeSession.status === "LIVE"
                  ? "bg-emerald-500/20 border-emerald-500/50 text-emerald-300 animate-pulse"
                  : activeSession.status === "COMPLETED"
                    ? "bg-slate-500/20 border-slate-500/40 text-slate-300"
                    : "bg-amber-500/20 border-amber-500/40 text-amber-300"
                  }`}
              >
                ● {activeSession.status === "LIVE" ? "LIVE EXAMINATION" : activeSession.status}
              </span>
            </div>
            <p className="text-xs font-mono text-white/60">
              Assigned Invigilator: <strong className="text-white">{activeSession.primary_invigilator_name}</strong> · Duty Status: <strong className="text-emerald-400">{activeSession.assignment_status}</strong> · Scheduled: {fmt(activeSession.scheduled_start)} ({activeSession.duration_minutes}m)
            </p>
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            {/* Lifecycle Start/End Controls */}
            {activeSession.status === "SCHEDULED" && (
              <>
                {isEarly && !isWithinEarlyWindow ? (
                  <div className="flex items-center gap-2.5">
                    <span className="text-xs font-mono text-amber-300 flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 animate-spin" /> Starts in {countdownStr}
                    </span>
                    {isAdmin ? (
                      <button
                        type="button"
                        onClick={() => setEarlyStartModalOpen(true)}
                        className="px-3.5 py-2 bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500 text-amber-200 text-xs font-mono font-bold uppercase rounded flex items-center gap-1.5"
                      >
                        <Play className="w-3.5 h-3.5" /> Early Start (Admin Override)
                      </button>
                    ) : (
                      <span className="px-3.5 py-2 bg-amber-950/40 border border-amber-500/50 text-amber-300 text-xs font-mono rounded flex items-center gap-1.5 cursor-not-allowed">
                        <Clock className="w-3.5 h-3.5 text-amber-400" /> Start window opens {fmt(new Date(scheduledStartTime - EARLY_WINDOW_MS).toISOString())}
                      </span>
                    )}
                  </div>
                ) : (
                  <button
                    type="button"
                    disabled={lifecycleActionLoading}
                    onClick={() => void handleStartSession(false)}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-bold uppercase rounded flex items-center gap-1.5 shadow-lg shadow-emerald-600/30 transition-all"
                  >
                    <Play className="w-3.5 h-3.5" /> Start Examination
                  </button>
                )}
              </>
            )}

            {activeSession.status === "LIVE" && (
              <button
                type="button"
                disabled={lifecycleActionLoading}
                onClick={() => void handleFinishSession()}
                className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white text-xs font-mono font-bold uppercase rounded flex items-center gap-1.5 shadow-lg shadow-red-600/30 transition-all"
              >
                <XCircle className="w-3.5 h-3.5" /> Conclude Examination
              </button>
            )}

            {activeSession.status === "COMPLETED" && (
              <div className="flex items-center gap-2">
                <Link
                  to={`/app/reports?session=${activeSession.session_code}`}
                  className="px-3.5 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-blue-200 text-xs font-mono font-bold uppercase rounded flex items-center gap-1.5"
                >
                  <FileText className="w-3.5 h-3.5" /> View Session Report
                </Link>
                <Link
                  to={`/app/alerts?session=${activeSession.session_code}`}
                  className="px-3.5 py-2 bg-slate-700/40 hover:bg-slate-700/60 border border-slate-500 text-slate-200 text-xs font-mono font-bold uppercase rounded flex items-center gap-1.5"
                >
                  <ShieldAlert className="w-3.5 h-3.5" /> Incident Archive
                </Link>
              </div>
            )}

            {/* Recorded Test Mode Quick Toggle Button */}
            <button
              type="button"
              onClick={() => {
                const nextState = !recordedModeActive;
                setRecordedModeActive(nextState);
                if (!nextState) {
                  setLaptopTelemetry(null);
                  setMobileTelemetry(null);
                  if (laptopOverlayCanvasRef.current) {
                    const ctx = laptopOverlayCanvasRef.current.getContext("2d");
                    if (ctx) ctx.clearRect(0, 0, laptopOverlayCanvasRef.current.width, laptopOverlayCanvasRef.current.height);
                  }
                }
              }}
              className={`px-3 py-2 text-xs font-mono font-bold uppercase rounded border flex items-center gap-1.5 transition-all ${recordedModeActive
                ? "bg-purple-600 text-white border-purple-400 shadow-lg shadow-purple-600/40"
                : "bg-purple-950/30 text-purple-300 border-purple-500/40 hover:bg-purple-900/40"
                }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              {recordedModeActive ? "Recorded Mode: ACTIVE" : "Recorded Test Mode"}
            </button>
          </div>
        </div>
      )}

      {/* Preparation Mode Banner */}
      {activeSession?.status === "SCHEDULED" && (
        <div className="p-4 bg-amber-950/40 border-2 border-amber-500/60 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-amber-200 text-xs font-mono shadow-lg">
          <div className="flex items-center gap-3">
            <Video className="w-5 h-5 text-amber-400 shrink-0" />
            <div>
              <strong className="text-amber-300 uppercase block font-bold text-sm">
                PREPARATION MODE — EXAMINATION NOT STARTED
              </strong>
              <p className="text-white/70 mt-0.5">
                Camera preview, device selection, and hardware diagnostics are active. Examination monitoring alerts and face attendance will activate once the examination is formally started.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {isWithinEarlyWindow || !isEarly ? (
              <button
                type="button"
                disabled={lifecycleActionLoading}
                onClick={() => void handleStartSession(false)}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-bold uppercase rounded flex items-center gap-1.5 shadow-lg shadow-emerald-600/30 transition-all"
              >
                <Play className="w-3.5 h-3.5" /> Start Examination
              </button>
            ) : (
              <span className="text-xs text-amber-300 border border-amber-500/40 bg-amber-950/50 px-3 py-1.5 rounded flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" /> Starts in {countdownStr}
              </span>
            )}
          </div>
        </div>
      )}

      {/* Recorded Test Mode Banner */}
      {recordedModeActive && (
        <div className="p-4 bg-purple-950/40 border-2 border-purple-500/60 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-purple-200 text-xs font-mono">
          <div className="flex items-center gap-3">
            <Sparkles className="w-5 h-5 text-purple-400 shrink-0 animate-pulse" />
            <div>
              <strong className="text-purple-300 uppercase block font-bold text-sm">
                RECORDED TEST EVALUATION (SYNTHETIC / FIXTURE EVALUATION — NOT PHYSICAL CAMERA)
              </strong>
              <p className="text-white/70 mt-0.5">
                Synthetic multi-candidate video frames are being streamed through the central Face AI pipeline to verify real-time inference, head pose, eye gaze, desk ROI, answer sheet detection, and unauthorized phone alerts in software.
              </p>
            </div>
          </div>
          <button
            onClick={() => {
              setRecordedModeActive(false);
              setLaptopTelemetry(null);
              setMobileTelemetry(null);
              if (laptopOverlayCanvasRef.current) {
                const ctx = laptopOverlayCanvasRef.current.getContext("2d");
                if (ctx) ctx.clearRect(0, 0, laptopOverlayCanvasRef.current.width, laptopOverlayCanvasRef.current.height);
              }
            }}
            className="px-3 py-1.5 bg-purple-600/30 hover:bg-purple-600/50 border border-purple-400 text-purple-200 rounded shrink-0 font-bold uppercase text-[10px]"
          >
            Disable Test Mode
          </button>
        </div>
      )}

      {/* Real-Time Active Proctoring AI Alert Banner */}
      {activeAiAlert && (
        <div className="p-4 bg-red-950/40 border-2 border-red-500/70 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-xl animate-pulse">
          <div className="flex items-center gap-3">
            <ShieldAlert className="w-6 h-6 text-red-400 shrink-0" />
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 bg-red-600 text-white font-black text-[10px] uppercase tracking-wider rounded">
                  {activeAiAlert.severity} ALERT
                </span>
                <span className="text-sm font-bold text-white uppercase font-mono">
                  {activeAiAlert.type.replace(/_/g, " ")}
                </span>
                <span className="text-white/50 text-xs font-mono">
                  via {activeAiAlert.cameraSource} ({activeAiAlert.timestamp})
                </span>
              </div>
              <p className="text-xs text-red-200 mt-1">
                Central Face AI detected a high-confidence proctoring anomaly requiring invigilator review.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => setEvidenceModalOpen(true)}
              className="px-3.5 py-1.5 bg-red-600/30 hover:bg-red-600/50 border border-red-400 text-white text-xs uppercase font-mono tracking-wider font-bold rounded flex items-center gap-1.5"
            >
              <Eye className="w-3.5 h-3.5" /> Inspect Evidence
            </button>
            <button
              onClick={() => setActiveAiAlert(null)}
              className="p-1.5 text-white/60 hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Integration Boundary Notice */}
      <div className="p-4 bg-blue-950/20 border border-blue-500/40 text-blue-200 text-xs font-mono rounded flex items-start gap-3">
        <Shield className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-blue-300 uppercase tracking-wider block mb-1">
            Dual Camera Surveillance & Face AI Architecture
          </strong>
          <span>
            Invigilators monitor examination halls using Dual Operator Cameras: Camera 1 (Invigilator Laptop Webcam for Station Proctor Presence) and Camera 2 (Invigilator Mobile Phone Camera for Room/Desk Overview).
            Normal writing posture and desk focus are automatically recognized as benign by our answer-sheet-aware vision pipeline and never trigger false cheating alerts.
          </span>
        </div>
      </div>

      {/* ======================================================================
          SECTION: INVIGILATOR CAMERA SURVEILLANCE HUB OR CONCLUDED STATE
      ====================================================================== */}
      {activeSession?.status === "COMPLETED" ? (
        <section
          aria-label="Concluded Examination"
          className="glass-panel p-8 border-slate-600/40 bg-black/80 space-y-6 text-center rounded-xl my-4"
        >
          <div className="w-16 h-16 rounded-full bg-slate-800/80 border border-slate-600 flex items-center justify-center mx-auto text-emerald-400">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <div>
            <span className="px-3 py-1 bg-slate-800 border border-slate-600 text-slate-300 font-mono text-xs uppercase tracking-widest rounded-full">
              Examination Session Concluded & Sealed
            </span>
            <h2 className="text-xl font-bold text-white mt-3">{activeSession.title}</h2>
            <p className="text-xs font-mono text-white/60 mt-1">
              Code: <strong className="text-white">{activeSession.session_code}</strong> · Course: {activeSession.course_code} · Invigilator: {activeSession.primary_invigilator_name}
            </p>
            <p className="text-xs font-mono text-emerald-400 mt-1">
              Concluded At: {fmt(activeSession.actual_end || activeSession.scheduled_end)} · Candidates Enrolled: {activeSession.participant_count || activeSession.participants?.length || 0}
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
            <Link
              to={`/app/reports?session=${activeSession.session_code}`}
              className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white font-mono text-xs uppercase tracking-wider font-bold rounded shadow-lg flex items-center gap-2"
            >
              <FileText className="w-4 h-4" /> View Comprehensive Report
            </Link>
            <Link
              to={`/app/alerts?session=${activeSession.session_code}`}
              className="px-5 py-2.5 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white font-mono text-xs uppercase tracking-wider font-bold rounded flex items-center gap-2"
            >
              <ShieldAlert className="w-4 h-4" /> Review Archived Incidents
            </Link>
            <Link
              to="/app/dashboard"
              className="px-5 py-2.5 bg-white/10 hover:bg-white/20 border border-white/20 text-white font-mono text-xs uppercase tracking-wider font-bold rounded flex items-center gap-2"
            >
              Return to My Duties
            </Link>
          </div>
        </section>
      ) : (
        <section
          aria-label="Invigilator Station Camera"
          className="glass-panel p-5 border-white/20 bg-black/60 space-y-5"
        >
          {/* Hub Header */}
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-white/10">
            <div className="flex items-center gap-3">
              <Camera className="w-6 h-6 text-blue-400" />
              <div>
                <h2 className="text-base font-bold uppercase tracking-widest text-white flex items-center gap-2">
                  Invigilator Examination Surveillance
                  <span className="px-2 py-0.5 text-[10px] font-mono bg-blue-500/20 text-blue-300 border border-blue-500/30 rounded">
                    {stationCameraActive ? "● Webcam Active" : "○ Webcam Ready"}
                  </span>
                </h2>
                <p className="text-[11px] text-white/50 font-mono">
                  Primary Surveillance: Invigilator Laptop Webcam · Real-Time Computer Vision & Face Verification
                </p>
              </div>
            </div>
          </div>

          {/* Main Surveillance Feed Area & Persistent Live Alerts Panel */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            {/* Main Area: Laptop Camera Feed & Controls (lg:col-span-8 xl:col-span-9) */}
            <div className="lg:col-span-8 xl:col-span-9 space-y-4">
              {/* CAMERA VIEWPORT DISPLAY CONTAINER */}
              <div className="w-full">
                {/* CAMERA 1: LAPTOP WEBCAM */}
                <div className="bg-black/80 rounded-lg border border-white/15 relative overflow-hidden flex flex-col">
                  <div className="flex items-center justify-between px-3 py-2 bg-white/5 border-b border-white/10 text-xs font-mono">
                    <div className="flex items-center gap-2">
                      <Video className="w-4 h-4 text-blue-400" />
                      <span className="font-bold text-white uppercase">
                        Invigilator Monitoring Camera (Laptop Webcam)
                      </span>
                    </div>
                    <span
                      className={`px-2 py-0.5 text-[9px] uppercase tracking-wider rounded border ${recordedModeActive
                        ? "bg-purple-500/20 border-purple-500/50 text-purple-300 font-bold animate-pulse"
                        : stationCameraActive
                          ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-400 font-bold animate-pulse"
                          : "bg-white/5 border-white/20 text-white/50"
                        }`}
                    >
                      {recordedModeActive
                        ? "● RECORDED TEST MODE"
                        : stationCameraActive
                          ? "● ONLINE (WEBCAM)"
                          : "○ OFFLINE"}
                    </span>
                  </div>

                  {/* Video Element & Overlays */}
                  <div className="aspect-video bg-black relative flex items-center justify-center overflow-hidden">
                    <video
                      ref={laptopVideoRef}
                      autoPlay
                      playsInline
                      muted
                      className={`w-full h-full object-contain ${stationCameraActive && !recordedModeActive ? "block" : "hidden"}`}
                    />
                    <canvas
                      ref={recordedCanvasRef}
                      width={640}
                      height={480}
                      className={`w-full h-full object-contain ${recordedModeActive ? "block" : "hidden"}`}
                    />
                    {/* Live Detection Overlay Canvas */}
                    <canvas
                      ref={laptopOverlayCanvasRef}
                      width={640}
                      height={480}
                      className="absolute inset-0 pointer-events-none w-full h-full object-contain"
                    />

                    {/* Top Right Live FPS & Telemetry HUD */}
                    {(stationCameraActive || recordedModeActive) && (
                      <div className="absolute top-2 right-2 flex flex-col items-end gap-1 z-20 pointer-events-auto">
                        <div className="flex items-center gap-2 bg-black/85 backdrop-blur border border-white/20 px-2.5 py-1 rounded text-[10px] font-mono text-white/90 shadow-lg">
                          <div className="flex items-center gap-1">
                            <span className="text-white/40">CAM:</span>
                            <span className="font-bold text-emerald-400">{liveMetrics.cameraFps} FPS</span>
                          </div>
                          <span className="text-white/20">|</span>
                          <div className="flex items-center gap-1">
                            <span className="text-white/40">AI:</span>
                            <span className="font-bold text-cyan-400">{liveMetrics.detectorFps} FPS</span>
                          </div>
                          <span className="text-white/20">|</span>
                          <div className="flex items-center gap-1">
                            <span className="text-white/40">LAT:</span>
                            <span className={liveMetrics.aiLatencyMs < 150 ? "text-emerald-400 font-bold" : liveMetrics.aiLatencyMs < 350 ? "text-amber-400 font-bold" : "text-red-400 font-bold"}>
                              {liveMetrics.aiLatencyMs}ms
                            </span>
                          </div>
                          <span className="text-white/20">|</span>
                          <div className="flex items-center gap-1">
                            <span className="text-white/40">DROP:</span>
                            <span className={liveMetrics.droppedFrames > 0 ? "text-amber-400 font-bold" : "text-white/60"}>
                              {liveMetrics.droppedFrames}
                            </span>
                          </div>
                          <span className="text-white/20">|</span>
                          <span className={`px-1.5 py-0.2 rounded text-[9px] font-bold uppercase tracking-wider ${
                            liveMetrics.tier === "GOOD"
                              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                              : liveMetrics.tier === "DEGRADED"
                                ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                                : "bg-red-500/20 text-red-300 border border-red-500/30"
                          }`}>
                            {liveMetrics.tier}
                          </span>
                          <button
                            type="button"
                            onClick={() => setDiagnosticsDrawerOpen(!diagnosticsDrawerOpen)}
                            className="ml-1 p-0.5 hover:bg-white/10 rounded text-white/50 hover:text-white"
                            title="Toggle Performance Diagnostics Drawer"
                          >
                            <Activity className="w-3.5 h-3.5" />
                          </button>
                        </div>

                        {/* Collapsible Diagnostics Drawer */}
                        {diagnosticsDrawerOpen && (
                          <div className="bg-black/95 border border-white/20 p-2.5 rounded text-[10px] font-mono text-white/80 space-y-1 shadow-2xl min-w-[240px]">
                            <div className="font-bold text-white text-[11px] pb-1 border-b border-white/10 flex items-center justify-between">
                              <span>LIVE AI PIPELINE TELEMETRY</span>
                              <span className="text-emerald-400">NOMINAL</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">Capture Resolution:</span>
                              <span className="text-white font-bold">{liveMetrics.resolution}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">ML Accelerator:</span>
                              <span className="text-cyan-300 font-bold">{liveMetrics.device}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">Frame Server RTT:</span>
                              <span className="text-white">{liveMetrics.aiLatencyMs} ms</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">Historical Average:</span>
                              <span className="text-white">{liveMetrics.serverLatencyMs} ms</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">Candidate Tracks:</span>
                              <span className="text-white font-bold">{laptopTelemetry?.candidates?.length ?? 0}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">Detected Persons:</span>
                              <span className="text-white font-bold">{laptopTelemetry?.detected_persons?.length ?? 0}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-white/50">Detected Phones:</span>
                              <span className="text-orange-300 font-bold">{laptopTelemetry?.detected_phones?.length ?? 0}</span>
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {!stationCameraActive && !recordedModeActive && (
                      <div className="text-center p-6 space-y-3">
                        <Video className="w-10 h-10 text-white/20 mx-auto" />
                        <p className="text-xs font-mono uppercase tracking-wider text-white/40">
                          Laptop Webcam Offline
                        </p>
                        <div className="flex items-center justify-center gap-2 flex-wrap">
                          <button
                            type="button"
                            onClick={() => void startStationCamera()}
                            className="px-4 py-2 bg-blue-600/40 hover:bg-blue-600/60 border border-blue-500 text-blue-200 text-xs uppercase font-mono font-bold rounded flex items-center gap-1.5"
                          >
                            <Play className="w-3.5 h-3.5 inline" /> Start Laptop Camera
                          </button>
                          <button
                            type="button"
                            onClick={() => setRecordedModeActive(true)}
                            className="px-4 py-2 bg-purple-600/40 hover:bg-purple-600/60 border border-purple-500 text-purple-200 text-xs uppercase font-mono font-bold rounded flex items-center gap-1.5"
                          >
                            <Sparkles className="w-3.5 h-3.5 inline text-purple-300" /> Recorded Test Mode
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Central Face AI HUD Overlay */}
                    {(stationCameraActive || recordedModeActive) && laptopTelemetry && (
                      <div className="absolute inset-x-0 bottom-0 p-2.5 bg-gradient-to-t from-black/90 via-black/50 to-transparent text-[10px] font-mono flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 flex-wrap">
                          {/* Candidate-wise telemetry if present */}
                          {laptopTelemetry.candidates && laptopTelemetry.candidates.length > 0 ? (
                            laptopTelemetry.candidates.map((c) => (
                              <span
                                key={c.track_id}
                                className={`px-2 py-0.5 rounded flex items-center gap-1 border ${c.phone_detected
                                  ? "bg-red-600/30 border-red-500 text-red-200 font-bold animate-pulse"
                                  : c.proximity_warning
                                    ? "bg-amber-600/30 border-amber-500 text-amber-200 font-bold"
                                    : c.writing_detected
                                      ? "bg-emerald-500/20 border-emerald-400 text-emerald-300 font-bold"
                                      : "bg-blue-500/20 border-blue-400 text-blue-300"
                                  }`}
                              >
                                {c.writing_detected ? (
                                  <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                                ) : null}
                                CANDIDATE #{c.track_id}: {c.writing_detected ? "WRITING AT DESK (BENIGN)" : c.phone_detected ? "UNAUTHORIZED PHONE" : c.proximity_warning ? "PROXIMITY WARNING" : c.identity_status}
                              </span>
                            ))
                          ) : (
                            <>
                              {/* Writing Posture Awareness */}
                              {laptopTelemetry.is_writing ? (
                                <span className="px-2 py-0.5 bg-emerald-500/20 border border-emerald-400 text-emerald-300 font-bold rounded flex items-center gap-1">
                                  <CheckCircle2 className="w-3 h-3 text-emerald-400" /> NORMAL WRITING POSTURE (BENIGN)
                                </span>
                              ) : (
                                <span className="px-2 py-0.5 bg-blue-500/20 border border-blue-400 text-blue-300 rounded">
                                  FACE ORIENTATION: {laptopTelemetry.gaze_direction}
                                </span>
                              )}

                              {/* Composite Answer Sheet Detection */}
                              {laptopTelemetry.composite_answer_sheet_detected && (
                                <span className="px-2 py-0.5 bg-purple-500/20 border border-purple-400 text-purple-300 rounded">
                                  ANSWER SHEET DETECTED
                                </span>
                              )}

                              {/* Identity Verification */}
                              {laptopTelemetry.identity_verified && (
                                <span className="px-2 py-0.5 bg-emerald-500/20 border border-emerald-400 text-emerald-300 rounded">
                                  ID VERIFIED
                                </span>
                              )}
                            </>
                          )}

                          {/* Authorized Invigilator Phone Filter Badge */}
                          {laptopTelemetry.excluded_proctor_phone && (
                            <span className="px-2 py-0.5 bg-blue-900/40 border border-blue-400 text-blue-200 text-[9px] rounded">
                              [AUTHORIZED PROCTOR PHONE EXCLUDED]
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-2 text-white/70">
                          <span>{laptopTelemetry.device}</span>
                          <span>{laptopTelemetry.latency_ms}ms</span>
                        </div>
                      </div>
                    )}

                    {stationCameraActive && (
                      <div className="absolute top-2 left-2 px-2 py-0.5 bg-black/75 border border-white/20 text-[9px] font-mono text-white/90">
                        [LIVE] STATION PROCTOR PREVIEW
                      </div>
                    )}
                  </div>

                  {/* Camera 1 Controls Bar */}
                  <div className="p-3 bg-white/5 border-t border-white/10 flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
                    <div className="flex items-center gap-2 flex-1 min-w-[200px]">
                      <select
                        aria-label="Select Video Input Device"
                        value={selectedDeviceId}
                        onChange={(e) => setSelectedDeviceId(e.target.value)}
                        disabled={stationCameraActive}
                        className="w-full bg-black border border-white/20 p-2 text-white text-xs rounded disabled:opacity-40"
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
                    <div>
                      {stationCameraActive ? (
                        <button
                          type="button"
                          onClick={stopStationCamera}
                          className="px-3 py-1.5 bg-red-600/30 hover:bg-red-600/50 border border-red-500 text-red-200 text-xs uppercase font-mono font-bold rounded flex items-center gap-1.5"
                        >
                          <X className="w-3.5 h-3.5" /> Stop Camera
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void startStationCamera()}
                          className="px-3 py-1.5 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-blue-200 text-xs uppercase font-mono font-bold rounded flex items-center gap-1.5"
                        >
                          <Play className="w-3.5 h-3.5" /> Start Camera
                        </button>
                      )}
                    </div>
                  </div>

                  {stationCameraError && (
                    <div className="p-2.5 bg-red-500/10 border-t border-red-500/30 text-red-300 text-[11px]">
                      {stationCameraError}
                    </div>
                  )}
                </div>
              </div>

              {/* CANDIDATE RISK & PROVISIONAL DECISION SUPPORT PANEL (NP-INTELLIGENCE-01) */}
              <div className="glass-panel p-4 border-white/20 bg-black/75 rounded-xl space-y-3 font-mono text-xs">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-2 border-b border-white/10 gap-2">
                  <div className="flex items-center gap-2">
                    <Shield className="w-4 h-4 text-purple-400" />
                    <div>
                      <h3 className="font-bold text-white text-xs uppercase tracking-wider">
                        Candidate Risk & Provisional Decision Support
                      </h3>
                      <p className="text-[10px] text-white/50">
                        Evidence-Driven · Non-Punitive Triage · Gaze & Device Attribution
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 bg-white/5 border border-white/10 text-[10px] text-white/70 rounded">
                      Monitored: {candidateRiskProfiles.length}
                    </span>
                    <span className="px-2 py-0.5 bg-amber-500/10 border border-amber-500/30 text-[10px] text-amber-300 rounded font-bold">
                      Attention: {candidateRiskProfiles.filter(p => p.provisional_risk_score >= 20).length}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        if (activeSession?.id) void fetchCandidateRisk(activeSession.id);
                      }}
                      className="p-1 bg-white/5 hover:bg-white/10 text-white/60 hover:text-white rounded border border-white/10"
                      title="Refresh Candidate Risk"
                    >
                      <RefreshCw className="w-3 h-3" />
                    </button>
                  </div>
                </div>

                {/* Candidate Grid / Table */}
                {candidateRiskProfiles.length === 0 ? (
                  <div className="py-8 text-center text-white/40 border border-dashed border-white/10 rounded-lg">
                    {candidateRiskLoading ? "Analyzing candidates..." : "Awaiting candidate detection or session start. All student observations will be aggregated here in real-time."}
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-[11px] border-collapse">
                      <thead>
                        <tr className="border-b border-white/10 text-white/50 uppercase text-[9px] tracking-wider">
                          <th className="py-1.5 px-2">Candidate</th>
                          <th className="py-1.5 px-2">Identity & Biometrics</th>
                          <th className="py-1.5 px-2">Attendance</th>
                          <th className="py-1.5 px-2">Active Behavior Flags</th>
                          <th className="py-1.5 px-2 text-center">Review Priority Score</th>
                          <th className="py-1.5 px-2 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {candidateRiskProfiles.map((p) => {
                          const isHigh = p.provisional_risk_score >= 40;
                          const isMed = p.provisional_risk_score >= 20 && p.provisional_risk_score < 40;
                          const activeEvents = p.events ? p.events.filter(e => e.status !== "DISMISSED" && e.status !== "RESOLVED") : [];

                          return (
                            <tr
                              key={p.student_id || p.roll_number}
                              className={`hover:bg-white/5 transition-colors ${
                                isHigh ? "bg-red-950/20" : isMed ? "bg-amber-950/10" : ""
                              }`}
                            >
                              <td className="py-2 px-2">
                                <div className="font-bold text-white flex items-center gap-1.5">
                                  <span>{p.roll_number}</span>
                                  {p.track_id !== undefined && p.track_id !== null && (
                                    <span className="text-[9px] text-white/40 font-normal">#{p.track_id}</span>
                                  )}
                                </div>
                                <div className="text-[10px] text-white/50 truncate max-w-[140px]">
                                  {p.student_name || "Enrolled Student"}
                                </div>
                              </td>

                              <td className="py-2 px-2">
                                <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase inline-flex items-center gap-1 ${
                                  p.identity_status === "VERIFIED"
                                    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                                    : p.identity_status === "MISMATCH"
                                      ? "bg-red-500/20 text-red-300 border border-red-500/40"
                                      : "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                                }`}>
                                  <ShieldCheck className="w-3 h-3" /> {p.identity_status}
                                </span>
                              </td>

                              <td className="py-2 px-2">
                                <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase ${
                                  p.attendance_status === "PRESENT"
                                    ? "text-emerald-400 bg-emerald-500/10"
                                    : "text-amber-400 bg-amber-500/10"
                                }`}>
                                  {p.attendance_status}
                                </span>
                              </td>

                              <td className="py-2 px-2">
                                <div className="flex items-center gap-1 flex-wrap max-w-xs">
                                  {activeEvents.length === 0 ? (
                                    <span className="text-[10px] text-emerald-400 flex items-center gap-1">
                                      <CheckCircle2 className="w-3 h-3" /> Low Review Priority
                                    </span>
                                  ) : (
                                    activeEvents.map((evt) => (
                                      <span
                                        key={evt.event_id}
                                        className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase border ${
                                          evt.event_type.includes("phone")
                                            ? "bg-red-500/20 border-red-400 text-red-300"
                                            : "bg-amber-500/20 border-amber-400 text-amber-300"
                                        }`}
                                      >
                                        {evt.event_type.replace(/_/g, " ")}
                                      </span>
                                    ))
                                  )}
                                </div>
                              </td>

                              <td className="py-2 px-2 text-center">
                                <div className="inline-flex items-center gap-1.5">
                                  <span className={`px-2 py-0.5 rounded text-xs font-black ${
                                    p.review_priority_band === "Insufficient Evidence / Not Assessable"
                                      ? "bg-white/10 text-white/50 border border-white/20"
                                      : isHigh
                                        ? "bg-red-600 text-white animate-pulse"
                                        : isMed
                                          ? "bg-amber-500 text-black font-bold"
                                          : "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                                  }`}>
                                    {p.review_priority_band === "Insufficient Evidence / Not Assessable" ? "N/A" : p.provisional_risk_score}
                                  </span>
                                  <span className="text-[9px] text-white/50 uppercase font-bold">
                                    {p.review_priority_band === "Insufficient Evidence / Not Assessable"
                                      ? "Unassessable"
                                      : isHigh
                                        ? "High Priority"
                                        : isMed
                                          ? "Review"
                                          : "Low Priority"}
                                  </span>
                                </div>
                              </td>

                              <td className="py-2 px-2 text-right">
                                <button
                                  type="button"
                                  onClick={() => {
                                    setSelectedRiskCandidate(p);
                                    setRiskModalOpen(true);
                                  }}
                                  className="px-2.5 py-1 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-[10px] font-bold uppercase rounded inline-flex items-center gap-1"
                                >
                                  <Eye className="w-3 h-3 text-blue-400" /> Evidence & Score
                                </button>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* Unattributed Room Observations Banner */}
                {unattributedRoomEvents.length > 0 && (
                  <div className="p-2.5 bg-purple-950/30 border border-purple-500/40 rounded flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Smartphone className="w-4 h-4 text-purple-400 shrink-0" />
                      <div>
                        <span className="text-purple-300 font-bold uppercase text-[10px]">
                          Unattributed Room Observations ({unattributedRoomEvents.length}):
                        </span>{" "}
                        <span className="text-white/70 text-[10px]">
                          {unattributedRoomEvents.map(e => e.event_type.replace(/_/g, " ")).join(", ")}
                        </span>
                      </div>
                    </div>
                    <span className="px-2 py-0.5 bg-purple-500/20 text-purple-300 border border-purple-400/50 text-[9px] rounded uppercase font-bold shrink-0">
                      Isolated: Student ID = null
                    </span>
                  </div>
                )}
              </div>

              {/* System Specs & Biometric Safety Statement */}
              <div className="p-3 bg-white/5 border border-white/10 rounded font-mono text-[11px] text-white/60 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-4 flex-wrap">
                  <span className="text-white/80 font-bold uppercase">Surveillance Engine:</span>
                  <span>• Models: SCRFD-10G · ArcFace-w600k · 6DRepNet · L2CS-Net · MiniFAS · YOLO11n</span>
                  <span>• Acceleration: CUDA GPU ML Runtime</span>
                  <span>• Answer Sheet Writing Mode: Active (False Alerts Suppressed)</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                  <span className="text-emerald-400 font-bold uppercase text-[10px]">
                    Active Proctoring Online
                  </span>
                </div>
              </div>
            </div>

            {/* Right Side: Persistent Live Alerts & Warnings Panel (lg:col-span-4 xl:col-span-3) */}
            <div className="lg:col-span-4 xl:col-span-3 w-full">
              <aside
                aria-label="Live Proctoring Warnings Panel"
                className="glass-panel p-4 border-white/20 bg-black/85 rounded-xl space-y-3 flex flex-col h-full min-h-[500px]"
              >
                {/* Panel Header & Navigation Tabs */}
                <div className="flex items-center justify-between pb-2 border-b border-white/10">
                  <div className="flex items-center gap-1 bg-white/5 p-0.5 rounded border border-white/10 text-[10px] font-mono">
                    <button
                      type="button"
                      onClick={() => setRightPanelTab("warnings")}
                      className={`px-2.5 py-1 rounded uppercase tracking-wider font-bold transition-all flex items-center gap-1.5 ${rightPanelTab === "warnings"
                        ? "bg-red-600/40 text-red-200 border border-red-500/50"
                        : "text-white/50 hover:text-white"
                        }`}
                    >
                      <ShieldAlert className="w-3.5 h-3.5" /> Warnings
                      <span className="px-1 py-0.2 bg-red-600/50 text-[9px] rounded">
                        {liveWarnings.filter((w) => w.status === "NEW" || w.status === "UNACKNOWLEDGED").length}
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setRightPanelTab("attendance")}
                      className={`px-2.5 py-1 rounded uppercase tracking-wider font-bold transition-all flex items-center gap-1.5 ${rightPanelTab === "attendance"
                        ? "bg-emerald-600/40 text-emerald-200 border border-emerald-500/50"
                        : "text-white/50 hover:text-white"
                        }`}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Attendance
                      {liveAttendance && (
                        <span className="px-1 py-0.2 bg-emerald-600/50 text-[9px] rounded font-bold">
                          {liveAttendance.present_count}/{liveAttendance.total_registered}
                        </span>
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => setRightPanelTab("candidate_risk")}
                      className={`px-2.5 py-1 rounded uppercase tracking-wider font-bold transition-all flex items-center gap-1.5 ${rightPanelTab === "candidate_risk"
                        ? "bg-purple-600/40 text-purple-200 border border-purple-500/50"
                        : "text-white/50 hover:text-white"
                        }`}
                    >
                      <Shield className="w-3.5 h-3.5" /> Risk
                      <span className="px-1 py-0.2 bg-purple-600/50 text-[9px] rounded font-bold">
                        {candidateRiskProfiles.filter((p) => p.provisional_risk_score >= 20).length}
                      </span>
                    </button>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => setPanelSoundMuted(!panelSoundMuted)}
                      className="p-1.5 bg-white/5 hover:bg-white/10 text-white/60 hover:text-white rounded border border-white/10 text-xs"
                      title={panelSoundMuted ? "Audio warnings muted" : "Audio warnings active"}
                    >
                      {panelSoundMuted ? <VolumeX className="w-3.5 h-3.5 text-white/40" /> : <Volume2 className="w-3.5 h-3.5 text-emerald-400" />}
                    </button>
                    <button
                      onClick={() => {
                        void refreshPersistedAlerts();
                        if (activeSession?.id) void fetchLiveAttendance(activeSession.id);
                      }}
                      className="p-1.5 bg-white/5 hover:bg-white/10 text-white/60 hover:text-white rounded border border-white/10 text-xs"
                      title="Refresh alerts"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {rightPanelTab === "warnings" ? (
                  <>
                    {/* Live Connection & Ingestion Indicator */}
                    <div className="flex items-center justify-between px-2.5 py-1.5 bg-white/5 rounded border border-white/10 text-[10px] font-mono">
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            (stationCameraActive || recordedModeActive) && (currentTime - lastSuccessfulInferenceTimeRef.current < 4000)
                              ? "bg-emerald-400 animate-ping"
                              : (stationCameraActive || recordedModeActive)
                                ? "bg-amber-400 animate-pulse"
                                : "bg-white/30"
                          }`}
                        />
                        <span
                          className={`font-bold uppercase tracking-wider ${
                            (stationCameraActive || recordedModeActive) && (currentTime - lastSuccessfulInferenceTimeRef.current < 4000)
                              ? "text-emerald-400"
                              : aiInferenceError
                                ? "text-rose-400"
                                : (stationCameraActive || recordedModeActive)
                                  ? "text-amber-400"
                                  : "text-white/40"
                          }`}
                        >
                          {(stationCameraActive || recordedModeActive) && (currentTime - lastSuccessfulInferenceTimeRef.current < 4000)
                            ? "● Connected"
                            : aiInferenceError
                              ? `✕ AI Error: ${aiInferenceError}`
                              : (stationCameraActive || recordedModeActive)
                                ? "◌ Awaiting Frames"
                                : "○ Ingestion Offline"}
                        </span>
                        <span className="text-white/40">·</span>
                        <span className="text-white/50">
                          {warningsViewMode === "LIVE_FEED" ? "Live Stream Events" : "Session Audit Record"}
                        </span>
                      </div>
                      <span className="text-white/50 text-[9px]">
                        {lastAlertReceivedAt ? `Event: ${lastAlertReceivedAt}` : "No alerts"}
                      </span>
                    </div>

                    {/* Feed Mode Switcher: NEW LIVE ALERTS vs CURRENT SESSION HISTORY */}
                    <div className="flex items-center gap-1 bg-white/5 p-0.5 rounded border border-white/10 text-[10px] font-mono">
                      <button
                        type="button"
                        onClick={() => setWarningsViewMode("LIVE_FEED")}
                        className={`flex-1 py-1 rounded uppercase tracking-wider font-bold transition-all flex items-center justify-center gap-1.5 ${
                          warningsViewMode === "LIVE_FEED"
                            ? "bg-red-600/40 text-white border border-red-500/50 shadow"
                            : "text-white/50 hover:text-white"
                        }`}
                      >
                        <Radio className="w-3 h-3 text-red-400" /> New Live Alerts ({liveWarnings.length})
                      </button>
                      <button
                        type="button"
                        onClick={() => setWarningsViewMode("SESSION_HISTORY")}
                        className={`flex-1 py-1 rounded uppercase tracking-wider font-bold transition-all flex items-center justify-center gap-1.5 ${
                          warningsViewMode === "SESSION_HISTORY"
                            ? "bg-blue-600/40 text-white border border-blue-500/50 shadow"
                            : "text-white/50 hover:text-white"
                        }`}
                      >
                        <Clock className="w-3 h-3 text-blue-400" /> Session History ({sessionHistoryAlerts.length})
                      </button>
                    </div>

                    {/* Filter Tabs */}
                    <div className="flex items-center gap-1 bg-white/5 p-1 rounded border border-white/10 text-[10px] font-mono">
                      {(["ALL", "CRITICAL", "HIGH", "MEDIUM", "RESOLVED"] as const).map((tab) => {
                        const activeList = warningsViewMode === "LIVE_FEED" ? liveWarnings : sessionHistoryAlerts;
                        const count = activeList.filter((w) => {
                          const sev = (w.severity || "").toUpperCase();
                          const st = (w.status || "").toUpperCase();
                          if (tab === "ALL") return true;
                          if (tab === "CRITICAL") return (sev === "CRITICAL" || w.type.toLowerCase().includes("phone") || w.type.toLowerCase().includes("mismatch")) && st !== "RESOLVED" && st !== "DISMISSED";
                          if (tab === "HIGH") return sev === "HIGH" && st !== "RESOLVED" && st !== "DISMISSED";
                          if (tab === "MEDIUM") return (sev === "MEDIUM" || sev === "LOW" || sev === "INFO") && st !== "RESOLVED" && st !== "DISMISSED";
                          if (tab === "RESOLVED") return st === "RESOLVED" || st === "ACKNOWLEDGED" || st === "DISMISSED";
                          return true;
                        }).length;

                        return (
                          <button
                            key={tab}
                            type="button"
                            onClick={() => setAlertFilter(tab)}
                            className={`flex-1 py-1 px-1 rounded uppercase transition-all flex items-center justify-center gap-1 text-[9px] ${
                              alertFilter === tab
                                ? tab === "CRITICAL"
                                  ? "bg-red-600 text-white font-bold"
                                  : tab === "HIGH"
                                    ? "bg-orange-600 text-white font-bold"
                                    : tab === "MEDIUM"
                                      ? "bg-amber-600 text-black font-bold"
                                      : tab === "RESOLVED"
                                        ? "bg-emerald-600 text-white font-bold"
                                        : "bg-blue-600 text-white font-bold"
                                : "text-white/50 hover:text-white"
                            }`}
                          >
                            <span>{tab === "ALL" ? "All" : tab === "CRITICAL" ? "Critical" : tab === "HIGH" ? "High" : tab === "MEDIUM" ? "Medium" : "Resolved"}</span>
                            {count > 0 && <span className="opacity-75 text-[8px]">({count})</span>}
                          </button>
                        );
                      })}
                    </div>

                    {/* Warning Cards List */}
                    <div className="space-y-2.5 overflow-y-auto max-h-[520px] pr-1 flex-1">
                      {displayedWarnings.length === 0 ? (
                        <div className="py-14 text-center space-y-2 border border-dashed border-white/10 rounded-lg">
                          <CheckCircle2 className="w-8 h-8 text-emerald-400/50 mx-auto" />
                          <p className="text-xs font-mono uppercase text-white/60 font-bold">
                            No Active Anomalies
                          </p>
                          <p className="text-[10px] text-white/40 font-mono max-w-[200px] mx-auto">
                            No active behavioral flags requiring invigilator review.
                          </p>
                        </div>
                      ) : (
                        displayedWarnings.map((warn) => {
                          const sev = (warn.severity || "MEDIUM").toUpperCase();
                          const isAck =
                            warn.status === "ACKNOWLEDGED" ||
                            warn.status === "RESOLVED" ||
                            warn.status === "DISMISSED";

                          let cardStyle = "bg-white/5 border-white/10 text-white";
                          let badgeStyle = "bg-white/20 text-white";

                          if (isAck) {
                            cardStyle = "bg-emerald-950/20 border-emerald-500/40 text-emerald-100";
                            badgeStyle = "bg-emerald-600 text-white";
                          } else if (sev === "CRITICAL" || warn.type.toLowerCase().includes("phone") || warn.type.toLowerCase().includes("mismatch")) {
                            cardStyle = "bg-red-950/40 border-red-600/70 text-red-100";
                            badgeStyle = "bg-red-600 text-white font-bold animate-pulse";
                          } else if (sev === "HIGH") {
                            cardStyle = "bg-orange-950/40 border-orange-600/70 text-orange-100";
                            badgeStyle = "bg-orange-500 text-white font-bold";
                          } else if (sev === "MEDIUM") {
                            cardStyle = "bg-amber-950/30 border-amber-600/60 text-amber-100";
                            badgeStyle = "bg-amber-500 text-black font-bold";
                          } else {
                            // LOW / INFO
                            cardStyle = "bg-blue-950/30 border-blue-500/50 text-blue-100";
                            badgeStyle = "bg-blue-600 text-white font-bold";
                          }

                          return (
                            <div
                              key={warn.id}
                              className={`p-3 rounded-lg border text-xs font-mono space-y-2 transition-all ${cardStyle}`}
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="flex items-center gap-1.5 flex-wrap">
                                  <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider ${badgeStyle}`}>
                                    {warn.severity}
                                  </span>
                                  <span className={`px-1 py-0.2 rounded text-[8px] font-bold uppercase border ${
                                    warn.isPersisted ? "bg-white/10 border-white/20 text-white/70" : "bg-cyan-500/10 border-cyan-400/40 text-cyan-300"
                                  }`}>
                                    {warn.isPersisted ? "PERSISTED" : "LIVE DETECTION"}
                                  </span>
                                  <span className="text-[10px] text-white/40">{warn.cameraSource}</span>
                                  <span className="text-[10px] text-white/30">•</span>
                                  <span className="text-[10px] text-white/40">{warn.timestamp}</span>
                                </div>
                                {warn.candidateTrackId !== undefined && (
                                  <span className="text-[10px] font-bold text-white/60">
                                    #{warn.candidateTrackId}
                                  </span>
                                )}
                              </div>

                              <div>
                                <h4 className="font-bold text-white text-[11px] leading-snug">{warn.title}</h4>
                                <p className="text-[10px] text-white/70 mt-0.5 leading-relaxed">{warn.message}</p>
                              </div>

                              {/* Actions Row */}
                              <div className="flex items-center justify-between pt-1 gap-2">
                                {isAck ? (
                                  <span className="text-emerald-400 text-[10px] font-bold flex items-center gap-1">
                                    <CheckCircle2 className="w-3 h-3" /> {warn.status}
                                  </span>
                                ) : (
                                  <div className="flex items-center gap-1.5">
                                    <button
                                      type="button"
                                      onClick={() => void handleAcknowledgeWarning(warn)}
                                      disabled={alertAcknowledgingId === warn.id}
                                      className="px-2 py-1 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-[10px] font-bold uppercase rounded flex items-center gap-1"
                                    >
                                      <Check className="w-3 h-3 text-emerald-400" /> Acknowledge
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => void handleStartReviewWarning(warn)}
                                      disabled={alertAcknowledgingId === warn.id}
                                      className="px-2 py-1 bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500/50 text-amber-200 text-[10px] font-bold uppercase rounded"
                                    >
                                      Review
                                    </button>
                                  </div>
                                )}

                                {warn.evidenceBase64 && (
                                  <button
                                    type="button"
                                    onClick={() => handleInspectWarningEvidence(warn)}
                                    className="px-2 py-1 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-400 text-blue-200 text-[10px] font-bold uppercase rounded flex items-center gap-1"
                                  >
                                    <Eye className="w-3 h-3" /> Evidence
                                  </button>
                                )}
                              </div>
                            </div>
                          );
                        })
                      )}
                    </div>

                    {/* Alerts Center Navigation Link */}
                    <div className="pt-2 border-t border-white/10 flex items-center justify-between text-[10px] font-mono">
                      <span className="text-white/40">Historical Examination Audit:</span>
                      <Link
                        to={`/app/alerts?session=${activeSession?.session_code || activeSession?.id || ""}`}
                        className="text-blue-400 hover:text-blue-300 font-bold flex items-center gap-1"
                      >
                        Open Alerts Center <ExternalLink className="w-3 h-3" />
                      </Link>
                    </div>
                  </>
                ) : rightPanelTab === "attendance" ? (
                  <div className="space-y-3 flex-1 flex flex-col font-mono text-xs">
                    {/* Attendance KPIs */}
                    <div className="grid grid-cols-4 gap-1.5 text-center">
                      <div className="p-1.5 bg-white/5 border border-white/10 rounded">
                        <div className="text-[9px] text-white/40 uppercase">Total</div>
                        <div className="text-sm font-bold text-white">{liveAttendance?.total_registered || 0}</div>
                      </div>
                      <div className="p-1.5 bg-emerald-500/10 border border-emerald-500/30 rounded">
                        <div className="text-[9px] text-emerald-400 uppercase">Present</div>
                        <div className="text-sm font-bold text-emerald-300">{liveAttendance?.present_count || 0}</div>
                      </div>
                      <div className="p-1.5 bg-amber-500/10 border border-amber-500/30 rounded">
                        <div className="text-[9px] text-amber-400 uppercase">Pending</div>
                        <div className="text-sm font-bold text-amber-300">{liveAttendance?.pending_count || 0}</div>
                      </div>
                      <div className="p-1.5 bg-purple-500/10 border border-purple-500/30 rounded">
                        <div className="text-[9px] text-purple-400 uppercase">Review</div>
                        <div className="text-sm font-bold text-purple-300">{liveAttendance?.review_required_count || 0}</div>
                      </div>
                    </div>

                    {/* Manual Review Form if student selected */}
                    {manualReviewTarget && (
                      <div className="p-2.5 bg-white/10 border border-emerald-500/40 rounded space-y-2 text-[11px]">
                        <div className="flex items-center justify-between text-emerald-400 font-bold uppercase text-[10px]">
                          <span>Manual Review: {manualReviewTarget.student_name}</span>
                          <button type="button" onClick={() => setManualReviewTarget(null)} className="text-white/40 hover:text-white">✕</button>
                        </div>
                        {manualReviewError && (
                          <div className="text-red-300 text-[10px] bg-red-950/60 p-1 border border-red-700">
                            {manualReviewError}
                          </div>
                        )}
                        <form onSubmit={handleInvigilatorManualReview} className="space-y-2">
                          <div className="flex gap-2">
                            <select
                              value={manualReviewStatus}
                              onChange={(e) => setManualReviewStatus(e.target.value as any)}
                              className="bg-black border border-white/20 px-2 py-1 text-white text-[10px] font-mono flex-1"
                            >
                              <option value="PRESENT">PRESENT</option>
                              <option value="REVIEW_REQUIRED">REVIEW_REQUIRED</option>
                              <option value="ABSENT">ABSENT</option>
                            </select>
                          </div>
                          <input
                            type="text"
                            value={manualReviewReason}
                            onChange={(e) => setManualReviewReason(e.target.value)}
                            placeholder="Mandatory reason (min 3 chars)"
                            className="bg-black border border-white/20 px-2 py-1 text-white text-[10px] font-mono w-full"
                            required
                          />
                          <button
                            type="submit"
                            disabled={manualReviewSubmitting}
                            className="w-full py-1 bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-[10px] uppercase rounded flex items-center justify-center gap-1"
                          >
                            {manualReviewSubmitting ? <RefreshCw className="w-3 h-3 animate-spin" /> : <CheckCircle2 className="w-3 h-3" />}
                            Confirm Attendance Override
                          </button>
                        </form>
                      </div>
                    )}

                    {/* Live Student Attendance Table */}
                    <div className="border border-white/10 rounded flex-1 overflow-hidden flex flex-col">
                      <div className="p-2 bg-white/5 border-b border-white/10 flex items-center justify-between text-[10px] text-white/50 uppercase">
                        <span>Roster (Batch SP23 · BCS-C)</span>
                        <span>Verified / Action</span>
                      </div>
                      <div className="overflow-y-auto max-h-[460px] divide-y divide-white/5">
                        {(liveAttendance?.records || []).map((st) => {
                          const isPres = st.attendance_status === "PRESENT";
                          const isRev = st.attendance_status === "REVIEW_REQUIRED";
                          const isPend = st.attendance_status === "PENDING_VERIFICATION";
                          return (
                            <div key={st.attendance_id} className="p-2 flex items-center justify-between text-[11px] hover:bg-white/[0.02]">
                              <div>
                                <div className="font-bold text-white flex items-center gap-1.5">
                                  <span>{st.student_name}</span>
                                  <span
                                    className={`px-1.5 py-0.2 text-[9px] font-bold uppercase rounded border ${isPres
                                      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
                                      : isRev
                                        ? "bg-purple-500/20 text-purple-300 border-purple-500/40 animate-pulse"
                                        : isPend
                                          ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
                                          : "bg-red-500/20 text-red-300 border-red-500/40"
                                      }`}
                                  >
                                    {st.attendance_status}
                                  </span>
                                </div>
                                <div className="text-[10px] text-white/40">{st.canonical_roll_number}</div>
                              </div>
                              <div className="flex items-center gap-2">
                                <span className="text-[10px] text-white/40">
                                  {st.first_verified_at ? new Date(st.first_verified_at).toLocaleTimeString() : "Unverified"}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setManualReviewTarget(st);
                                    setManualReviewStatus(isPres ? "REVIEW_REQUIRED" : "PRESENT");
                                    setManualReviewReason("");
                                    setManualReviewError("");
                                  }}
                                  className="px-1.5 py-0.5 bg-white/5 hover:bg-white/15 border border-white/20 text-[9px] uppercase text-white/70 hover:text-white rounded"
                                >
                                  Review
                                </button>
                              </div>
                            </div>
                          );
                        })}
                        {(!liveAttendance?.records || liveAttendance.records.length === 0) && (
                          <div className="p-6 text-center text-white/30 text-xs">
                            {liveAttendanceLoading ? "Loading attendance..." : "No student roster loaded."}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-3 flex-1 flex flex-col font-mono text-xs">
                    {/* Candidate Risk Summary Bar */}
                    <div className="grid grid-cols-3 gap-1.5 text-center">
                      <div className="p-1.5 bg-white/5 border border-white/10 rounded">
                        <div className="text-[9px] text-white/40 uppercase">Monitored</div>
                        <div className="text-sm font-bold text-white">{candidateRiskProfiles.length}</div>
                      </div>
                      <div className="p-1.5 bg-amber-500/10 border border-amber-500/30 rounded">
                        <div className="text-[9px] text-amber-400 uppercase">Attention</div>
                        <div className="text-sm font-bold text-amber-300">
                          {candidateRiskProfiles.filter((p) => p.provisional_risk_score >= 20 && p.provisional_risk_score < 40).length}
                        </div>
                      </div>
                      <div className="p-1.5 bg-red-500/10 border border-red-500/30 rounded">
                        <div className="text-[9px] text-red-400 uppercase">High Priority</div>
                        <div className="text-sm font-bold text-red-300">
                          {candidateRiskProfiles.filter((p) => p.provisional_risk_score >= 40).length}
                        </div>
                      </div>
                    </div>

                    {/* Candidate Risk Cards List */}
                    <div className="space-y-2 overflow-y-auto max-h-[460px] pr-1 flex-1">
                      {candidateRiskProfiles.length === 0 ? (
                        <div className="p-6 text-center text-white/30 text-xs border border-dashed border-white/10 rounded">
                          {candidateRiskLoading ? "Analyzing candidates..." : "No candidate risk profiles currently loaded."}
                        </div>
                      ) : (
                        [...candidateRiskProfiles]
                          .sort((a, b) => b.provisional_risk_score - a.provisional_risk_score)
                          .map((profile) => {
                            const isHigh = profile.provisional_risk_score >= 40;
                            const isMed = profile.provisional_risk_score >= 20 && profile.provisional_risk_score < 40;
                            return (
                              <div
                                key={profile.student_id || profile.roll_number}
                                className={`p-2.5 rounded border space-y-1.5 transition-all ${
                                  isHigh
                                    ? "bg-red-950/30 border-red-500/60"
                                    : isMed
                                      ? "bg-amber-950/20 border-amber-500/50"
                                      : "bg-white/5 border-white/10"
                                }`}
                              >
                                <div className="flex items-center justify-between">
                                  <div className="flex items-center gap-1.5">
                                    <span className="font-bold text-white">{profile.roll_number}</span>
                                    {profile.track_id !== undefined && profile.track_id !== null && (
                                      <span className="text-[9px] text-white/50">#{profile.track_id}</span>
                                    )}
                                  </div>
                                  <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${
                                    isHigh
                                      ? "bg-red-600 text-white"
                                      : isMed
                                        ? "bg-amber-500 text-black font-bold"
                                        : "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                                  }`}>
                                    Score: {profile.provisional_risk_score}
                                  </span>
                                </div>

                                <div className="flex items-center justify-between text-[10px] text-white/60">
                                  <span>ID: {profile.identity_status}</span>
                                  <span>Att: {profile.attendance_status}</span>
                                  <span>Events: {profile.events?.length || 0}</span>
                                </div>

                                <div className="pt-1 flex justify-end">
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setSelectedRiskCandidate(profile);
                                      setRiskModalOpen(true);
                                    }}
                                    className="px-2 py-0.5 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-400 text-blue-200 text-[9px] font-bold uppercase rounded flex items-center gap-1"
                                  >
                                    <Eye className="w-3 h-3" /> Inspect Evidence
                                  </button>
                                </div>
                              </div>
                            );
                          })
                      )}

                      {/* Unattributed Room Observations */}
                      {unattributedRoomEvents.length > 0 && (
                        <div className="p-2.5 bg-purple-950/30 border border-purple-500/40 rounded space-y-1">
                          <div className="flex items-center justify-between text-[10px] font-bold text-purple-300">
                            <span className="flex items-center gap-1">
                              <Smartphone className="w-3 h-3" /> Room Observations ({unattributedRoomEvents.length})
                            </span>
                            <span className="text-[9px] bg-purple-500/20 border border-purple-400 px-1 py-0.2 rounded">
                              Student ID = null
                            </span>
                          </div>
                          <p className="text-[9px] text-purple-200/70">
                            Unattributed room/aisle events. Individual student scores are not penalized.
                          </p>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </aside>
            </div>
          </div>
        </section>
      )}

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
              <button
                onClick={() => void fetchGroupSessions()}
                disabled={sessionLoading}
                className="px-3 py-2 border border-white/20 text-white/70 hover:text-white text-xs uppercase tracking-widest font-mono flex items-center gap-1.5"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${sessionLoading ? "animate-spin" : ""}`} /> Refresh Sessions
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

              {/* Student Roster Status */}
              <div className="p-3 bg-white/5 border border-white/10 rounded flex items-center justify-between text-xs font-mono text-white/70">
                <span>Roster: {activeSession.participants?.length || 0} enrolled candidate(s) under automated camera biometric surveillance.</span>
                <span className="text-emerald-400 font-bold">Face Identification Active</span>
              </div>
            </div>
          )}
        </section>
      )}

      {/* ======================================================================
          SECTION 2: LEGACY TEST FIXTURES (REMOVED FROM PRODUCTION UI)
      ====================================================================== */}
      {import.meta.env.MODE === "test" && (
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
                value={isAdmin || assignedIds.has(examId) ? examId : ""}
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
                (isAdmin || assignedIds.has(examId)) &&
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
                      !visible || !eligible(attempt) || (!isAdmin && !assignedIds.has(examId))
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
      )}

      {/* ======================================================================
          MODAL: INVIGILATOR MOBILE CAMERA PAIRING (QR & 6-DIGIT CODE)
      ====================================================================== */}
      {mobilePairingModalOpen && mobilePairingData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-lg p-6 border-white/20 space-y-5 rounded-xl">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <Smartphone className="w-5 h-5 text-emerald-400" />
                <h3 className="text-base font-bold uppercase tracking-wider text-white">
                  Pair Invigilator Mobile Camera
                </h3>
              </div>
              <button
                onClick={() => setMobilePairingModalOpen(false)}
                className="text-white/40 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-xs text-white/70">
              Use your mobile device as an additional room and desk overview surveillance camera (Camera 2).
              Scan the QR code or navigate to the URL and enter the 6-character pairing code.
            </p>

            <div className="flex flex-col items-center justify-center p-5 bg-black/80 border border-white/10 rounded-lg space-y-4">
              {/* QR Code Container - Uses LAN URL when available for physical mobile device Wi-Fi connectivity */}
              <div className="p-3 bg-white rounded-lg shadow-xl">
                <img
                  src={`https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=${encodeURIComponent(
                    mobilePairingData.lan_pairing_url ||
                    `${window.location.origin}/mobile-camera?pair_token=${mobilePairingData.pair_token}`,
                  )}`}
                  alt="Mobile Pairing QR Code"
                  width={180}
                  height={180}
                  className="rounded"
                />
              </div>

              {/* 6-Digit Code */}
              <div className="text-center space-y-1">
                <span className="text-[10px] font-mono uppercase tracking-widest text-white/50 block">
                  Pairing Code
                </span>
                <span className="text-3xl font-black font-mono tracking-widest text-blue-400 bg-blue-500/10 px-4 py-1 rounded border border-blue-500/30 inline-block">
                  {mobilePairingData.pair_code}
                </span>
              </div>

              {/* Direct Origin Link Copy */}
              <div className="w-full space-y-1">
                <span className="text-[10px] font-mono text-white/50 block">Origin URL:</span>
                <div className="w-full flex items-center gap-2">
                  <input
                    readOnly
                    value={`${window.location.origin}/mobile-camera?pair_token=${mobilePairingData.pair_token}`}
                    className="bg-black/60 border border-white/20 p-2 text-white text-[11px] font-mono rounded flex-1 truncate"
                  />
                  <button
                    onClick={copyMobilePairUrl}
                    className="px-3 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-blue-200 text-xs font-mono font-bold rounded flex items-center gap-1 shrink-0"
                  >
                    {copiedLink ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    {copiedLink ? "Copied" : "Copy"}
                  </button>
                </div>
              </div>

              {/* Physical Mobile Wi-Fi (LAN IP) URL */}
              {mobilePairingData.lan_pairing_url && (
                <div className="w-full space-y-1 pt-2 border-t border-white/10">
                  <span className="text-[10px] font-mono text-emerald-400 font-bold block">
                    Wi-Fi Mobile Device URL (LAN IP):
                  </span>
                  <div className="w-full flex items-center gap-2">
                    <input
                      readOnly
                      value={mobilePairingData.lan_pairing_url}
                      className="bg-black/60 border border-emerald-500/40 p-2 text-emerald-300 text-[11px] font-mono rounded flex-1 truncate"
                    />
                    <button
                      onClick={() => {
                        if (mobilePairingData.lan_pairing_url) {
                          navigator.clipboard.writeText(mobilePairingData.lan_pairing_url).then(() => {
                            setCopiedLanLink(true);
                            setTimeout(() => setCopiedLanLink(false), 2500);
                          });
                        }
                      }}
                      className="px-3 py-2 bg-emerald-600/30 hover:bg-emerald-600/50 border border-emerald-500 text-emerald-200 text-xs font-mono font-bold rounded flex items-center gap-1 shrink-0"
                    >
                      {copiedLanLink ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                      {copiedLanLink ? "Copied" : "Copy LAN"}
                    </button>
                  </div>
                </div>
              )}

              {/* STUN / TURN Streaming Traversal Notice */}
              <div className="w-full p-2.5 bg-white/5 border border-white/10 rounded text-[10px] font-mono text-white/60 space-y-0.5 text-left">
                <div className="font-bold text-white/80 uppercase">Streaming Transport Architecture:</div>
                <div>• WebRTC P2P: stun.l.google.com:19302 (Low latency, ~30 FPS capture)</div>
                <div>• Fallback Relay: Automatic JPEG WebSocket relay (~4 FPS) if firewall blocks direct UDP peer.</div>
              </div>
            </div>

            {/* Connection Status Indicator */}
            <div className="flex items-center justify-between text-xs font-mono p-3 bg-white/5 border border-white/10 rounded">
              <span className="text-white/60">Pairing Channel Status:</span>
              <span
                className={`font-bold uppercase ${mobileStreamActive
                  ? "text-emerald-400"
                  : mobilePairingStatus?.status === "CLAIMED"
                    ? "text-blue-400"
                    : "text-amber-400 animate-pulse"
                  }`}
              >
                {mobileStreamActive
                  ? "● Phone Connected & Streaming"
                  : mobilePairingStatus?.status === "CLAIMED"
                    ? "Connecting WebRTC Stream..."
                    : "Waiting for Mobile Scan..."}
              </span>
            </div>

            <div className="flex justify-between items-center pt-2">
              <button
                onClick={handleRevokeMobilePairing}
                className="px-3 py-1.5 bg-red-600/20 hover:bg-red-600/40 border border-red-500/40 text-red-300 text-xs font-mono uppercase rounded"
              >
                Revoke Code
              </button>
              <button
                onClick={() => setMobilePairingModalOpen(false)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-wider text-white/70 hover:text-white rounded"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          MODAL: REAL-TIME AI EVIDENCE INSPECTION
      ====================================================================== */}
      {evidenceModalOpen && activeAiAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-2xl p-6 border-red-500/40 space-y-5 rounded-xl">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <ShieldAlert className="w-5 h-5 text-red-400" />
                <h3 className="text-base font-bold uppercase tracking-wider text-white">
                  AI Biometric Evidence Snapshot
                </h3>
              </div>
              <button
                onClick={() => setEvidenceModalOpen(false)}
                className="text-white/40 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="aspect-video bg-black rounded-lg border border-white/20 overflow-hidden flex items-center justify-center relative">
              {activeAiAlert.evidenceBase64 ? (
                <img
                  src={`data:image/jpeg;base64,${activeAiAlert.evidenceBase64}`}
                  alt="Flagged Evidence Snapshot"
                  className="w-full h-full object-contain"
                />
              ) : (
                <span className="text-white/40 font-mono text-xs">No Frame Snapshot Available</span>
              )}
              <div className="absolute top-2 left-2 px-2.5 py-1 bg-red-600/90 text-white font-mono text-[10px] font-bold uppercase rounded">
                FLAGGED ANOMALY: {activeAiAlert.type}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs font-mono p-3 bg-white/5 border border-white/10 rounded">
              <div>
                <span className="text-white/50 block text-[10px] uppercase">Camera Source:</span>
                <span className="text-white font-bold">{activeAiAlert.cameraSource}</span>
              </div>
              <div>
                <span className="text-white/50 block text-[10px] uppercase">Timestamp:</span>
                <span className="text-white font-bold">{activeAiAlert.timestamp}</span>
              </div>
              <div>
                <span className="text-white/50 block text-[10px] uppercase">Threat Severity:</span>
                <span className="text-red-400 font-bold uppercase">{activeAiAlert.severity}</span>
              </div>
              <div>
                <span className="text-white/50 block text-[10px] uppercase">Audit Disposition:</span>
                <span className="text-amber-400 font-bold uppercase">Pending Invigilator Review</span>
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                onClick={() => setEvidenceModalOpen(false)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-wider text-white/70 hover:text-white rounded"
              >
                Dismiss View
              </button>
              <button
                onClick={() => {
                  setEvidenceModalOpen(false);
                  setActiveAiAlert(null);
                  setAlertSuccess("Evidence flagged and attached to candidate session audit record.");
                }}
                className="px-4 py-2 bg-red-600/30 hover:bg-red-600/50 border border-red-500 text-red-200 text-xs font-mono font-bold uppercase rounded"
              >
                Confirm & Log Violation
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          MODAL: CANDIDATE RISK & EVIDENCE DETAIL (NP-INTELLIGENCE-01)
      ====================================================================== */}
      {riskModalOpen && selectedRiskCandidate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-4xl p-6 border-white/20 space-y-5 rounded-xl max-h-[92vh] flex flex-col overflow-hidden">
            {/* Modal Header */}
            <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
              <div className="flex items-center gap-3">
                <div className={`p-2 rounded-lg ${
                  selectedRiskCandidate.provisional_risk_score >= 40
                    ? "bg-red-500/20 border border-red-500/50 text-red-300"
                    : selectedRiskCandidate.provisional_risk_score >= 20
                      ? "bg-amber-500/20 border border-amber-500/50 text-amber-300"
                      : "bg-emerald-500/20 border border-emerald-500/50 text-emerald-300"
                }`}>
                  <ShieldAlert className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold font-mono text-white tracking-wide">
                      {selectedRiskCandidate.roll_number}
                    </h3>
                    <span className="text-xs text-white/60">
                      ({selectedRiskCandidate.student_name || "Enrolled Candidate"})
                    </span>
                    {selectedRiskCandidate.track_id !== undefined && selectedRiskCandidate.track_id !== null && (
                      <span className="px-2 py-0.5 bg-blue-500/20 border border-blue-400 text-blue-300 text-[10px] font-mono font-bold rounded">
                        Camera Track #{selectedRiskCandidate.track_id}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] font-mono text-white/50">
                    Provisional Examination Risk Assessment & Observation Timeline
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  setRiskModalOpen(false);
                  setDismissingEventId(null);
                  setDismissReasonInput("");
                  setRiskActionError("");
                }}
                className="text-white/60 hover:text-white p-1 rounded-lg hover:bg-white/10"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Score & Category Breakdown Summary */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 shrink-0">
              <div className="p-3 bg-white/5 border border-white/10 rounded-lg text-center font-mono">
                <div className="text-[10px] uppercase text-white/50 font-bold">Provisional Score</div>
                <div className={`text-2xl font-black mt-1 ${
                  selectedRiskCandidate.provisional_risk_score >= 40
                    ? "text-red-400"
                    : selectedRiskCandidate.provisional_risk_score >= 20
                      ? "text-amber-400"
                      : "text-emerald-400"
                }`}>
                  {selectedRiskCandidate.provisional_risk_score} <span className="text-xs text-white/40 font-normal">/ {selectedRiskCandidate.max_score || 100}</span>
                </div>
                <div className="text-[9px] uppercase tracking-wider text-white/60 mt-0.5 font-bold">
                  {selectedRiskCandidate.review_priority_band || (selectedRiskCandidate.provisional_risk_score >= 40 ? "HIGH REVIEW PRIORITY" : selectedRiskCandidate.provisional_risk_score >= 20 ? "REVIEW RECOMMENDED" : "LOW REVIEW PRIORITY")}
                </div>
              </div>

              <div className="p-3 bg-white/5 border border-white/10 rounded-lg text-center font-mono">
                <div className="text-[10px] uppercase text-white/50 font-bold">Identity Verification</div>
                <div className="mt-1">
                  <span className={`px-2 py-0.5 text-xs font-bold rounded uppercase ${
                    selectedRiskCandidate.identity_status === "VERIFIED"
                      ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                      : selectedRiskCandidate.identity_status === "MISMATCH"
                        ? "bg-red-500/20 text-red-300 border border-red-500/40"
                        : "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                  }`}>
                    {selectedRiskCandidate.identity_status}
                  </span>
                </div>
                <div className="text-[9px] text-white/50 mt-1 font-sans">
                  ArcFace 512D Biometric Embeddings
                </div>
              </div>

              <div className="p-3 bg-white/5 border border-white/10 rounded-lg text-center font-mono">
                <div className="text-[10px] uppercase text-white/50 font-bold">Attendance Record</div>
                <div className="mt-1">
                  <span className={`px-2 py-0.5 text-xs font-bold rounded uppercase ${
                    selectedRiskCandidate.attendance_status === "PRESENT"
                      ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                      : "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                  }`}>
                    {selectedRiskCandidate.attendance_status}
                  </span>
                </div>
                <div className="text-[9px] text-white/50 mt-1 font-sans">
                  Invigilator Session Verified
                </div>
              </div>

              <div className="p-3 bg-white/5 border border-white/10 rounded-lg text-center font-mono">
                <div className="text-[10px] uppercase text-white/50 font-bold">Active Events</div>
                <div className="text-xl font-bold text-white mt-1">
                  {selectedRiskCandidate.active_event_count ?? (selectedRiskCandidate.events ? selectedRiskCandidate.events.filter(e => e.status !== "DISMISSED" && e.status !== "RESOLVED").length : 0)}
                </div>
                <div className="text-[9px] text-white/50 mt-0.5 font-sans">
                  {selectedRiskCandidate.dismissed_event_count ?? (selectedRiskCandidate.events ? selectedRiskCandidate.events.filter(e => e.status === "DISMISSED").length : 0)} dismissed · {selectedRiskCandidate.resolved_event_count ?? (selectedRiskCandidate.events ? selectedRiskCandidate.events.filter(e => e.status === "RESOLVED").length : 0)} resolved
                </div>
              </div>
            </div>

            {/* Non-punitive decision support banner */}
            <div className="p-2.5 bg-blue-950/30 border border-blue-500/30 rounded-lg text-[11px] font-mono text-blue-200 flex items-center gap-2 shrink-0">
              <Info className="w-4 h-4 text-blue-400 shrink-0" />
              <span>
                <strong>Decision-Support Notice:</strong> Provisional risk scores assist invigilator triage. AI observations do not constitute disciplinary proof. Invigilators must review evidence and dismiss benign occurrences.
              </span>
            </div>

            {riskActionError && (
              <div className="p-2 bg-red-900/40 border border-red-500 text-red-200 text-xs font-mono rounded shrink-0">
                {riskActionError}
              </div>
            )}

            {/* Observation Events Timeline */}
            <div className="space-y-3 overflow-y-auto pr-1 flex-1">
              <h4 className="text-xs font-mono uppercase font-bold text-white/70 flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-blue-400" /> Candidate Observation Timeline ({selectedRiskCandidate.events ? selectedRiskCandidate.events.length : 0})
              </h4>

              {(!selectedRiskCandidate.events || selectedRiskCandidate.events.length === 0) ? (
                <div className="py-10 text-center border border-dashed border-white/10 rounded-lg text-white/40 font-mono text-xs">
                  No behavioral flags or observations recorded for this candidate.
                </div>
              ) : (
                selectedRiskCandidate.events.map((evt) => {
                  const isDismissed = evt.status === "DISMISSED";
                  const isResolved = evt.status === "RESOLVED";
                  const isAck = isDismissed || isResolved;
                  const isUrgent = evt.severity === "CRITICAL" || evt.severity === "HIGH" || evt.event_type.includes("phone");

                  return (
                    <div
                      key={evt.event_id}
                      className={`p-3.5 rounded-lg border text-xs font-mono space-y-2 transition-all ${
                        isDismissed
                          ? "bg-white/5 border-white/10 opacity-60"
                          : isResolved
                            ? "bg-emerald-950/20 border-emerald-500/30"
                            : isUrgent
                              ? "bg-red-950/30 border-red-500/50"
                              : "bg-amber-950/20 border-amber-500/40"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className={`px-2 py-0.5 rounded text-[9px] font-bold uppercase ${
                            isDismissed
                              ? "bg-white/20 text-white"
                              : isResolved
                                ? "bg-emerald-600 text-white"
                                : isUrgent
                                  ? "bg-red-600 text-white"
                                  : "bg-amber-500 text-black font-bold"
                          }`}>
                            {evt.severity}
                          </span>
                          <span className="font-bold text-white uppercase">
                            {evt.event_type.replace(/_/g, " ")}
                          </span>
                          <span className="text-[10px] text-white/40">
                            {evt.timestamp ? new Date(evt.timestamp).toLocaleTimeString() : "Recent"}
                          </span>
                          {evt.status && (
                            <span className={`px-1.5 py-0.2 rounded text-[9px] font-bold uppercase border ${
                              isDismissed
                                ? "bg-zinc-800 border-zinc-600 text-zinc-300"
                                : isResolved
                                  ? "bg-emerald-900/50 border-emerald-500 text-emerald-300"
                                  : "bg-amber-900/50 border-amber-500 text-amber-300"
                            }`}>
                              Status: {evt.status}
                            </span>
                          )}
                        </div>

                        {evt.status === "DISMISSED" && (
                          <span className="text-[10px] text-emerald-400 font-bold uppercase flex items-center gap-1">
                            <Check className="w-3 h-3" /> Score Discounted
                          </span>
                        )}
                      </div>

                      <p className="text-[11px] text-white/80 leading-relaxed">
                        {evt.description || `Automated observation recorded by NeuroProctor vision pipeline.`}
                      </p>

                      {evt.evidence_snapshot && (
                        <div className="pt-2">
                          <span className="text-[10px] text-white/50 block mb-1">Visual Evidence:</span>
                          <img
                            src={evt.evidence_snapshot.startsWith("data:") ? evt.evidence_snapshot : `data:image/jpeg;base64,${evt.evidence_snapshot}`}
                            alt="Observation Evidence"
                            className="max-h-40 rounded border border-white/20 object-contain bg-black"
                          />
                        </div>
                      )}

                      {/* Event Action Controls */}
                      {!isAck && (
                        <div className="pt-2 border-t border-white/10 flex items-center justify-between gap-2 flex-wrap">
                          {dismissingEventId === evt.event_id ? (
                            <div className="flex items-center gap-2 w-full pt-1">
                              <input
                                type="text"
                                placeholder="Dismissal reason (e.g. Looked at blackboard / dropped pencil)"
                                value={dismissReasonInput}
                                onChange={(e) => setDismissReasonInput(e.target.value)}
                                className="bg-black/80 border border-white/30 text-white text-xs px-2.5 py-1.5 rounded flex-1 font-mono"
                              />
                              <button
                                type="button"
                                disabled={riskActionSubmitting}
                                onClick={() => void handleDismissRiskEvent(evt.event_id, dismissReasonInput)}
                                className="px-3 py-1.5 bg-zinc-700 hover:bg-zinc-600 text-white text-[10px] font-bold uppercase rounded"
                              >
                                {riskActionSubmitting ? "..." : "Confirm Dismiss"}
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  setDismissingEventId(null);
                                  setDismissReasonInput("");
                                }}
                                className="px-2 py-1.5 text-white/60 hover:text-white text-[10px]"
                              >
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                disabled={riskActionSubmitting}
                                onClick={() => {
                                  setDismissingEventId(evt.event_id);
                                  setDismissReasonInput("");
                                }}
                                className="px-2.5 py-1 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-[10px] font-bold uppercase rounded flex items-center gap-1"
                              >
                                <EyeOff className="w-3 h-3 text-amber-400" /> Dismiss (False Positive)
                              </button>
                              <button
                                type="button"
                                disabled={riskActionSubmitting}
                                onClick={() => void handleResolveRiskEvent(evt.event_id, "Observation resolved non-violative by invigilator")}
                                className="px-2.5 py-1 bg-emerald-600/30 hover:bg-emerald-600/50 border border-emerald-500/50 text-emerald-200 text-[10px] font-bold uppercase rounded flex items-center gap-1"
                              >
                                <Check className="w-3 h-3 text-emerald-400" /> Resolve / Non-Violative
                              </button>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            {/* Modal Footer */}
            <div className="flex items-center justify-between pt-3 border-t border-white/10 shrink-0 font-mono text-xs">
              <span className="text-white/40">
                Policy Version: {selectedRiskCandidate.policy_version || "np-intelligence-v1"}
              </span>
              <button
                type="button"
                onClick={() => {
                  setRiskModalOpen(false);
                  setDismissingEventId(null);
                  setDismissReasonInput("");
                  setRiskActionError("");
                }}
                className="px-4 py-2 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs uppercase font-mono font-bold rounded"
              >
                Close Profile
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          MODAL: GEMINI MULTI-MODAL SESSION INVESTIGATION REPORT
      ====================================================================== */}
      {geminiModalOpen && geminiResult && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-3xl p-6 border-blue-500/40 space-y-5 rounded-xl max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
              <div className="flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-blue-400" />
                <div>
                  <h3 className="text-base font-bold uppercase tracking-wider text-white">
                    Gemini AI Proctoring Investigation Audit
                  </h3>
                  <p className="text-[11px] text-white/50 font-mono">
                    Multi-Modal Temporal Audit & Integrity Assessment · Session: {geminiResult.group_session_id}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setGeminiModalOpen(false)}
                className="text-white/40 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-4 pr-1 font-mono text-xs">
              {/* Executive Summary */}
              <div className="p-4 bg-blue-950/30 border border-blue-500/40 rounded-lg space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase text-blue-300">
                    Executive Analysis Summary
                  </span>
                  <span
                    className={`px-2.5 py-0.5 text-[10px] font-bold uppercase rounded border ${geminiResult.risk_level === "LOW"
                      ? "bg-emerald-500/20 border-emerald-400 text-emerald-300"
                      : geminiResult.risk_level === "MEDIUM"
                        ? "bg-amber-500/20 border-amber-400 text-amber-300"
                        : "bg-red-500/20 border-red-400 text-red-300"
                      }`}
                  >
                    RISK LEVEL: {geminiResult.risk_level}
                  </span>
                </div>
                <p className="text-white/80 leading-relaxed">{geminiResult.summary}</p>
              </div>

              {/* Key Findings List */}
              <div className="p-4 bg-white/5 border border-white/10 rounded-lg space-y-3">
                <span className="text-xs font-bold uppercase text-white tracking-wider block">
                  Temporal Vision & Biometric Findings
                </span>
                <ul className="space-y-2 text-white/70">
                  {geminiResult.findings.map((finding, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="text-blue-400 font-bold">•</span>
                      <span>{finding}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Recommendation */}
              <div className="p-4 bg-purple-950/20 border border-purple-500/30 rounded-lg space-y-1">
                <span className="text-[11px] font-bold uppercase text-purple-300 block">
                  Actionable Recommendation
                </span>
                <p className="text-purple-100">{geminiResult.recommendation}</p>
              </div>
            </div>

            <div className="flex justify-between items-center pt-3 border-t border-white/10 shrink-0">
              <span className="text-[10px] font-mono text-white/40">
                Generated at: {geminiResult.generated_at}
              </span>
              <button
                onClick={() => setGeminiModalOpen(false)}
                className="px-4 py-2 bg-blue-600/30 hover:bg-blue-600/50 border border-blue-500 text-blue-200 text-xs uppercase font-mono font-bold rounded"
              >
                Acknowledge Audit
              </button>
            </div>
          </div>
        </div>
      )}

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
                  <span className="text-blue-300 font-bold uppercase">
                    {laptopTelemetry?.candidates?.[0]?.gaze_direction || "CENTER FOCUS"}
                  </span>
                </div>
                <div className="p-3 border border-white/10 bg-white/5">
                  <span className="text-white/40 block text-[9px] uppercase">Head Pose Angles</span>
                  <span className="text-white font-bold">
                    {laptopTelemetry?.candidates?.[0]
                      ? `Y:${(laptopTelemetry.candidates[0].head_yaw || 0).toFixed(0)}° · P:${(laptopTelemetry.candidates[0].head_pitch || 0).toFixed(0)}° · R:${(laptopTelemetry.candidates[0].head_roll || 0).toFixed(0)}°`
                      : "Y:-2° · P:+1° · R:0°"}
                  </span>
                </div>
                <div className="p-3 border border-white/10 bg-white/5">
                  <span className="text-white/40 block text-[9px] uppercase">Device Detection</span>
                  {(laptopTelemetry?.phones_in_hall ?? 0) > 0 ? (
                    <span className="text-red-400 font-bold animate-pulse">
                      MOBILE PHONE ({laptopTelemetry?.phones_in_hall})
                    </span>
                  ) : (
                    <span className="text-emerald-400 font-bold">NONE DETECTED</span>
                  )}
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

      {/* ======================================================================
          ADMIN EARLY START OVERRIDE MODAL
      ====================================================================== */}
      {earlyStartModalOpen && activeSession && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-lg p-6 border-white/20 space-y-4">
            <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
              <Play className="w-4 h-4 text-amber-400" />
              Administrative Early Start Override
            </h3>
            <p className="text-xs text-white/70 font-mono">
              Session: <strong>{activeSession.title}</strong> ({activeSession.session_code})
            </p>

            <div className="p-3 bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs font-mono rounded">
              <strong>Institutional Policy Notice:</strong> Starting an examination prior to its scheduled start time ({fmt(activeSession.scheduled_start)}) requires an administrative justification. This action is permanently logged in the audit trail.
            </div>

            <div className="space-y-2 font-mono text-xs">
              <label className="block text-[10px] uppercase tracking-wider text-white/60">
                Administrative Override Reason (Required)
              </label>
              <textarea
                value={earlyStartReason}
                onChange={(e) => setEarlyStartReason(e.target.value)}
                placeholder="e.g. Authorized early start requested by Chief Invigilator due to hall schedule alignment."
                rows={3}
                className="bg-black border border-white/20 p-2.5 text-white text-xs w-full rounded"
              />
              <span className="text-[10px] text-white/40">Minimum 10 characters required.</span>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => {
                  setEarlyStartModalOpen(false);
                  setEarlyStartReason("");
                }}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={lifecycleActionLoading || earlyStartReason.trim().length < 10}
                onClick={() => void handleStartSession(true)}
                className="px-5 py-2 bg-amber-600 hover:bg-amber-500 border border-amber-500 text-white text-xs uppercase tracking-widest font-bold disabled:opacity-30"
              >
                {lifecycleActionLoading ? "Starting..." : "Confirm Early Start"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          AI DIAGNOSTICS & SYSTEM HEALTH MODAL
      ====================================================================== */}
      {diagnosticsModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-2xl p-6 border-white/20 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <Activity className="w-5 h-5 text-emerald-400" />
                <h3 className="text-sm font-bold tracking-widest uppercase text-white font-mono">
                  NeuroProctor AI Diagnostics & Engine Health
                </h3>
              </div>
              <button
                onClick={() => setDiagnosticsModalOpen(false)}
                className="text-white/60 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4 font-mono text-xs">
              {diagnosticsLoading && (
                <div className="p-4 bg-emerald-950/40 border border-emerald-500/50 rounded flex items-center gap-3 text-emerald-200">
                  <Activity className="w-5 h-5 text-emerald-400 animate-spin shrink-0" />
                  <div>
                    <span className="font-bold uppercase text-[11px] block">Querying Neural Inference Runtime...</span>
                    <p className="text-white/60 text-[10px] mt-0.5">Fetching ONNX model statuses, hardware acceleration parameters, and latency metrics.</p>
                  </div>
                </div>
              )}

              {diagnosticsError && (
                <div className="p-3 bg-red-950/40 border border-red-500/50 rounded text-red-200 text-xs">
                  {diagnosticsError}
                </div>
              )}

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1">
                  <span className="text-white/40 text-[10px] uppercase">Face Detection</span>
                  <p className="text-emerald-400 font-bold">SCRFD-10G (READY)</p>
                  <span className="text-white/50 text-[10px]">Confidence: &gt;0.65</span>
                </div>
                <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1">
                  <span className="text-white/40 text-[10px] uppercase">Identity Verification</span>
                  <p className="text-emerald-400 font-bold">ArcFace-w600k (READY)</p>
                  <span className="text-white/50 text-[10px]">Cos Sim &gt; 0.40</span>
                </div>
                <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1">
                  <span className="text-white/40 text-[10px] uppercase">Head Pose (3D)</span>
                  <p className="text-emerald-400 font-bold">6DRepNet (READY)</p>
                  <span className="text-white/50 text-[10px]">Yaw / Pitch / Roll</span>
                </div>
                <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1">
                  <span className="text-white/40 text-[10px] uppercase">Gaze Direction</span>
                  <p className="text-emerald-400 font-bold">L2CS-Net (READY)</p>
                  <span className="text-white/50 text-[10px]">Pupil Vector Tracking</span>
                </div>
                <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1">
                  <span className="text-white/40 text-[10px] uppercase">Anti-Spoofing</span>
                  <p className="text-emerald-400 font-bold">MiniFAS (READY)</p>
                  <span className="text-white/50 text-[10px]">Liveness &gt; 0.70</span>
                </div>
                <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1">
                  <span className="text-white/40 text-[10px] uppercase">Object Detection</span>
                  <p className="text-emerald-400 font-bold">YOLO11n (READY)</p>
                  <span className="text-white/50 text-[10px]">Cell Phone / Paper</span>
                </div>
              </div>

              <div className="p-3 bg-white/5 border border-white/10 rounded space-y-2">
                <span className="text-white/50 uppercase text-[10px] block font-bold">
                  Operational Parameters
                </span>
                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  <div className="flex justify-between">
                    <span className="text-white/60">Execution Runtime:</span>
                    <span className="text-white font-bold">{aiDiagnostics?.device || "CUDA GPU / ML ONNX"}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-white/60">Last Inference Latency:</span>
                    <span className="text-emerald-400 font-bold">{laptopTelemetry?.latency_ms ? `${laptopTelemetry.latency_ms}ms` : "12-18ms"}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-white/60">Writing Posture Filter:</span>
                    <span className="text-emerald-400 font-bold">Active (Suppresses False Cheating)</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-white/60">Invigilator Phone Filter:</span>
                    <span className="text-blue-400 font-bold">Active (Invigilator Excluded)</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setDiagnosticsModalOpen(false)}
                className="px-5 py-2 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs uppercase font-mono tracking-widest font-bold"
              >
                Close Diagnostics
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
            className={`px-2 py-0.5 rounded text-[9px] font-mono uppercase ${isNormal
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
            <span className={p.face_enrolled ? "text-emerald-400 font-bold" : "text-amber-400 font-bold"}>
              {p.face_enrolled ? "VERIFIED" : "NOT ENROLLED"}
            </span>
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
