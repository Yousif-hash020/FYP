import { httpClient } from "./httpClient";

export interface MobilePairingResponse {
  pairing_id: string;
  group_session_id: string;
  pair_code: string;
  pair_token: string;
  qr_payload: string;
  status: "PENDING" | "CLAIMED" | "REVOKED" | "EXPIRED";
  expires_at_epoch: number;
  expires_in_seconds: number;
}

export interface MobilePairingStatus {
  pairing_id: string;
  group_session_id: string;
  pair_code: string;
  status: "PENDING" | "CLAIMED" | "REVOKED" | "EXPIRED";
  expires_at_epoch: number;
  claimed_at_epoch: number | null;
  device_info: Record<string, unknown> | null;
  is_expired: boolean;
}

export interface VerifyPairingResponse {
  valid: boolean;
  pairing_id: string;
  group_session_id: string;
  exam_id: string;
  course_code: string;
  session_title: string;
  session_code: string;
}

export interface ClaimPairingResponse {
  status: string;
  stream_token: string;
  pairing_id: string;
  group_session_id: string;
  webrtc_signaling_url: string;
}

export interface FrameInferenceTelemetry {
  success: boolean;
  camera_source: "laptop_webcam" | "mobile_camera";
  faces_detected: number;
  face_confidence: number;
  identity_verified: boolean;
  similarity_score: number;
  spoof_score: number;
  is_spoof: boolean;
  gaze_direction: string;
  pitch: number;
  yaw: number;
  roll: number;
  phone_detected: boolean;
  composite_answer_sheet_detected: boolean;
  is_writing: boolean;
  requires_human_review: boolean;
  alert_generated: boolean;
  alert_id?: string;
  anomaly_type?: string;
  anomaly_severity?: string;
  latency_ms: number;
  queue_depth: number;
  device: string;
}

export interface SessionInferenceMetrics {
  group_session_id: string;
  total_frames_processed: number;
  laptop_frames_processed: number;
  mobile_frames_processed: number;
  avg_latency_ms: number;
  device: string;
  queue_depth: number;
  alerts_generated_count: number;
  writing_posture_frames_count: number;
  writing_ratio: number;
}

export interface GeminiInvestigationResult {
  investigation_id: string;
  group_session_id: string;
  exam_title: string;
  status: string;
  summary: string;
  findings: string[];
  risk_level: string;
  evidence_count: number;
  recommendation: string;
  generated_at: string;
}

// 1. Invigilator: Create Mobile Pairing (QR / 6-digit code)
export async function createMobilePairing(
  groupSessionId: string
): Promise<MobilePairingResponse> {
  const res = await httpClient.post<MobilePairingResponse>(
    `/media/group-sessions/${groupSessionId}/mobile-pairing`
  );
  return res.data;
}

// 2. Invigilator: Check Mobile Pairing Status
export async function getMobilePairingStatus(
  groupSessionId: string
): Promise<MobilePairingStatus> {
  const res = await httpClient.get<MobilePairingStatus>(
    `/media/group-sessions/${groupSessionId}/mobile-pairing`
  );
  return res.data;
}

// 3. Invigilator: Revoke Mobile Pairing
export async function revokeMobilePairing(
  groupSessionId: string
): Promise<{ status: string; group_session_id: string }> {
  const res = await httpClient.delete<{ status: string; group_session_id: string }>(
    `/media/group-sessions/${groupSessionId}/mobile-pairing`
  );
  return res.data;
}

// 4. Mobile Client: Verify Token or 6-digit Code (Public)
export async function verifyPairing(params: {
  pair_token?: string;
  pair_code?: string;
}): Promise<VerifyPairingResponse> {
  const res = await httpClient.get<VerifyPairingResponse>(
    "/media/mobile-pairing/verify",
    { params }
  );
  return res.data;
}

// 5. Mobile Client: Claim Pairing and get Stream Token (Public)
export async function claimPairing(payload: {
  pair_token?: string;
  pair_code?: string;
  device_info?: Record<string, unknown>;
}): Promise<ClaimPairingResponse> {
  const res = await httpClient.post<ClaimPairingResponse>(
    "/media/mobile-pairing/claim",
    payload
  );
  return res.data;
}

// 6. Mobile Client: Telemetry Metrics
export async function reportMobileMetrics(payload: {
  pairing_id: string;
  battery_level?: number;
  fps?: number;
  resolution?: string;
  stream_status?: string;
}): Promise<void> {
  await httpClient.post("/media/mobile-pairing/metrics", payload);
}

// 7. Central Face AI: Submit Frame for Live Inference
export async function submitInferenceFrame(payload: {
  group_session_id: string;
  camera_source: "laptop_webcam" | "mobile_camera";
  frame_base64: string;
  candidate_id?: string;
  frame_timestamp?: number;
}): Promise<FrameInferenceTelemetry> {
  const res = await httpClient.post<FrameInferenceTelemetry>(
    "/ai/inference/frame",
    payload
  );
  return res.data;
}

// 8. Central Face AI: Get Session Metrics
export async function getSessionInferenceMetrics(
  groupSessionId: string
): Promise<SessionInferenceMetrics> {
  const res = await httpClient.get<SessionInferenceMetrics>(
    `/ai/sessions/${groupSessionId}/inference-metrics`
  );
  return res.data;
}

// 9. Central Face AI: Trigger Gemini Multi-Modal Investigation
export async function triggerGeminiInvestigation(
  groupSessionId: string,
  params?: { reason?: string; time_window_minutes?: number }
): Promise<GeminiInvestigationResult> {
  const res = await httpClient.post<GeminiInvestigationResult>(
    `/ai/sessions/${groupSessionId}/gemini-investigate`,
    params || {}
  );
  return res.data;
}
