import { httpClient } from "./httpClient";

export interface CourseSummary {
  id: string;
  code: string;
  name: string;
  department: string;
  credits: number;
  term: string;
}

export interface ExamSummary {
  id: string;
  course_id: string;
  course_code: string;
  title: string;
  duration_minutes: number;
  scheduled_start?: string;
  scheduled_end?: string;
  status: string;
  ruleset?: Record<string, unknown>;
}

export interface StudentSummary {
  id: string;
  student_number: string;
  full_name: string;
  email: string;
  department: string;
  program: string;
  year_of_study: number;
  biometric_enrolled?: boolean;
  face_enrolled?: boolean;
}

export interface InvigilatorSummary {
  id: string;
  staff_number: string;
  full_name: string;
  email: string;
  department: string;
  status: string;
}

export interface StudentConflictDetail {
  student_id: string;
  student_name: string;
  student_number: string;
  conflicting_session_id: string;
  conflicting_session_code: string;
  conflicting_session_title: string;
  conflict_start: string;
  conflict_end: string;
}

export interface InvigilatorConflictDetail {
  invigilator_id: string;
  invigilator_name: string;
  conflicting_session_id: string;
  conflicting_session_code: string;
  conflicting_session_title: string;
  conflict_start: string;
  conflict_end: string;
}

export interface ConflictCheckResponse {
  has_conflicts: boolean;
  student_conflicts: StudentConflictDetail[];
  invigilator_conflict: InvigilatorConflictDetail | null;
}

export interface ParticipantDetail {
  id: string;
  student_id: string;
  student_name: string;
  student_number: string;
  attendance_status: string;
  individual_monitoring_status: string;
  join_time?: string;
  leave_time?: string;
  compliance_score: number;
  total_events: number;
  critical_events: number;
  face_enrolled?: boolean;
}

export interface AssignmentHistoryEntry {
  id: string;
  group_session_id: string;
  invigilator_id: string;
  invigilator_name: string;
  assigned_by?: string;
  assigned_at: string;
  status: "PENDING" | "ACCEPTED" | "DECLINED" | "REVOKED";
  responded_at?: string;
  decline_reason?: string;
  created_at: string;
}

export interface GroupSessionResponse {
  id: string;
  institution_id: string;
  session_code: string;
  title: string;
  exam_id: string;
  exam_title: string;
  course_id: string;
  course_code: string;
  primary_invigilator_id: string;
  primary_invigilator_name: string;
  primary_invigilator_email?: string;
  scheduled_start: string;
  scheduled_end: string;
  duration_minutes: number;
  actual_start?: string;
  actual_end?: string;
  actual_duration_seconds?: number;
  status: string;
  assignment_status: "PENDING" | "ACCEPTED" | "DECLINED" | "REVOKED" | "EXPIRED";
  decline_reason?: string;
  cancellation_reason?: string;
  assigned_at?: string;
  responded_at?: string;
  acceptance_deadline?: string;
  room_location?: string;
  participant_count: number;
  participants: ParticipantDetail[];
  history: AssignmentHistoryEntry[];
  created_at: string;
}

export async function listCourses(): Promise<CourseSummary[]> {
  const { data } = await httpClient.get<CourseSummary[]>("/group-sessions/courses");
  return data;
}

export async function listExams(): Promise<ExamSummary[]> {
  const { data } = await httpClient.get<ExamSummary[]>("/group-sessions/exams");
  return data;
}

export async function createExam(payload: {
  course_id: string;
  title: string;
  duration_minutes: number;
  ruleset?: Record<string, unknown>;
}): Promise<ExamSummary> {
  const { data } = await httpClient.post<ExamSummary>("/group-sessions/exams", payload);
  return data;
}

export async function listStudents(search?: string, limit = 100, offset = 0): Promise<StudentSummary[]> {
  const params = new URLSearchParams();
  if (search) params.append("search", search);
  params.append("limit", String(limit));
  params.append("offset", String(offset));
  const { data } = await httpClient.get<StudentSummary[]>(`/group-sessions/students?${params.toString()}`);
  return data;
}

export async function listInvigilators(activeOnly = false): Promise<InvigilatorSummary[]> {
  const { data } = await httpClient.get<InvigilatorSummary[]>(
    `/group-sessions/invigilators?active_only=${activeOnly}`
  );
  return data;
}

export async function checkConflicts(payload: {
  scheduled_start: string;
  scheduled_end: string;
  student_ids?: string[];
  invigilator_id?: string;
  exclude_session_id?: string;
}): Promise<ConflictCheckResponse> {
  const { data } = await httpClient.post<ConflictCheckResponse>(
    "/group-sessions/check-conflicts",
    payload
  );
  return data;
}

export async function createGroupSession(payload: {
  exam_id: string;
  title: string;
  primary_invigilator_id: string;
  scheduled_start: string;
  scheduled_end: string;
  student_ids: string[];
  room_location?: string;
}): Promise<GroupSessionResponse> {
  const { data } = await httpClient.post<GroupSessionResponse>(
    "/group-sessions",
    payload
  );
  return data;
}

export async function listGroupSessions(params?: {
  status?: string;
  assignment_status?: string;
  invigilator_id?: string;
  limit?: number;
  offset?: number;
}): Promise<GroupSessionResponse[]> {
  const q = new URLSearchParams();
  if (params?.status) q.append("status", params.status);
  if (params?.assignment_status) q.append("assignment_status", params.assignment_status);
  if (params?.invigilator_id) q.append("invigilator_id", params.invigilator_id);
  if (params?.limit) q.append("limit", String(params.limit));
  if (params?.offset) q.append("offset", String(params.offset));
  const { data } = await httpClient.get<GroupSessionResponse[]>(
    `/group-sessions${q.toString() ? `?${q.toString()}` : ""}`
  );
  return data;
}

export async function getGroupSession(id: string): Promise<GroupSessionResponse> {
  const { data } = await httpClient.get<GroupSessionResponse>(`/group-sessions/${id}`);
  return data;
}

export async function respondToAssignment(
  sessionId: string,
  actionOrPayload: "ACCEPT" | "DECLINE" | { action?: "ACCEPT" | "DECLINE"; status?: string; decline_reason?: string },
  declineReason?: string
): Promise<GroupSessionResponse> {
  let action: "ACCEPT" | "DECLINE" = "ACCEPT";
  let reason = declineReason;
  if (typeof actionOrPayload === "object") {
    action = (actionOrPayload.action || (actionOrPayload.status === "ACCEPTED" ? "ACCEPT" : "DECLINE")) as "ACCEPT" | "DECLINE";
    reason = actionOrPayload.decline_reason ?? declineReason;
  } else {
    action = actionOrPayload;
  }
  const { data } = await httpClient.post<GroupSessionResponse>(
    `/group-sessions/${sessionId}/respond`,
    { action, decline_reason: reason }
  );
  return data;
}

export async function reassignGroupSession(
  sessionId: string,
  newInvigilatorId: string,
  reason?: string
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.post<GroupSessionResponse>(
    `/group-sessions/${sessionId}/reassign`,
    { new_invigilator_id: newInvigilatorId, reason }
  );
  return data;
}

export async function cancelGroupSession(
  sessionId: string,
  reason?: string
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.post<GroupSessionResponse>(
    `/group-sessions/${sessionId}/cancel`,
    { reason }
  );
  return data;
}

export async function startGroupSession(
  sessionId: string,
  options?: { early_start_override?: boolean; override_reason?: string }
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.post<GroupSessionResponse>(
    `/group-sessions/${sessionId}/start`,
    options || {}
  );
  return data;
}

export async function finishGroupSession(
  sessionId: string,
  options?: { summary_notes?: string }
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.post<GroupSessionResponse>(
    `/group-sessions/${sessionId}/finish`,
    options || {}
  );
  return data;
}

export interface EnrollStudentFaceResponse {
  status: string;
  student_id: string;
  student_number: string;
  student_name: string;
  face_quality: number;
  embedding_dimensions: number;
  message: string;
}

export interface StudentFaceProfileStatus {
  enrolled: boolean;
  student_id: string;
  student_number: string;
  student_name: string;
  enrolled_at?: string;
}

export async function enrollStudentFace(
  studentId: string,
  imageBase64: string
): Promise<EnrollStudentFaceResponse> {
  const { data } = await httpClient.post<EnrollStudentFaceResponse>(
    `/group-sessions/students/${studentId}/face-enrollment`,
    { image_base64: imageBase64 }
  );
  return data;
}

export async function getStudentFaceStatus(
  studentId: string
): Promise<StudentFaceProfileStatus> {
  const { data } = await httpClient.get<StudentFaceProfileStatus>(
    `/group-sessions/students/${studentId}/face-enrollment`
  );
  return data;
}

export interface CreateAndScheduleExamPayload {
  course_id: string;
  title: string;
  scheduled_start: string;
  scheduled_end: string;
  primary_invigilator_id: string;
  student_ids: string[];
  timezone?: string;
  room_location?: string;
  ruleset?: Record<string, unknown>;
}

export async function createAndScheduleExam(
  payload: CreateAndScheduleExamPayload
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.post<GroupSessionResponse>(
    "/group-sessions/create-and-schedule",
    payload
  );
  return data;
}

export interface UpdateGroupSessionSchedulePayload {
  scheduled_start: string;
  scheduled_end: string;
  room_location?: string;
}

export async function updateGroupSessionSchedule(
  sessionId: string,
  payload: UpdateGroupSessionSchedulePayload
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.patch<GroupSessionResponse>(
    `/group-sessions/${sessionId}/schedule`,
    payload
  );
  return data;
}

export interface UpdateGroupSessionPayload {
  title?: string;
  scheduled_start?: string;
  scheduled_end?: string;
  timezone?: string;
  room_location?: string;
  primary_invigilator_id?: string;
  student_ids?: string[];
}

export async function updateGroupSession(
  sessionId: string,
  payload: UpdateGroupSessionPayload
): Promise<GroupSessionResponse> {
  const { data } = await httpClient.put<GroupSessionResponse>(
    `/group-sessions/${sessionId}`,
    payload
  );
  return data;
}




export interface UniversityBatch {
  id: string;
  batch_code: string;
  name: string;
  academic_year: string;
}

export interface UniversityProgram {
  id: string;
  program_code: string;
  name: string;
  department: string;
}

export interface UniversitySection {
  id: string;
  section_code: string;
  batch_code: string;
  program_code: string;
}

export interface UniversityRosterStudent {
  id: string;
  roll_number: string;
  full_name: string;
  email: string;
  enrollment_status: string;
  face_enrolled: boolean;
  template_count: number;
  photo_count: number;
  has_primary_frontal: boolean;
}

export interface UniversityRosterResponse {
  batch_code: string;
  program_code: string;
  section_code: string;
  total_students: number;
  face_enrolled_count: number;
  pending_count: number;
  students: UniversityRosterStudent[];
}

export async function listUniversityBatches(): Promise<UniversityBatch[]> {
  const { data } = await httpClient.get<UniversityBatch[]>("/university/batches");
  return data;
}

export async function listUniversityPrograms(): Promise<UniversityProgram[]> {
  const { data } = await httpClient.get<UniversityProgram[]>("/university/programs");
  return data;
}

export async function listUniversitySections(
  batchCode?: string,
  programCode?: string
): Promise<UniversitySection[]> {
  const params: Record<string, string> = {};
  if (batchCode) params.batch_code = batchCode;
  if (programCode) params.program_code = programCode;
  const { data } = await httpClient.get<UniversitySection[]>("/university/sections", { params });
  return data;
}

export async function getUniversityRoster(
  batch: string,
  program: string,
  section: string
): Promise<UniversityRosterResponse> {
  const { data } = await httpClient.get<UniversityRosterResponse>("/university/roster", {
    params: { batch, program, section },
  });
  return data;
}

export interface StudentAttendanceItem {
  attendance_id: string;
  student_id: string;
  student_name: string;
  canonical_roll_number: string;
  university_student_uuid?: string | null;
  attendance_status:
    | "NOT_STARTED"
    | "PENDING_VERIFICATION"
    | "PRESENT"
    | "ABSENT"
    | "REVIEW_REQUIRED"
    | "NOT_APPLICABLE";
  verification_method?: string | null;
  first_verified_at?: string | null;
  last_verified_at?: string | null;
  verification_confidence?: number | null;
  verification_observation_count: number;
  camera_source?: string | null;
  track_reference?: string | null;
  evidence_reference?: string | null;
  manually_reviewed_by?: string | null;
  manual_review_reason?: string | null;
  last_updated_at: string;
}

export interface SessionAttendanceSummary {
  session_id: string;
  session_code: string;
  exam_title: string;
  course_code: string;
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  session_status: string;
  invigilator_name?: string | null;
  batch?: string | null;
  program?: string | null;
  section?: string | null;
  total_registered: number;
  present_count: number;
  absent_count: number;
  pending_count: number;
  review_required_count: number;
  not_started_count: number;
  not_applicable_count: number;
  attendance_percentage: number;
  records: StudentAttendanceItem[];
}

export interface ManualAttendanceReviewPayload {
  student_id: string;
  new_status: "PRESENT" | "ABSENT" | "REVIEW_REQUIRED";
  reason: string;
}

export async function getSessionAttendance(
  sessionId: string
): Promise<SessionAttendanceSummary> {
  const { data } = await httpClient.get<SessionAttendanceSummary>(
    `/group-sessions/${sessionId}/attendance`
  );
  return data;
}

export async function manualReviewAttendance(
  sessionId: string,
  payload: ManualAttendanceReviewPayload
): Promise<SessionAttendanceSummary> {
  const { data } = await httpClient.post<SessionAttendanceSummary>(
    `/group-sessions/${sessionId}/attendance/manual-review`,
    payload
  );
  return data;
}

export interface CandidateRiskEvent {
  event_id: string;
  group_session_id: string;
  student_id: string;
  roll_number: string;
  track_id: number | null;
  event_type: string;
  severity: string;
  status: string;
  score_contribution: number;
  timestamp: string;
  duration_seconds: number;
  details: string;
  description?: string;
  evidence_ref?: string | null;
  evidence_snapshot?: string | null;
  signals?: Record<string, any>;
  is_persisted?: boolean;
}

export interface CandidateRiskProfile {
  student_id: string;
  roll_number: string;
  student_name?: string | null;
  track_id?: number | null;
  identity_status: string;
  attendance_status: string;
  provisional_risk_score: number;
  review_priority_band?: string;
  max_score: number;
  human_review_status: string;
  active_event_count: number;
  dismissed_event_count: number;
  resolved_event_count: number;
  event_categories: Record<string, number>;
  events: CandidateRiskEvent[];
  last_updated_at: string;
  policy_version: string;
}

export interface SessionCandidateRiskSummary {
  status: string;
  group_session_id: string;
  session_identifier: string;
  profiles: CandidateRiskProfile[];
  total_candidates: number;
  unattributed_room_observations: CandidateRiskEvent[];
  policy_version: string;
}

export async function getSessionCandidateRisk(
  sessionId: string
): Promise<SessionCandidateRiskSummary> {
  const { data } = await httpClient.get<SessionCandidateRiskSummary>(
    `/group-sessions/${sessionId}/candidate-risk`
  );
  return data;
}
