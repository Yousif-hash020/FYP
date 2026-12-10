import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type Exam = components["schemas"]["Exam"] & {
  invigilator_id?: string | null;
  invigilator_name?: string | null;
  timezone?: string | null;
  participant_count?: number | null;
};
export type MonitoringPolicy = components["schemas"]["MonitoringPolicy"];
export type ExamCreate = components["schemas"]["ExamCreate"];
export type ExamUpdate = components["schemas"]["ExamUpdate"];
type ExamPage = components["schemas"]["ExamPage"];
type ParticipantPage = components["schemas"]["ParticipantPage"];
type PolicyPage = components["schemas"]["PolicyPage"];
const path = (eid: string) => `/exams/${encodeURIComponent(eid)}`;
async function csrf() {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return { "X-CSRF-Token": data.csrf_token };
}
export async function listExams(offset = 0): Promise<ExamPage> {
  return (
    await httpClient.get<ExamPage>("/exams", { params: { offset, limit: 20 } })
  ).data;
}
export async function readExam(eid: string): Promise<Exam> {
  return (await httpClient.get<Exam>(path(eid))).data;
}
export async function createExam(body: ExamCreate): Promise<Exam> {
  return (
    await httpClient.post<Exam>("/exams", body, { headers: await csrf() })
  ).data;
}
export async function updateExam(eid: string, body: ExamUpdate): Promise<Exam> {
  return (
    await httpClient.patch<Exam>(path(eid), body, { headers: await csrf() })
  ).data;
}
export async function setPolicy(
  exam: Exam,
  policy: MonitoringPolicy,
): Promise<Exam> {
  return (
    await httpClient.put<Exam>(
      `${path(exam.id)}/policy`,
      { policy, expected_revision: exam.revision },
      { headers: await csrf() },
    )
  ).data;
}
export async function policyHistory(
  eid: string,
  offset = 0,
): Promise<PolicyPage> {
  return (
    await httpClient.get<PolicyPage>(`${path(eid)}/policies`, {
      params: { offset, limit: 20 },
    })
  ).data;
}
export async function participants(
  eid: string,
  kind: "enrollments" | "invigilators",
  offset = 0,
): Promise<ParticipantPage> {
  return (
    await httpClient.get<ParticipantPage>(`${path(eid)}/${kind}`, {
      params: { offset, limit: 20 },
    })
  ).data;
}
export async function setParticipant(
  exam: Exam,
  kind: "enrollments" | "invigilators",
  pid: string,
  remove = false,
): Promise<Exam> {
  const target = `${path(exam.id)}/${kind}/${encodeURIComponent(pid)}`;
  const body = { expected_revision: exam.revision };
  const headers = await csrf();
  return remove
    ? (await httpClient.delete<Exam>(target, { data: body, headers })).data
    : (await httpClient.put<Exam>(target, body, { headers })).data;
}
export async function enrollRoster(exam: Exam, rid: string): Promise<Exam> {
  return (
    await httpClient.post<Exam>(
      `${path(exam.id)}/roster-enrollment`,
      { roster_id: rid, expected_revision: exam.revision },
      { headers: await csrf() },
    )
  ).data;
}
export async function transitionExam(
  exam: Exam,
  action: "publish" | "close",
): Promise<Exam> {
  return (
    await httpClient.post<Exam>(
      `${path(exam.id)}/${action}`,
      { expected_revision: exam.revision },
      { headers: await csrf() },
    )
  ).data;
}
