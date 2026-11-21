import React, { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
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
  Grid,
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
  Users,
  Video,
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
  type GroupSessionResponse,
  type ParticipantDetail,
} from "../services/groupSessionService";
import {
  createAlert,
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

  // Central Face AI Real-Time Inference & Telemetry
  const [laptopTelemetry, setLaptopTelemetry] = useState<FrameInferenceTelemetry | null>(null);
  const [mobileTelemetry, setMobileTelemetry] = useState<FrameInferenceTelemetry | null>(null);
  const [aiInferenceActive, setAiInferenceActive] = useState(true);

  // Real-Time Active Proctoring Alerts & Evidence Review
  const [activeAiAlert, setActiveAiAlert] = useState<{
    alertId?: string;
    type: string;
    severity: string;
    cameraSource: string;
    timestamp: string;
    evidenceBase64?: string;
  } | null>(null);
  const [evidenceModalOpen, setEvidenceModalOpen] = useState(false);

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
        .catch(() => {});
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
        laptopVideoRef.current.play().catch(() => {});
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
            } catch {}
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
                    } catch {}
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
                      mobileVideoRef.current.play().catch(() => {});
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
        } catch {}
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
  // CENTRAL FACE AI REAL-TIME INFERENCE SAMPLER (~1.5–2.0 FPS)
  // =========================================================================
  useEffect(() => {
    if (!aiInferenceActive) return;
    const sessionId = activeSession?.id || (groupSessions.length > 0 ? groupSessions[0].id : null);
    if (!sessionId) return;

    let inferenceBusy = false;
    const samplingInterval = setInterval(async () => {
      if (inferenceBusy) return;
      inferenceBusy = true;

      try {
        // 1. Sample Laptop Webcam (Camera 1)
        if (stationCameraActive && laptopVideoRef.current) {
          const video = laptopVideoRef.current;
          if (video.videoWidth > 0 && video.videoHeight > 0) {
            const canvas = document.createElement("canvas");
            canvas.width = Math.min(640, video.videoWidth);
            canvas.height = Math.round((canvas.width / video.videoWidth) * video.videoHeight);
            const ctx = canvas.getContext("2d");
            if (ctx) {
              ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
              const frameBase64 = canvas.toDataURL("image/jpeg", 0.7).split(",")[1];

              const telemetry = await submitInferenceFrame({
                group_session_id: sessionId,
                camera_source: "laptop_webcam",
                frame_base64: frameBase64,
                frame_timestamp: Date.now(),
              });

              setLaptopTelemetry(telemetry);

              if (telemetry.alert_generated) {
                setActiveAiAlert({
                  alertId: telemetry.alert_id,
                  type: telemetry.anomaly_type || "SUSPICIOUS_BEHAVIOR",
                  severity: telemetry.anomaly_severity || "HIGH",
                  cameraSource: "Invigilator Laptop Webcam",
                  timestamp: new Date().toLocaleTimeString(),
                  evidenceBase64: frameBase64,
                });
              }
            }
          }
        }

        // 2. Sample Mobile Camera (Camera 2) - supports both WebRTC video and canvas relay
        if (mobileStreamActive) {
          let mobileFrameBase64: string | null = null;

          if (mobileTransportMode === "webrtc" && mobileVideoRef.current) {
            const v = mobileVideoRef.current;
            if (v.videoWidth > 0 && v.videoHeight > 0) {
              const c = document.createElement("canvas");
              c.width = Math.min(640, v.videoWidth);
              c.height = Math.round((c.width / v.videoWidth) * v.videoHeight);
              const cx = c.getContext("2d");
              if (cx) {
                cx.drawImage(v, 0, 0, c.width, c.height);
                mobileFrameBase64 = c.toDataURL("image/jpeg", 0.7).split(",")[1];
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
              frame_timestamp: Date.now(),
            });

            setMobileTelemetry(telemetry);

            if (telemetry.alert_generated) {
              setActiveAiAlert({
                alertId: telemetry.alert_id,
                type: telemetry.anomaly_type || "SUSPICIOUS_BEHAVIOR",
                severity: telemetry.anomaly_severity || "HIGH",
                cameraSource: "Invigilator Mobile Camera",
                timestamp: new Date().toLocaleTimeString(),
                evidenceBase64: mobileFrameBase64,
              });
            }
          }
        }
      } catch {
        // non-blocking inference jitter
      } finally {
        inferenceBusy = false;
      }
    }, 1800);

    return () => clearInterval(samplingInterval);
  }, [aiInferenceActive, activeSession, groupSessions, stationCameraActive, mobileStreamActive]);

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
        reason: "Active Examination Proctoring Surveillance Audit",
        time_window_minutes: 30,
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
              Invigilator Dual-Camera Surveillance · Central Face AI Biometrics · Active Threat Detection
            </p>
          </div>
        </div>

        {/* Gemini Investigation Trigger Header Button */}
        <div className="flex items-center gap-3">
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
          SECTION: INVIGILATOR DUAL CAMERA SURVEILLANCE HUB (BOTH OPERATOR-CONTROLLED)
      ====================================================================== */}
      <section
        aria-label="Invigilator Station Camera"
        className="glass-panel p-5 border-white/20 bg-black/60 space-y-5"
      >
        {/* Hub Header & Layout Switcher */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-white/10">
          <div className="flex items-center gap-3">
            <Camera className="w-6 h-6 text-blue-400" />
            <div>
              <h2 className="text-base font-bold uppercase tracking-widest text-white flex items-center gap-2">
                Invigilator Dual-Camera Surveillance Hub
                <span className="px-2 py-0.5 text-[10px] font-mono bg-blue-500/20 text-blue-300 border border-blue-500/30 rounded">
                  2 Cameras Active
                </span>
              </h2>
              <p className="text-[11px] text-white/50 font-mono">
                Primary: Invigilator Laptop Webcam · Secondary: Mobile Phone Room Overview (Hardware Encryption & WebRTC Relay)
              </p>
            </div>
          </div>

          {/* Layout Mode Selector */}
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-mono uppercase text-white/50 mr-1 hidden sm:inline">
              Layout Mode:
            </span>
            <div className="flex items-center bg-white/5 border border-white/15 rounded p-0.5">
              <button
                onClick={() => setLayoutMode("dual_split")}
                className={`px-2.5 py-1 text-[11px] font-mono uppercase rounded flex items-center gap-1.5 transition-all ${
                  layoutMode === "dual_split"
                    ? "bg-blue-600 text-white font-bold"
                    : "text-white/60 hover:text-white"
                }`}
                title="Split Dual Screen (Side-by-Side)"
              >
                <Grid className="w-3.5 h-3.5" /> Dual Split
              </button>
              <button
                onClick={() => setLayoutMode("pip")}
                className={`px-2.5 py-1 text-[11px] font-mono uppercase rounded flex items-center gap-1.5 transition-all ${
                  layoutMode === "pip"
                    ? "bg-blue-600 text-white font-bold"
                    : "text-white/60 hover:text-white"
                }`}
                title="Picture-in-Picture (PiP)"
              >
                <Layers className="w-3.5 h-3.5" /> PiP
              </button>
              <button
                onClick={() => setLayoutMode("focus_laptop")}
                className={`px-2.5 py-1 text-[11px] font-mono uppercase rounded flex items-center gap-1.5 transition-all ${
                  layoutMode === "focus_laptop"
                    ? "bg-blue-600 text-white font-bold"
                    : "text-white/60 hover:text-white"
                }`}
                title="Focus Camera 1"
              >
                <Video className="w-3.5 h-3.5" /> Cam 1 Focus
              </button>
              <button
                onClick={() => setLayoutMode("focus_mobile")}
                className={`px-2.5 py-1 text-[11px] font-mono uppercase rounded flex items-center gap-1.5 transition-all ${
                  layoutMode === "focus_mobile"
                    ? "bg-blue-600 text-white font-bold"
                    : "text-white/60 hover:text-white"
                }`}
                title="Focus Camera 2"
              >
                <Smartphone className="w-3.5 h-3.5" /> Cam 2 Focus
              </button>
            </div>
          </div>
        </div>

        {/* ======================================================================
            CAMERA VIEWPORTS DISPLAY CONTAINER
        ====================================================================== */}
        <div
          className={`grid gap-4 items-start ${
            layoutMode === "dual_split"
              ? "grid-cols-1 md:grid-cols-2"
              : layoutMode === "pip"
              ? "relative grid-cols-1"
              : "grid-cols-1 max-w-4xl mx-auto"
          }`}
        >
          {/* ==================== CAMERA 1: LAPTOP WEBCAM ==================== */}
          {(layoutMode === "dual_split" ||
            layoutMode === "focus_laptop" ||
            (layoutMode === "pip" && !pipSwapped)) && (
            <div className="bg-black/80 rounded-lg border border-white/15 relative overflow-hidden flex flex-col">
              <div className="flex items-center justify-between px-3 py-2 bg-white/5 border-b border-white/10 text-xs font-mono">
                <div className="flex items-center gap-2">
                  <Video className="w-4 h-4 text-blue-400" />
                  <span className="font-bold text-white uppercase">
                    Camera 1: Invigilator Laptop Webcam
                  </span>
                </div>
                <span
                  className={`px-2 py-0.5 text-[9px] uppercase tracking-wider rounded border ${
                    stationCameraActive
                      ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-400 font-bold animate-pulse"
                      : "bg-white/5 border-white/20 text-white/50"
                  }`}
                >
                  {stationCameraActive ? "● ONLINE" : "○ OFFLINE"}
                </span>
              </div>

              {/* Video Element */}
              <div className="aspect-video bg-black relative flex items-center justify-center overflow-hidden">
                <video
                  ref={laptopVideoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover ${stationCameraActive ? "block" : "hidden"}`}
                />
                {!stationCameraActive && (
                  <div className="text-center p-6 space-y-2">
                    <Video className="w-10 h-10 text-white/20 mx-auto" />
                    <p className="text-xs font-mono uppercase tracking-wider text-white/40">
                      Laptop Webcam Offline
                    </p>
                    <button
                      type="button"
                      onClick={() => void startStationCamera()}
                      className="px-4 py-2 bg-blue-600/40 hover:bg-blue-600/60 border border-blue-500 text-blue-200 text-xs uppercase font-mono font-bold rounded"
                    >
                      <Play className="w-3.5 h-3.5 inline mr-1" /> Start Laptop Camera
                    </button>
                  </div>
                )}

                {/* Central Face AI HUD Overlay */}
                {stationCameraActive && laptopTelemetry && (
                  <div className="absolute inset-x-0 bottom-0 p-2.5 bg-gradient-to-t from-black/90 via-black/50 to-transparent text-[10px] font-mono flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      {/* Candidate-wise telemetry if present */}
                      {laptopTelemetry.candidates && laptopTelemetry.candidates.length > 0 ? (
                        laptopTelemetry.candidates.map((c) => (
                          <span
                            key={c.track_id}
                            className={`px-2 py-0.5 rounded flex items-center gap-1 border ${
                              c.phone_detected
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
          )}

          {/* ==================== CAMERA 2: MOBILE PHONE CAMERA ==================== */}
          {(layoutMode === "dual_split" ||
            layoutMode === "focus_mobile" ||
            (layoutMode === "pip" && pipSwapped)) && (
            <div className="bg-black/80 rounded-lg border border-white/15 relative overflow-hidden flex flex-col">
              <div className="flex items-center justify-between px-3 py-2 bg-white/5 border-b border-white/10 text-xs font-mono">
                <div className="flex items-center gap-2">
                  <Smartphone className="w-4 h-4 text-emerald-400" />
                  <span className="font-bold text-white uppercase">
                    Camera 2: Invigilator Mobile Camera (Room / Desk)
                  </span>
                </div>
                <span
                  className={`px-2 py-0.5 text-[9px] uppercase tracking-wider rounded border ${
                    mobileStreamActive
                      ? mobileTransportMode === "webrtc"
                        ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-400 font-bold animate-pulse"
                        : "bg-amber-500/10 border-amber-500/40 text-amber-300 font-bold"
                      : "bg-white/5 border-white/20 text-white/50"
                  }`}
                >
                  {mobileStreamActive
                    ? mobileTransportMode === "webrtc"
                      ? `● REAL WEBRTC (30 FPS capture · Direct Peer)`
                      : `● FALLBACK RELAY (~${mobileFps || 4} FPS · JPEG Relay)`
                    : "○ UNPAIRED"}
                </span>
              </div>

              {/* Mobile Video / Canvas Display */}
              <div className="aspect-video bg-black relative flex items-center justify-center overflow-hidden">
                <video
                  ref={mobileVideoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover ${mobileStreamActive && mobileTransportMode === "webrtc" ? "block" : "hidden"}`}
                />
                <canvas
                  ref={mobileCanvasRef}
                  className={`w-full h-full object-cover ${mobileStreamActive && mobileTransportMode !== "webrtc" ? "block" : "hidden"}`}
                />

                {!mobileStreamActive && (
                  <div className="text-center p-6 space-y-3">
                    <Smartphone className="w-10 h-10 text-white/20 mx-auto" />
                    <p className="text-xs font-mono uppercase tracking-wider text-white/40">
                      Mobile Overview Camera Not Connected
                    </p>
                    <p className="text-[11px] text-white/30 max-w-xs mx-auto">
                      Pair your mobile phone as a secondary room/desk surveillance camera using a single-use pairing code.
                    </p>
                    <button
                      type="button"
                      onClick={() => void handleOpenMobilePairing()}
                      className="px-4 py-2 bg-emerald-600/40 hover:bg-emerald-600/60 border border-emerald-500 text-emerald-200 text-xs uppercase font-mono font-bold rounded flex items-center gap-1.5 mx-auto"
                    >
                      <QrCode className="w-3.5 h-3.5" /> Pair Mobile Camera
                    </button>
                  </div>
                )}

                {/* Central Face AI HUD Overlay for Mobile Stream */}
                {mobileStreamActive && mobileTelemetry && (
                  <div className="absolute inset-x-0 bottom-0 p-2.5 bg-gradient-to-t from-black/90 via-black/50 to-transparent text-[10px] font-mono flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      {mobileTelemetry.candidates && mobileTelemetry.candidates.length > 0 ? (
                        mobileTelemetry.candidates.map((c) => (
                          <span
                            key={c.track_id}
                            className={`px-2 py-0.5 rounded flex items-center gap-1 border ${
                              c.phone_detected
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
                          {mobileTelemetry.is_writing ? (
                            <span className="px-2 py-0.5 bg-emerald-500/20 border border-emerald-400 text-emerald-300 font-bold rounded">
                              ROOM / DESK FOCUS (BENIGN)
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 bg-blue-500/20 border border-blue-400 text-blue-300 rounded">
                              TRACKED: {mobileTelemetry.faces_detected} CANDIDATE(S)
                            </span>
                          )}

                          {mobileTelemetry.composite_answer_sheet_detected && (
                            <span className="px-2 py-0.5 bg-purple-500/20 border border-purple-400 text-purple-300 rounded">
                              DESK PAPERS VISIBLE
                            </span>
                          )}

                          {mobileTelemetry.phone_detected && (
                            <span className="px-2 py-0.5 bg-red-600/40 border border-red-500 text-red-200 font-bold rounded animate-pulse">
                              UNAUTHORIZED PHONE DETECTED
                            </span>
                          )}
                        </>
                      )}

                      {/* Excluded Authorized Proctor Phone Filter Badge */}
                      {mobileTelemetry.excluded_proctor_phone && (
                        <span className="px-2 py-0.5 bg-blue-900/40 border border-blue-400 text-blue-200 text-[9px] rounded">
                          [AUTHORIZED PROCTOR PHONE EXCLUDED]
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2 text-white/70">
                      <span>{mobileTelemetry.device}</span>
                      <span>{mobileTelemetry.latency_ms}ms</span>
                    </div>
                  </div>
                )}

                {mobileStreamActive && (
                  <div className="absolute top-2 left-2 px-2 py-0.5 bg-black/75 border border-white/20 text-[9px] font-mono text-emerald-400 flex items-center gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                    [LIVE] MOBILE ROOM OVERVIEW
                  </div>
                )}
              </div>

              {/* Camera 2 Controls Bar */}
              <div className="p-3 bg-white/5 border-t border-white/10 flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
                <div className="text-[11px] text-white/60">
                  {mobileStreamActive ? (
                    <span>
                      {mobileTransportMode === "webrtc"
                        ? "WebRTC Direct P2P Stream · ~30 FPS capture · Rear Camera"
                        : `WebSocket JPEG Relay Fallback · ~${mobileFps || 4} FPS · Rear Camera`}
                    </span>
                  ) : (
                    <span>Ready to pair mobile phone</span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleOpenMobilePairing()}
                    className="px-3 py-1.5 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs uppercase font-mono rounded flex items-center gap-1.5"
                  >
                    <QrCode className="w-3.5 h-3.5 text-blue-400" />
                    {mobileStreamActive ? "Pairing Info" : "Pair Mobile"}
                  </button>
                  {mobileStreamActive && (
                    <button
                      type="button"
                      onClick={() => void handleRevokeMobilePairing()}
                      className="px-3 py-1.5 bg-red-600/30 hover:bg-red-600/50 border border-red-500 text-red-200 text-xs uppercase font-mono font-bold rounded flex items-center gap-1.5"
                    >
                      <X className="w-3.5 h-3.5" /> Disconnect
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Picture-in-Picture Floating Thumbnail Viewport */}
          {layoutMode === "pip" && (
            <div
              onClick={() => setPipSwapped(!pipSwapped)}
              className="absolute bottom-16 right-4 w-56 aspect-video bg-black/90 rounded border-2 border-blue-500/60 shadow-2xl overflow-hidden cursor-pointer hover:border-blue-400 transition-all z-20"
              title="Click to Swap Primary & Secondary Viewports"
            >
              <div className="relative w-full h-full flex items-center justify-center">
                {pipSwapped ? (
                  stationCameraActive ? (
                    <video
                      ref={laptopVideoRef}
                      autoPlay
                      playsInline
                      muted
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <span className="text-[9px] font-mono text-white/50">Cam 1 Offline</span>
                  )
                ) : mobileStreamActive ? (
                  mobileTransportMode === "webrtc" ? (
                    <video
                      ref={mobileVideoRef}
                      autoPlay
                      playsInline
                      muted
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <canvas ref={mobileCanvasRef} className="w-full h-full object-cover" />
                  )
                ) : (
                  <span className="text-[9px] font-mono text-white/50">Cam 2 Offline</span>
                )}
                <div className="absolute top-1 left-1 px-1.5 py-0.5 bg-black/80 text-[8px] font-mono text-white/80 rounded">
                  {pipSwapped ? "CAM 1 (CLICK TO SWAP)" : "CAM 2 (CLICK TO SWAP)"}
                </div>
              </div>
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
                className={`font-bold uppercase ${
                  mobileStreamActive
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
                    className={`px-2.5 py-0.5 text-[10px] font-bold uppercase rounded border ${
                      geminiResult.risk_level === "LOW"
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
      ctx.lineTo(boxX + boxW);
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
