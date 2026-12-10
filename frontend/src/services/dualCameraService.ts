import { httpClient } from "./httpClient";

export interface MobilePairingResponse {
  pairing_id?: string;
  group_session_id: string;
  pair_code: string;
  pair_token: string;
  pairing_url: string;
  lan_pairing_url?: string;
  qr_payload?: string;
  status: "PENDING" | "CLAIMED" | "CONNECTED" | "STREAMING" | "REVOKED" | "EXPIRED";
  expires_at: string;
  expires_at_epoch?: number;
  expires_in_seconds?: number;
  ice_servers?: Array<{ urls: string }>;
}

export interface MobilePairingStatus {
  paired: boolean;
  pairing_id?: string;
  group_session_id: string;
  pair_code?: string;
  status: "PENDING" | "CLAIMED" | "CONNECTED" | "STREAMING" | "REVOKED" | "EXPIRED" | "DISCONNECTED";
  expires_at?: string;
  expires_at_epoch?: number;
  claimed_at_epoch?: number | null;
  device_info?: Record<string, unknown> | null;
  stream_fps?: number;
  transport_protocol?: string;
  is_expired?: boolean;
}

export interface VerifyPairingResponse {
  valid: boolean;
  pairing_id?: string;
  group_session_id: string;
  exam_id?: string;
  course_code?: string;
  session_title: string;
  session_code?: string;
  exam_title?: string;
  invigilator_name?: string;
  expires_at?: string;
}

export interface ClaimPairingResponse {
  success: boolean;
  status: string;
  stream_ticket: string;
  stream_token?: string;
  group_session_id: string;
  webrtc_signaling_url?: string;
  ice_servers?: Array<{ urls: string }>;
}

export interface DetectedObject {
  bbox: [number, number, number, number];
  confidence: number;
  label?: string;
  track_id?: number | null;
}

export interface CandidateTelemetryDetail {
  track_id: number;
  candidate_id: string | null;
  face_bbox: number[];
  person_bbox?: number[] | null;
  desk_roi: number[];
  has_answer_sheet: boolean;
  is_writing: boolean;
  writing_detected?: boolean;
  head_pitch: number;
  head_yaw: number;
  head_roll?: number;
  gaze_direction: string;
  identity_status: string;
  identity_confidence: number;
  identity_reason?: string;
  suspicion_score: number;
  associated_phone: boolean;
  phone_detected?: boolean;
  requires_review: boolean;
  proximity_warning?: boolean;
  behavior_state: string;
}

export interface FrameInferenceTelemetry {
  status: string;
  camera_source: "laptop_webcam" | "mobile_camera";
  group_session_id: string;
  frame_idx: number;
  latency_ms: number;
  frame_width?: number;
  frame_height?: number;
  total_candidates_detected: number;
  candidates: CandidateTelemetryDetail[];
  detected_persons?: DetectedObject[];
  person_count?: number;
  answer_sheet_detected?: boolean;
  paper_confidence?: number;
  any_writing_posture?: boolean;
  phones_in_hall?: number;
  detected_phones?: DetectedObject[];
  phone_count?: number;
  phones_associated_with_candidates?: number;
  authorized_phone_excluded?: boolean;
  candidate_risk_profiles?: any[];
  unattributed_room_observations?: any[];
  overall_state?: string;
  alert_generated?: boolean;
  alert_id?: string;
  anomaly_type?: string;
  anomaly_severity?: string;
  generated_alerts?: Array<{
    event_id: string;
    candidate_track_id?: number;
    student_id?: string;
    event_type: string;
    severity: string;
    title: string;
    message: string;
    evidence_snapshot?: string;
    timestamp: string;
    is_test_mode?: boolean;
  }>;
  benchmark?: {
    total_frames_received: number;
    total_frames_processed: number;
    total_frames_dropped: number;
    average_latency_ms: number;
    p95_latency_ms: number;
    current_queue_size: number;
    effective_inference_fps: number;
    writing_behavior_ratio: number;
    suspicious_alerts_generated: number;
  };
  // Backward-compatibility properties
  faces_detected?: number;
  is_writing?: boolean;
  composite_answer_sheet_detected?: boolean;
  phone_detected?: boolean;
  identity_verified?: boolean;
  gaze_direction?: string;
  pitch?: number;
  yaw?: number;
  device?: string;
  execution_providers?: Record<string, any>;
  excluded_proctor_phone?: boolean;
  requires_human_review?: boolean;
  [key: string]: unknown;
}

export interface SessionInferenceMetrics {
  group_session_id: string;
  benchmark: {
    total_frames_received: number;
    total_frames_processed: number;
    total_frames_dropped: number;
    average_latency_ms: number;
    p95_latency_ms: number;
    current_queue_size: number;
    effective_inference_fps: number;
    writing_behavior_ratio: number;
    suspicious_alerts_generated: number;
  };
  latest_telemetry: Record<string, unknown> | null;
}

export interface NeuroProctorInvestigationResult {
  investigation_id: string;
  group_session_id: string;
  exam_title: string;
  status: string;
  summary: string;
  investigation_summary?: string;
  findings: string[];
  risk_level: string;
  evidence_count: number;
  active_alert_count?: number;
  recommendation: string;
  generated_at: string;
  writing_behavior_ratio?: number;
  total_frames_processed?: number;
}

export type GeminiInvestigationResult = NeuroProctorInvestigationResult;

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

// 5. Mobile Client: Claim Pairing and get Stream Ticket (Public)
export async function claimPairing(payload: {
  pair_token: string;
  device_id?: string;
  device_label?: string;
  facing_mode?: string;
}): Promise<ClaimPairingResponse> {
  const res = await httpClient.post<ClaimPairingResponse>(
    "/media/mobile-pairing/claim",
    payload
  );
  return res.data;
}

// 6. Mobile Client: Telemetry Metrics
export async function reportMobileMetrics(payload: {
  stream_ticket: string;
  fps?: number;
  width?: number;
  height?: number;
  status?: string;
  transport_protocol?: string;
}): Promise<void> {
  await httpClient.post("/media/mobile-pairing/metrics", payload);
}

// 7. Central Face AI: Submit Frame for Live Inference
export async function submitInferenceFrame(payload: {
  group_session_id: string;
  camera_source: "laptop_webcam" | "mobile_camera";
  frame_base64: string;
  timestamp_ms?: number;
  student_id?: string;
  exam_id?: string;
  institution_id?: string;
}): Promise<FrameInferenceTelemetry> {
  const res = await httpClient.post<FrameInferenceTelemetry>(
    "/ai/inference/frame",
    payload
  );
  const data = res.data;

  // Synthesize backward-compatible fields for UI consumers
  data.faces_detected = data.total_candidates_detected ?? data.faces_detected ?? 0;
  data.is_writing = data.any_writing_posture ?? data.is_writing ?? false;
  data.composite_answer_sheet_detected = data.answer_sheet_detected ?? data.composite_answer_sheet_detected ?? false;
  data.phone_detected = (data.phones_associated_with_candidates ?? 0) > 0 || !!data.phone_detected;
  data.identity_verified = Array.isArray(data.candidates)
    ? data.candidates.some((c) => c.identity_status === "MATCH_VERIFIED")
    : !!data.identity_verified;
  data.device = data.device || "CUDA";

  if (Array.isArray(data.candidates) && data.candidates.length > 0) {
    data.gaze_direction = data.candidates[0].gaze_direction;
    data.pitch = data.candidates[0].head_pitch;
    data.yaw = data.candidates[0].head_yaw;
  }

  if (data.generated_alerts && data.generated_alerts.length > 0) {
    data.alert_generated = true;
    data.anomaly_type = data.generated_alerts[0].event_type;
    data.anomaly_severity = data.generated_alerts[0].severity;
    data.alert_id = data.generated_alerts[0].event_id;
  } else {
    data.alert_generated = false;
  }

  return data;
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

// 9. Central Face AI: Trigger NeuroProctor Multi-Modal Investigation
export async function triggerNeuroProctorInvestigation(
  groupSessionId: string,
  params?: { query?: string; incident_id?: string }
): Promise<NeuroProctorInvestigationResult> {
  const res = await httpClient.post<NeuroProctorInvestigationResult>(
    `/ai/sessions/${groupSessionId}/neuroproctor-investigate`,
    params || {}
  );
  return res.data;
}

export const triggerGeminiInvestigation = triggerNeuroProctorInvestigation;
