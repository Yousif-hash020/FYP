import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type Attempt = components["schemas"]["Attempt"];
export type StudentCommand = components["schemas"]["StudentCommand"];
export type Command = components["schemas"]["Command"];
type AttemptPage = components["schemas"]["AttemptPage"];
type ExamPage = components["schemas"]["ExamPage"];
type EventPage = components["schemas"]["EventPage"];
export type StudentAction =
  | "check_in"
  | "acknowledge"
  | "ready"
  | "start"
  | "heartbeat"
  | "disconnect"
  | "rejoin"
  | "submit";
export type StaffAction = "approve_alternative" | "recover" | "end";
const path = (id: string) => `/attempts/${encodeURIComponent(id)}`;
async function csrf() {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return { "X-CSRF-Token": data.csrf_token };
}
export async function eligibleExams(offset = 0): Promise<ExamPage> {
  return (
    await httpClient.get<ExamPage>("/attempts/eligible-exams", {
      params: { offset, limit: 20 },
    })
  ).data;
}
export async function listAttempts(
  examId?: string,
  offset = 0,
): Promise<AttemptPage> {
  return (
    await httpClient.get<AttemptPage>("/attempts", {
      params: { exam_id: examId, offset, limit: 20 },
    })
  ).data;
}
export async function readAttempt(id: string): Promise<Attempt> {
  return (await httpClient.get<Attempt>(path(id))).data;
}
export async function joinAttempt(examId: string): Promise<Attempt> {
  return (
    await httpClient.post<Attempt>(
      `/attempts/exams/${encodeURIComponent(examId)}/join`,
      {},
      { headers: await csrf() },
    )
  ).data;
}
export async function attemptHistory(
  id: string,
  offset = 0,
): Promise<EventPage> {
  return (
    await httpClient.get<EventPage>(`${path(id)}/history`, {
      params: { offset, limit: 20 },
    })
  ).data;
}
export async function studentCommand(
  id: string,
  action: StudentAction,
  body: StudentCommand,
): Promise<Attempt> {
  return (
    await httpClient.post<Attempt>(
      `${path(id)}/student-actions/${action}`,
      body,
      { headers: await csrf() },
    )
  ).data;
}
export async function staffCommand(
  id: string,
  action: StaffAction,
  body: Command,
): Promise<Attempt> {
  return (
    await httpClient.post<Attempt>(
      `${path(id)}/staff-actions/${action}`,
      body,
      { headers: await csrf() },
    )
  ).data;
}
