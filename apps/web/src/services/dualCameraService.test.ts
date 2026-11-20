import { describe, expect, it, vi, beforeEach } from "vitest";
import { httpClient } from "./httpClient";
import {
  createMobilePairing,
  getMobilePairingStatus,
  revokeMobilePairing,
  verifyPairing,
  claimPairing,
  reportMobileMetrics,
  submitInferenceFrame,
  triggerGeminiInvestigation,
} from "./dualCameraService";

vi.mock("./httpClient", () => ({
  httpClient: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
  },
  apiErrorMessage: vi.fn((err: any) => err?.message || "Error"),
}));

describe("dualCameraService", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("creates mobile pairing with QR and 6-digit code", async () => {
    const mockResponse = {
      pairing_id: "pair-123",
      group_session_id: "session-456",
      pair_code: "NP-7890",
      pair_token: "token-abc",
      qr_payload: "http://localhost:5173/mobile-camera?pair_token=token-abc",
      status: "PENDING",
      expires_at_epoch: 1800000000,
      expires_in_seconds: 600,
    };

    vi.mocked(httpClient.post).mockResolvedValueOnce({ data: mockResponse });

    const result = await createMobilePairing("session-456");
    expect(httpClient.post).toHaveBeenCalledWith(
      "/media/group-sessions/session-456/mobile-pairing"
    );
    expect(result.pair_code).toBe("NP-7890");
    expect(result.status).toBe("PENDING");
  });

  it("checks mobile pairing status and revokes pairing", async () => {
    vi.mocked(httpClient.get).mockResolvedValueOnce({
      data: {
        pairing_id: "pair-123",
        group_session_id: "session-456",
        pair_code: "NP-7890",
        status: "CLAIMED",
        expires_at_epoch: 1800000000,
        claimed_at_epoch: 1700000000,
        device_info: { userAgent: "Mobile Safari" },
        is_expired: false,
      },
    });

    const status = await getMobilePairingStatus("session-456");
    expect(status.status).toBe("CLAIMED");
    expect(httpClient.get).toHaveBeenCalledWith(
      "/media/group-sessions/session-456/mobile-pairing"
    );

    vi.mocked(httpClient.delete).mockResolvedValueOnce({
      data: { status: "REVOKED", group_session_id: "session-456" },
    });

    const revoked = await revokeMobilePairing("session-456");
    expect(revoked.status).toBe("REVOKED");
  });

  it("verifies and claims pairing token", async () => {
    vi.mocked(httpClient.get).mockResolvedValueOnce({
      data: {
        valid: true,
        pairing_id: "pair-123",
        group_session_id: "session-456",
        exam_id: "exam-789",
        course_code: "CS401",
        session_title: "Final Exam",
        session_code: "NP-SESS-1",
      },
    });

    const verified = await verifyPairing({ pair_token: "token-abc" });
    expect(verified.valid).toBe(true);
    expect(verified.course_code).toBe("CS401");

    vi.mocked(httpClient.post).mockResolvedValueOnce({
      data: {
        status: "CLAIMED",
        stream_token: "stream-jwt",
        pairing_id: "pair-123",
        group_session_id: "session-456",
        webrtc_signaling_url: "/api/v1/media/group-sessions/session-456/webrtc-relay",
      },
    });

    const claimed = await claimPairing({ pair_token: "token-abc" });
    expect(claimed.status).toBe("CLAIMED");
    expect(claimed.stream_token).toBe("stream-jwt");
  });

  it("submits frame for live Central Face AI inference", async () => {
    const mockTelemetry = {
      success: true,
      camera_source: "laptop_webcam",
      faces_detected: 1,
      face_confidence: 0.99,
      identity_verified: true,
      similarity_score: 0.88,
      spoof_score: 0.05,
      is_spoof: false,
      gaze_direction: "DOWNWARD_WRITING",
      pitch: -18.5,
      yaw: 2.1,
      roll: 0.5,
      phone_detected: false,
      composite_answer_sheet_detected: true,
      is_writing: true,
      requires_human_review: false,
      alert_generated: false,
      latency_ms: 24,
      queue_depth: 0,
      device: "CUDA",
    };

    vi.mocked(httpClient.post).mockResolvedValueOnce({ data: mockTelemetry });

    const telemetry = await submitInferenceFrame({
      group_session_id: "session-456",
      camera_source: "laptop_webcam",
      frame_base64: "base64data",
    });

    expect(telemetry.is_writing).toBe(true);
    expect(telemetry.requires_human_review).toBe(false);
    expect(telemetry.alert_generated).toBe(false);
    expect(httpClient.post).toHaveBeenCalledWith("/ai/inference/frame", {
      group_session_id: "session-456",
      camera_source: "laptop_webcam",
      frame_base64: "base64data",
    });
  });

  it("triggers Gemini multi-modal proctoring investigation", async () => {
    const mockInvestigation = {
      investigation_id: "audit-123",
      group_session_id: "session-456",
      exam_title: "CS401 Final",
      status: "COMPLETED",
      summary: "Normal examination hall writing rhythm observed across both camera angles.",
      findings: ["Both camera feeds active", "Benign paper gaze confirmed"],
      risk_level: "LOW",
      evidence_count: 0,
      recommendation: "Maintain routine invigilation.",
      generated_at: "2026-11-21T03:00:00Z",
    };

    vi.mocked(httpClient.post).mockResolvedValueOnce({ data: mockInvestigation });

    const audit = await triggerGeminiInvestigation("session-456");
    expect(audit.risk_level).toBe("LOW");
    expect(audit.summary).toContain("Normal examination hall writing rhythm");
  });
});
