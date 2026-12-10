import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type LiveRequest = components["schemas"]["LiveRequest"];
export type LiveRequestBody = components["schemas"]["LiveRequestBody"];
type LiveRequestPage = components["schemas"]["LiveRequestPage"];
const path = (attemptId: string) =>
  `/attempts/${encodeURIComponent(attemptId)}/live-requests`;
async function csrf() {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return { "X-CSRF-Token": data.csrf_token };
}
export async function listLiveRequests(
  attemptId: string,
  offset = 0,
): Promise<LiveRequestPage> {
  return (
    await httpClient.get<LiveRequestPage>(path(attemptId), {
      params: { offset, limit: 20 },
    })
  ).data;
}
export async function sendLiveRequest(
  attemptId: string,
  body: LiveRequestBody,
): Promise<LiveRequest> {
  return (
    await httpClient.post<LiveRequest>(path(attemptId), body, {
      headers: await csrf(),
    })
  ).data;
}
export async function acknowledgeLiveRequest(
  attemptId: string,
  noticeId: string,
): Promise<LiveRequest> {
  return (
    await httpClient.post<LiveRequest>(
      `${path(attemptId)}/${encodeURIComponent(noticeId)}/acknowledge`,
      undefined,
      { headers: await csrf() },
    )
  ).data;
}
