import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type FrameObservation = components["schemas"]["FrameObservation"];

export async function latestObservation(
  attemptId: string,
  signal: AbortSignal,
): Promise<FrameObservation | null> {
  const { data } = await httpClient.get<FrameObservation[]>(
    `/observations/attempts/${encodeURIComponent(attemptId)}`,
    { params: { limit: 1, latest: true, source: "camera", worker_only: true }, signal },
  );
  return data[0] ?? null;
}
