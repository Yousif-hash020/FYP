import { httpClient, type ApiErrorEnvelope } from "./httpClient";

export interface InvigilatorProfile {
  id: string;
  invigilator_id: string | null;
  institution_id: string;
  staff_number: string;
  email: string;
  full_name: string;
  department: string | null;
  role: string;
  status: "INVITED" | "PENDING_ACTIVATION" | "ACTIVE" | "DISABLED" | "SUSPENDED";
  assigned_sessions_count: number;
  created_at: string;
  updated_at: string;
}

export interface InvigilatorPage {
  items: InvigilatorProfile[];
  total: number;
  offset: number;
  limit: number;
}

export interface CreateInvigilatorPayload {
  full_name: string;
  email: string;
  password?: string;
  staff_number?: string;
  department?: string;
}

export interface UpdateInvigilatorPayload {
  full_name?: string;
  department?: string;
  staff_number?: string;
}

export interface InvitationDetails {
  email: string;
  full_name: string;
  institution_id: string;
  expires_at: string;
  status: string;
}

export interface AssignedSessionRef {
  id: string;
  session_code: string;
  title: string;
  exam_id: string;
  exam_title: string;
  course_code: string;
  type: "group" | "individual";
  status: string;
  student_name?: string;
  student_number?: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  duration_minutes: number;
}

export async function listInvigilators(
  offset: number = 0,
  limit: number = 50,
  search?: string
): Promise<InvigilatorPage> {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  if (search && search.trim()) {
    params.set("search", search.trim());
  }
  const res = await httpClient.get<InvigilatorPage>(`/invigilators?${params.toString()}`);
  return res.data;
}

export async function createInvigilator(
  data: CreateInvigilatorPayload
): Promise<{ profile: InvigilatorProfile; message: string; invitation_token?: string }> {
  const res = await httpClient.post("/invigilators", data);
  return res.data;
}

export async function reinviteInvigilator(
  invigilatorId: string
): Promise<{ profile: InvigilatorProfile; message: string; invitation_token?: string }> {
  const res = await httpClient.post(`/invigilators/${invigilatorId}/reinvite`);
  return res.data;
}

export async function getInvigilator(invigilatorId: string): Promise<InvigilatorProfile> {
  const res = await httpClient.get<InvigilatorProfile>(`/invigilators/${invigilatorId}`);
  return res.data;
}

export async function updateInvigilator(
  invigilatorId: string,
  data: UpdateInvigilatorPayload
): Promise<InvigilatorProfile> {
  const res = await httpClient.patch<InvigilatorProfile>(`/invigilators/${invigilatorId}`, data);
  return res.data;
}

export async function setInvigilatorStatus(
  invigilatorId: string,
  status: "ACTIVE" | "DISABLED" | "SUSPENDED"
): Promise<InvigilatorProfile> {
  const res = await httpClient.post<InvigilatorProfile>(`/invigilators/${invigilatorId}/status`, { status });
  return res.data;
}

export async function getAssignedSessions(invigilatorId: string): Promise<AssignedSessionRef[]> {
  const res = await httpClient.get<AssignedSessionRef[]>(`/invigilators/${invigilatorId}/sessions`);
  return res.data;
}

export async function getInvitationDetails(token: string): Promise<InvitationDetails> {
  const res = await httpClient.get<InvitationDetails>(`/invigilators/invitation/${encodeURIComponent(token)}`);
  return res.data;
}

export async function acceptInvitation(
  token: string,
  password: string
): Promise<InvigilatorProfile> {
  const res = await httpClient.post<InvigilatorProfile>("/invigilators/accept-invitation", {
    token,
    password,
  });
  return res.data;
}

export async function changePassword(
  currentPassword: string,
  newPassword: string
): Promise<{ status: string; message: string }> {
  const res = await httpClient.post<{ status: string; message: string }>("/invigilators/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  });
  return res.data;
}
