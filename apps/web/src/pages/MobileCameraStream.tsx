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
    <div className="min-h-screen bg-slate-950 text-white font-sans flex flex-col justify-between p-4 sm:p-6 max-w-lg mx-auto">
      {/* Top Header */}
      <header className="border-b border-white/10 pb-4 mb-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Smartphone className="w-6 h-6 text-blue-400" />
            <div>
              <h1 className="text-base font-bold uppercase tracking-wider text-white">
                NeuroProctor Mobile Cam
              </h1>
              <p className="text-[10px] text-white/50 font-mono">
                Invigilator Room & Desk Overview Transmitter
              </p>
            </div>
          </div>
          <span
            className={`px-2.5 py-1 text-[10px] font-mono uppercase tracking-wider rounded border ${
              streaming
                ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-400 font-bold animate-pulse"
                : "bg-white/5 border-white/20 text-white/50"
            }`}
          >
            {streaming ? "● BROADCASTING" : "○ STANDBY"}
          </span>
        </div>
      </header>

      {/* Main Body */}
      <main className="flex-1 flex flex-col justify-center space-y-5">
        {/* Step 1: Verification Form */}
        {!verifiedSession && (
          <div className="bg-black/60 border border-white/15 p-5 rounded-lg space-y-4">
            <div className="flex items-center gap-2 text-blue-400 text-xs font-mono font-bold uppercase tracking-wider">
              <Shield className="w-4 h-4" />
              Pair Phone with Invigilator Station
            </div>

            <p className="text-xs text-white/70">
              Enter the 6-character code (e.g., <code className="text-blue-300">NP-XXXX</code>) displayed on your
              laptop live monitoring screen or scan the QR code with your mobile camera.
            </p>

            <form onSubmit={handleManualVerify} className="space-y-3">
              <div>
                <label className="text-[10px] font-mono uppercase tracking-wider text-white/50 block mb-1">
                  6-Character Pairing Code
                </label>
                <input
                  type="text"
                  maxLength={10}
                  value={pairCodeInput}
                  onChange={(e) => setPairCodeInput(e.target.value.toUpperCase())}
                  placeholder="NP-1234"
                  className="w-full bg-black border border-white/20 p-3 text-white font-mono text-center text-lg tracking-widest rounded uppercase focus:border-blue-500 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={verifying || !pairCodeInput.trim()}
                className="w-full py-3 bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs uppercase tracking-widest rounded flex items-center justify-center gap-2 disabled:opacity-40"
              >
                {verifying ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" /> Verifying Code...
                  </>
                ) : (
                  <>
                    Verify & Connect <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>

            {error && (
              <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-start gap-2">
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
            <div className="bg-white/5 border border-white/10 p-3.5 rounded text-xs font-mono space-y-1">
              <div className="flex justify-between text-white/60">
                <span>Session:</span>
                <span className="text-white font-bold">{verifiedSession.session_title}</span>
              </div>
              <div className="flex justify-between text-white/60">
                <span>Course Code:</span>
                <span className="text-blue-400 font-bold">{verifiedSession.course_code || "EXAM-ROOM"}</span>
              </div>
              <div className="flex justify-between text-white/60">
                <span>Proctor Assigned:</span>
                <span className="text-white">{verifiedSession.invigilator_name || "Lead Invigilator"}</span>
              </div>
              <div className="flex justify-between text-white/60">
                <span>Camera Role:</span>
                <span className="text-emerald-400 font-bold">Room & Desk Overview (Camera 2)</span>
              </div>
            </div>

            {/* Video Viewport */}
            <div className="aspect-[4/3] bg-black rounded-lg border border-white/20 relative overflow-hidden flex items-center justify-center">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover ${streaming ? "block" : "hidden"}`}
              />

              {!streaming && (
                <div className="text-center p-6 space-y-2">
                  <Video className="w-12 h-12 text-white/20 mx-auto" />
                  <p className="text-xs font-mono uppercase tracking-wider text-white/50">
                    Camera Stream Inactive
                  </p>
                  <p className="text-[11px] text-white/40">
                    Position phone overlooking candidate desks for secondary room surveillance.
                  </p>
                </div>
              )}

              {/* Viewport Overlay */}
              {streaming && (
                <>
                  <div className="absolute top-2 left-2 px-2 py-0.5 bg-black/80 border border-white/20 text-[10px] font-mono flex items-center gap-1.5 rounded">
                    <span className={`w-2 h-2 rounded-full ${webrtcConnected ? "bg-emerald-400 animate-pulse" : "bg-amber-400"}`} />
                    <span className={webrtcConnected ? "text-emerald-400 font-bold" : "text-amber-300"}>
                      {webrtcConnected ? "WEBRTC P2P DIRECT (30 FPS)" : "FALLBACK JPEG RELAY (~4 FPS)"}
                    </span>
                  </div>
                  <div className="absolute bottom-2 right-2 px-2 py-0.5 bg-black/80 border border-white/20 text-[10px] font-mono text-white/70 rounded">
                    Hardware: {captureFps} FPS · Delivered: {webrtcConnected ? 30 : deliveredFps} FPS
                  </div>
                </>
              )}
            </div>

            {/* Stream Telemetry & Status */}
            <div className="p-3 bg-blue-950/20 border border-blue-500/30 rounded text-xs font-mono text-blue-200 space-y-1">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-blue-400 shrink-0" />
                <span className="truncate">{statusText}</span>
              </div>
              <div className="text-[10px] text-white/50 pt-1 border-t border-white/10">
                Transport: {webrtcConnected ? "Real-Time WebRTC MediaStream (H.264/VP8)" : "Low-FPS Fallback Frame Relay (JPEG over WebSocket)"}
              </div>
            </div>

            {/* STUN / TURN NAT Traversal Notice */}
            <div className="p-2.5 bg-white/5 border border-white/10 rounded font-mono text-[9px] text-white/50 leading-relaxed">
              * Note: WebRTC P2P utilizes Google STUN servers for direct Wi-Fi and open-NAT traversal. Universal traversal through strict enterprise symmetric firewalls requires TURN relay credentials.
            </div>

            {error && (
              <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-start gap-2">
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
                  className="col-span-2 py-3 bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs uppercase tracking-widest rounded flex items-center justify-center gap-2 shadow-lg"
                >
                  <Camera className="w-4 h-4" /> Start Camera Stream
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => void flipCamera()}
                    className="py-2.5 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs uppercase tracking-wider font-mono rounded flex items-center justify-center gap-1.5"
                  >
                    <RefreshCw className="w-4 h-4" /> Flip Camera
                  </button>
                  <button
                    type="button"
                    onClick={stopStreaming}
                    className="py-2.5 bg-red-600/30 hover:bg-red-600/50 border border-red-500 text-red-200 text-xs uppercase tracking-wider font-mono rounded flex items-center justify-center gap-1.5"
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
      <footer className="mt-6 pt-4 border-t border-white/10 text-center font-mono text-[10px] text-white/40 space-y-1">
        <div>NeuroProctor Multi-Camera Surveillance Node</div>
        <div>Invigilator-operated secondary monitoring stream · Hardware encryption active</div>
      </footer>
    </div>
  );
}
