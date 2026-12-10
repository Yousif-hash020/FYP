import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type EnrollmentPolicy = components["schemas"]["EnrollmentPolicy"];
export type EnrollmentView = components["schemas"]["EnrollmentView"];
export type PolicyCreate = components["schemas"]["PolicyCreate"];
export type ChoiceCommand = components["schemas"]["ChoiceCommand"];
export type EnrollmentCommand = components["schemas"]["EnrollmentCommand"];
export type AssistanceDecision = components["schemas"]["AssistanceDecision"];
export type AssistancePage = components["schemas"]["AssistancePage"];

const base = "/enrollment";
async function post<T>(path: string, body: unknown): Promise<T> {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return (
    await httpClient.post<T>(`${base}${path}`, body, {
      headers: { "X-CSRF-Token": data.csrf_token },
    })
  ).data;
}

export async function readEnrollment(): Promise<EnrollmentView> {
  return (await httpClient.get<EnrollmentView>(`${base}/me`)).data;
}
export async function readEnrollmentPolicy(): Promise<EnrollmentPolicy | null> {
  return (await httpClient.get<EnrollmentPolicy | null>(`${base}/policy`)).data;
}
export function createEnrollmentPolicy(body: PolicyCreate) {
  return post<EnrollmentPolicy>("/policies", body);
}
export function chooseEnrollment(body: ChoiceCommand) {
  return post<EnrollmentView>("/choices", body);
}
export function withdrawEnrollment(body: EnrollmentCommand) {
  return post<EnrollmentView>("/withdraw", body);
}
export function requestEnrollmentAssistance(body: EnrollmentCommand) {
  return post<EnrollmentView>("/assistance", body);
}
export async function listEnrollmentAssistance(
  offset = 0,
): Promise<AssistancePage> {
  return (
    await httpClient.get<AssistancePage>(`${base}/assistance`, {
      params: { offset, limit: 20 },
    })
  ).data;
}
export function decideEnrollmentAssistance(
  id: string,
  body: AssistanceDecision,
) {
  return post<EnrollmentView>(
    `/students/${encodeURIComponent(id)}/assistance`,
    body,
  );
}
export function deleteEnrollmentReference(id: string, body: EnrollmentCommand) {
  return post<EnrollmentView>(
    `/references/${encodeURIComponent(id)}/delete`,
    body,
  );
}
