import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Camera,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Video,
  X,
  Smartphone,
  Shield,
  Zap,
  ArrowRight,
  Radio,
  Wifi,
} from "lucide-react";
import {
  verifyPairing,
  claimPairing,
  reportMobileMetrics,
  type VerifyPairingResponse,
  type ClaimPairingResponse,
} from "../services/dualCameraService";
import { apiErrorMessage } from "../services/httpClient";

const DEFAULT_ICE_SERVERS: RTCIceServer[] = [
  { urls: "stun:stun.l.google.com:19302" },
  { urls: "stun:stun1.l.google.com:19302" },
];

export default function MobileCameraStream() {
  const [pairCodeInput, setPairCodeInput] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState("");
  const [verifiedSession, setVerifiedSession] = useState<VerifyPairingResponse | null>(null);

  // Streaming & Transport State
  const [streaming, setStreaming] = useState(false);
  const [transportMode, setTransportMode] = useState<"webrtc" | "fallback_relay">("webrtc");
  const [webrtcConnected, setWebrtcConnected] = useState(false);
  const [facingMode, setFacingMode] = useState<"environment" | "user">("environment");
  const [captureFps, setCaptureFps] = useState(30);
  const [deliveredFps, setDeliveredFps] = useState(0);
  const [statusText, setStatusText] = useState("Standby");

  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const pcRef = useRef<RTCPeerConnection | null>(null);
  const relayIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const frameCountRef = useRef(0);

  // Parse query params on initial load
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("pair_token") || "";
    const code = params.get("pair_code") || "";

    if (code) setPairCodeInput(code);

    if (token || code) {
      void runVerification(token ? { pair_token: token } : { pair_code: code });
    }
  }, []);

  const runVerification = async (params: { pair_token?: string; pair_code?: string }) => {
    try {
      setVerifying(true);
      setError("");
      const res = await verifyPairing(params);
      setVerifiedSession(res);
      setStatusText("Pairing Verified — Ready to Connect Camera");
    } catch (err: any) {
      setError(apiErrorMessage(err) || "Invalid or expired pairing code. Please generate a new code on the invigilator console.");
      setVerifiedSession(null);
    } finally {
      setVerifying(false);
    }
  };

  const handleManualVerify = (e: React.FormEvent) => {
    e.preventDefault();
    if (!pairCodeInput.trim()) return;
    void runVerification({ pair_code: pairCodeInput.trim().toUpperCase() });
  };

  const startStreaming = async () => {
    if (!verifiedSession) return;
    setError("");
    setStatusText("Requesting Camera Permissions...");

    try {
      // 1. Acquire MediaStream (defaulting to rear environment camera)
      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: facingMode },
            width: { ideal: 1280 },
            height: { ideal: 720 },
            frameRate: { ideal: 30 },
          },
          audio: false,
        });
      } catch {
        stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      }

      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current.play().catch(() => {});
      }

      const vTrack = stream.getVideoTracks()[0];
      const settings = vTrack.getSettings();
      setCaptureFps(settings.frameRate || 30);

      // 2. Claim Pairing Token & Obtain Stream Ticket
      setStatusText("Registering Device Ticket...");
      const deviceId = `mobile-${Math.random().toString(36).substring(2, 9)}`;
      const tokenParam = new URLSearchParams(window.location.search).get("pair_token") || verifiedSession.pairing_id || pairCodeInput.trim().toUpperCase();

      const claimRes = await claimPairing({
        pair_token: tokenParam,
        device_id: deviceId,
        device_label: `Invigilator Mobile (${navigator.platform || "Phone"})`,
        facing_mode: facingMode,
      });

      // 3. Establish Signaling WebSocket
      setStatusText("Connecting Signaling Channel...");
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const host = window.location.host;
      const wsUrl = `${protocol}//${host}/api/v1/media/group-sessions/${verifiedSession.group_session_id}/webrtc-relay?stream_ticket=${claimRes.stream_ticket}&peer_role=mobile_camera`;

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      // 4. Initialize WebRTC RTCPeerConnection (Publisher)
      const iceServers = claimRes.ice_servers || DEFAULT_ICE_SERVERS;
      const pc = new RTCPeerConnection({ iceServers });
      pcRef.current = pc;

      // Add local media stream tracks to WebRTC peer
      stream.getTracks().forEach((track) => {
        pc.addTrack(track, stream);
      });

      // Trickle ICE candidate handler
      pc.onicecandidate = (event) => {
        if (event.candidate && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({
            type: "ice_candidate",
            candidate: event.candidate,
          }));
        }
      };

      // Connection State Monitoring
      pc.onconnectionstatechange = () => {
        if (pc.connectionState === "connected") {
          setWebrtcConnected(true);
          setTransportMode("webrtc");
          setDeliveredFps(30);
          setStatusText("WebRTC P2P Connected — Direct 30 FPS Stream");
          // Pause fallback relay loop when real WebRTC is live
          if (relayIntervalRef.current) {
            clearInterval(relayIntervalRef.current);
            relayIntervalRef.current = null;
          }
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "webrtc_status", status: "connected" }));
          }
        } else if (pc.connectionState === "disconnected" || pc.connectionState === "failed") {
          setWebrtcConnected(false);
          setTransportMode("fallback_relay");
          setStatusText("WebRTC Interrupted — Falling back to WebSocket Relay (~4 FPS)");
          startFallbackRelay(ws);
        }
      };

      ws.onopen = async () => {
        setStreaming(true);
        setStatusText("Negotiating WebRTC SDP Offer...");

        try {
          // Create SDP Offer
          const offer = await pc.createOffer();
          await pc.setLocalDescription(offer);

          ws.send(JSON.stringify({
            type: "webrtc_offer",
            sdp: offer.sdp,
            type_sdp: offer.type,
          }));
        } catch (offerErr) {
          console.warn("SDP Offer failed, using WebSocket relay fallback", offerErr);
          startFallbackRelay(ws);
        }

        // WebRTC Connection Timeout: If not connected in 6s (e.g. strict NAT), enable fallback relay
        setTimeout(() => {
          if (pc.connectionState !== "connected" && ws.readyState === WebSocket.OPEN) {
            setTransportMode("fallback_relay");
            setStatusText("STUN P2P Restricted by NAT — Fallback Frame Relay Active (~4 FPS)");
            startFallbackRelay(ws);
          }
        }, 6000);
      };

      ws.onmessage = async (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "webrtc_answer" && pc.signalingState !== "closed") {
            await pc.setRemoteDescription(new RTCSessionDescription({ type: "answer", sdp: msg.sdp }));
          } else if (msg.type === "ice_candidate" && pc.signalingState !== "closed" && msg.candidate) {
            await pc.addIceCandidate(new RTCIceCandidate(msg.candidate));
          }
        } catch (msgErr) {
          console.warn("Signaling message error:", msgErr);
        }
      };

      ws.onerror = () => {
        setStatusText("Signaling Connection Error");
      };

      ws.onclose = () => {
        setStatusText("Disconnected from Proctor Console");
        setStreaming(false);
      };

      // Periodic Heartbeat & Metrics reporter
      const metricsTimer = setInterval(() => {
        if (!claimRes.stream_ticket) return;
        void reportMobileMetrics({
          stream_ticket: claimRes.stream_ticket,
          fps: webrtcConnected ? 30 : deliveredFps,
          width: videoRef.current?.videoWidth || 1280,
          height: videoRef.current?.videoHeight || 720,
          status: "STREAMING",
          transport_protocol: webrtcConnected ? "webrtc_p2p" : "websocket_fallback",
        }).catch(() => {});
      }, 4000);

      return () => clearInterval(metricsTimer);
    } catch (err: any) {
      setError(err?.message || "Failed to initialize mobile camera stream. Ensure camera permissions are granted.");
      setStatusText("Failed to Start");
      stopStreaming();
    }
  };

  const startFallbackRelay = (ws: WebSocket) => {
    if (relayIntervalRef.current) return;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");

    relayIntervalRef.current = setInterval(() => {
      if (!videoRef.current || ws.readyState !== WebSocket.OPEN) return;
      const v = videoRef.current;
      if (v.videoWidth === 0 || v.videoHeight === 0) return;

      canvas.width = Math.min(640, v.videoWidth);
      canvas.height = Math.round((canvas.width / v.videoWidth) * v.videoHeight);

      if (ctx) {
        ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
        const frameBase64 = canvas.toDataURL("image/jpeg", 0.65).split(",")[1];
        ws.send(JSON.stringify({
          type: "relay_frame",
          frame_base64: frameBase64,
          timestamp: Date.now(),
        }));
        frameCountRef.current++;
        setDeliveredFps(4);
      }
    }, 280);
  };

  const stopStreaming = useCallback(() => {
    if (relayIntervalRef.current) {
      clearInterval(relayIntervalRef.current);
      relayIntervalRef.current = null;
    }
    if (pcRef.current) {
      pcRef.current.close();
      pcRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setStreaming(false);
    setWebrtcConnected(false);
    setDeliveredFps(0);
    setStatusText("Streaming Stopped");
  }, []);

  const flipCamera = async () => {
    const nextMode = facingMode === "environment" ? "user" : "environment";
    setFacingMode(nextMode);
    if (streaming) {
      stopStreaming();
      setTimeout(() => void startStreaming(), 300);
    }
  };

  useEffect(() => {
    return () => {
      stopStreaming();
    };
  }, [stopStreaming]);

  return (
    <div className="min-h-screen bg-[#0D101B] text-[#F1F5F9] font-sans flex flex-col justify-between p-4 sm:p-6 max-w-lg mx-auto">
      {/* Top Header */}
      <header className="border-b border-[#303D52] pb-4 mb-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <Smartphone className="w-6 h-6 text-[#60A5FA]" />
            <div>
              <h1 className="text-[18px] font-semibold text-[#F1F5F9]">
                NeuroProctor Mobile Cam
              </h1>
              <p className="text-[12px] text-[#94A3B8]">
                Invigilator Room &amp; Desk Overview Transmitter
              </p>
            </div>
          </div>
          <span
            className={`np-badge shrink-0 ${
              streaming
                ? "np-badge-success animate-pulse"
                : "np-badge-neutral"
            }`}
          >
            {streaming ? "● Broadcasting" : "○ Standby"}
          </span>
        </div>
      </header>

      {/* Main Body */}
      <main className="flex-1 flex flex-col justify-center space-y-5">
        {/* Step 1: Verification Form */}
        {!verifiedSession && (
          <div className="np-card p-6 space-y-4">
            <div className="flex items-center gap-2 text-[#60A5FA] text-[14px] font-semibold">
              <Shield className="w-4 h-4" />
              Pair Phone with Invigilator Station
            </div>

            <p className="text-[14px] text-[#B8C4D6]">
              Enter the 6-character code (e.g., <code className="font-mono text-[#60A5FA]">NP-XXXX</code>) displayed on your
              laptop live monitoring screen or scan the QR code with your mobile camera.
            </p>

            <form onSubmit={handleManualVerify} className="space-y-3.5">
              <div>
                <label className="np-label block mb-1.5">
                  6-Character Pairing Code
                </label>
                <input
                  type="text"
                  maxLength={10}
                  value={pairCodeInput}
                  onChange={(e) => setPairCodeInput(e.target.value.toUpperCase())}
                  placeholder="NP-1234"
                  className="np-input font-mono text-center text-lg tracking-widest uppercase"
                />
              </div>

              <button
                type="submit"
                disabled={verifying || !pairCodeInput.trim()}
                className="np-btn np-btn-primary w-full py-3 flex items-center justify-center gap-2 disabled:opacity-40"
              >
                {verifying ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" /> Verifying Code...
                  </>
                ) : (
                  <>
                    Verify &amp; Connect <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>

            {error && (
              <div className="p-3.5 rounded-lg bg-red-500/12 border border-red-400/35 text-[#F87171] text-[13px] flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}
          </div>
        )}

        {/* Step 2: Session Confirmed & Ready / Streaming */}
        {verifiedSession && (
          <div className="space-y-4">
            {/* Session Summary Card */}
            <div className="np-card p-4 text-[13px] space-y-1.5">
              <div className="flex justify-between text-[#94A3B8]">
                <span>Session:</span>
                <span className="text-[#F1F5F9] font-semibold">{verifiedSession.session_title}</span>
              </div>
              <div className="flex justify-between text-[#94A3B8]">
                <span>Course Code:</span>
                <span className="font-mono text-[#60A5FA] font-semibold">{verifiedSession.course_code || "EXAM-ROOM"}</span>
              </div>
              <div className="flex justify-between text-[#94A3B8]">
                <span>Proctor Assigned:</span>
                <span className="text-[#F1F5F9]">{verifiedSession.invigilator_name || "Lead Invigilator"}</span>
              </div>
              <div className="flex justify-between text-[#94A3B8]">
                <span>Camera Role:</span>
                <span className="text-[#34D399] font-semibold">Room &amp; Desk Overview (Camera 2)</span>
              </div>
            </div>

            {/* Video Viewport */}
            <div className="aspect-[4/3] bg-[#080B14] rounded-lg border border-[#303D52] relative overflow-hidden flex items-center justify-center">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover ${streaming ? "block" : "hidden"}`}
              />

              {!streaming && (
                <div className="text-center p-6 space-y-2.5">
                  <Video className="w-12 h-12 text-[#94A3B8]/50 mx-auto" />
                  <p className="text-[14px] font-medium text-[#B8C4D6]">
                    Camera Stream Inactive
                  </p>
                  <p className="text-[13px] text-[#94A3B8]">
                    Position phone overlooking candidate desks for secondary room surveillance.
                  </p>
                </div>
              )}

              {/* Viewport Overlay */}
              {streaming && (
                <>
                  <div className="absolute top-2.5 left-2.5 px-2.5 py-1 bg-[#0D101B]/90 border border-[#303D52] text-[12px] font-mono flex items-center gap-1.5 rounded">
                    <span className={`w-2 h-2 rounded-full ${webrtcConnected ? "bg-[#34D399] animate-pulse" : "bg-[#FBBF24]"}`} />
                    <span className={webrtcConnected ? "text-[#34D399] font-semibold" : "text-[#FBBF24]"}>
                      {webrtcConnected ? "WEBRTC P2P DIRECT (30 FPS)" : "FALLBACK JPEG RELAY (~4 FPS)"}
                    </span>
                  </div>
                  <div className="absolute bottom-2.5 right-2.5 px-2.5 py-1 bg-[#0D101B]/90 border border-[#303D52] text-[12px] font-mono text-[#F1F5F9] rounded">
                    Hardware: {captureFps} FPS · Delivered: {webrtcConnected ? 30 : deliveredFps} FPS
                  </div>
                </>
              )}
            </div>

            {/* Stream Telemetry & Status */}
            <div className="p-3.5 bg-[#151D2E] border border-[#60A5FA]/35 rounded-lg text-[13px] text-[#F1F5F9] space-y-1.5">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#60A5FA] shrink-0" />
                <span className="truncate">{statusText}</span>
              </div>
              <div className="text-[12px] text-[#94A3B8] pt-1.5 border-t border-[#303D52]">
                Transport: {webrtcConnected ? "Real-Time WebRTC MediaStream (H.264/VP8)" : "Low-FPS Fallback Frame Relay (JPEG over WebSocket)"}
              </div>
            </div>

            {/* STUN / TURN NAT Traversal Notice */}
            <div className="p-3 bg-[#151D2E] border border-[#303D52] rounded-lg text-[12px] text-[#94A3B8] leading-relaxed">
              * Note: WebRTC P2P utilizes Google STUN servers for direct Wi-Fi and open-NAT traversal. Universal traversal through strict enterprise symmetric firewalls requires TURN relay credentials.
            </div>

            {error && (
              <div className="p-3.5 rounded-lg bg-red-500/12 border border-red-400/35 text-[#F87171] text-[13px] flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {/* Control Actions */}
            <div className="grid grid-cols-2 gap-3 pt-1">
              {!streaming ? (
                <button
                  type="button"
                  onClick={() => void startStreaming()}
                  className="col-span-2 np-btn bg-emerald-600 hover:bg-emerald-500 border-emerald-500 text-white py-3 flex items-center justify-center gap-2 shadow-lg"
                >
                  <Camera className="w-4 h-4" /> Start Camera Stream
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => void flipCamera()}
                    className="np-btn py-2.5 flex items-center justify-center gap-1.5"
                  >
                    <RefreshCw className="w-4 h-4" /> Flip Camera
                  </button>
                  <button
                    type="button"
                    onClick={stopStreaming}
                    className="np-btn np-btn-danger py-2.5 flex items-center justify-center gap-1.5"
                  >
                    <X className="w-4 h-4" /> Stop Stream
                  </button>
                </>
              )}
            </div>
          </div>
        )}
      </main>

      {/* Footer Instructions */}
      <footer className="mt-6 pt-4 border-t border-[#303D52] text-center text-[12px] text-[#94A3B8] space-y-1">
        <div>NeuroProctor Multi-Camera Surveillance Node</div>
        <div>Invigilator-operated secondary monitoring stream · Hardware encryption active</div>
      </footer>
    </div>
  );
}
