import type { components } from "./generated/api";
import { httpClient } from "./httpClient";

export type Recording = components["schemas"]["Recording"];
export type Segment = components["schemas"]["EvidenceSegment"];
export type Notice = components["schemas"]["RecordingNotice"];
export type Replay = components["schemas"]["ReplayGrant"];
const endpoint = (id: string) =>
  `/evidence/recordings/${encodeURIComponent(id)}`;
async function post<T>(path: string, body: unknown): Promise<T> {
  const csrf = (await httpClient.get<{ csrf_token: string }>("/auth/csrf")).data
    .csrf_token;
  return (
    await httpClient.post<T>(path, body, { headers: { "X-CSRF-Token": csrf } })
  ).data;
}
export async function recording(id: string): Promise<Recording> {
  return (await httpClient.get<Recording>(endpoint(id))).data;
}
export async function recordingList(
  attemptId: string,
  examId: string,
): Promise<Recording[]> {
  return (
    await httpClient.get<{ items: Recording[] }>(
      `/evidence/attempts/${encodeURIComponent(attemptId)}/recordings`,
      { params: { exam_id: examId } },
    )
  ).data.items;
}
export async function recordingStatus(attemptId: string): Promise<Notice[]> {
  return (
    await httpClient.get<Notice[]>(
      `/evidence/attempts/${encodeURIComponent(attemptId)}/recording-status`,
    )
  ).data;
}
export function startRecording(
  attemptId: string,
  policyVersion: number,
  source: Recording["source"],
): Promise<Recording> {
  return post(
    `/evidence/attempts/${encodeURIComponent(attemptId)}/recordings`,
    {
      command_id: crypto.randomUUID(),
      policy_version: policyVersion,
      source,
      duration_seconds: 20,
    },
  );
}
export function recordingCommand(
  row: Recording,
  action: "stop" | "hold" | "delete",
  held?: boolean,
): Promise<Recording> {
  return post(`${endpoint(row.id)}/${action}`, {
    command_id: crypto.randomUUID(),
    expected_revision: row.revision,
    ...(action === "hold" ? { held } : {}),
  });
}
export async function evidenceSegments(id: string): Promise<Segment[]> {
  return (await httpClient.get<Segment[]>(`${endpoint(id)}/segments`)).data;
}
export function replaySegment(
  recordingId: string,
  segmentId: string,
): Promise<Replay> {
  return post(
    `${endpoint(recordingId)}/segments/${encodeURIComponent(segmentId)}/replay`,
    {},
  );
}
