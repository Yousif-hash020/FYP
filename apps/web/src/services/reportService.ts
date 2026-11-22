import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type ExamSummaryReport = Omit<components["schemas"]["ExamSummaryReport"], "time_window_start" | "time_window_end"> & {
  time_window_start?: string | null;
  time_window_end?: string | null;
  associated_sessions?: AssociatedSessionSummary[];
};

export interface AssociatedSessionSummary {
  id: string;
  session_code: string;
  title: string;
  status: string;
  assignment_status: string;
  primary_invigilator_name: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  duration_minutes: number;
  participant_count: number;
}

export interface DashboardStatsResponse {
  total_sessions: number;
  total_alerts?: number;
  scheduled_sessions: number;
  live_sessions: number;
  completed_sessions: number;
  canceled_sessions: number;
  pending_acceptance_sessions: number;
  total_candidates: number;
  generated_at: string;
}

export interface CandidateReportItem {
  student_id: string;
  student_name: string;
  student_number: string;
  attendance_status: string;
  individual_monitoring_status: string;
  compliance_score: number;
  total_events: number;
  critical_events: number;
}

export interface IncidentReportItem {
  id: string;
  event_code: string;
  category: string;
  severity: string;
  confidence: number;
  wall_clock_time: string | null;
  timestamp_offset_seconds: number;
  timecode: string;
  description: string;
  evidence_frame_url: string | null;
  student_name: string | null;
  student_number: string | null;
  review_status: string;
  camera_source: string;
}

export interface LifecycleHistoryItem {
  event_type: string;
  timestamp: string | null;
  actor: string;
  reason: string;
  description: string;
}

export interface SessionSmartReportResponse {
  session_id: string;
  session_code: string;
  title: string;
  exam_id: string | null;
  exam_title: string;
  course_id: string | null;
  course_code: string;
  institution_name: string;
  room_location: string | null;
  timezone: string;
  status: string;
  assignment_status: string;
  primary_invigilator_id: string | null;
  primary_invigilator_name: string;
  assigned_at: string | null;
  responded_at: string | null;
  decline_reason: string | null;
  created_at: string | null;
  updated_at: string | null;
  scheduled_start: string | null;
  scheduled_end: string | null;
  actual_start: string | null;
  actual_end: string | null;
  duration_minutes: number;
  elapsed_duration_minutes: number | null;
  cancellation_reason: string | null;
  canceled_at: string | null;
  canceled_by: string | null;
  canceled_before_monitoring: boolean;
  registered_candidates_count: number;
  unique_observed_candidates_count: number;
  identity_verification: {
    verified_count: number;
    unverified_count: number;
    mismatch_count: number;
  };
  ai_monitoring: {
    raw_frame_detections_count: number;
    distinct_observation_events_count: number;
    confirmed_incidents_count: number;
    phone_observations_count: number;
    distinct_phone_incidents_count: number;
    gaze_deviations_count: number;
    sustained_gaze_diversions_count: number;
    writing_at_desk_observations_count: number;
    camera_dropout_count: number;
    by_severity: {
      CRITICAL: number;
      HIGH: number;
      MEDIUM: number;
      LOW: number;
    };
  };
  candidates: CandidateReportItem[];
  incidents: IncidentReportItem[];
  lifecycle_history: LifecycleHistoryItem[];
  status_message: string;
  report_classification: string;
  generated_at: string;
  distinction_notice: string;
  legal_disclaimer: string;
}

export async function getExamSummary(examId: string): Promise<ExamSummaryReport> {
  return (
    await httpClient.get<ExamSummaryReport>(
      `/reports/exams/${encodeURIComponent(examId)}`,
    )
  ).data;
}

export async function getReportsDashboardStats(): Promise<DashboardStatsResponse> {
  return (await httpClient.get<DashboardStatsResponse>("/reports/dashboard-stats")).data;
}

export async function getSessionSmartReport(sessionIdentifier: string): Promise<SessionSmartReportResponse> {
  return (
    await httpClient.get<SessionSmartReportResponse>(
      `/reports/sessions/${encodeURIComponent(sessionIdentifier)}`,
    )
  ).data;
}
