import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type InvigilatorAlert = components["schemas"]["InvigilatorAlert"];
export type AlertStatus = InvigilatorAlert["status"];
export type AlertSeverity = InvigilatorAlert["severity"];

export type AlertFilters = {
  status?: AlertStatus;
  severity?: AlertSeverity;
  limit?: number;
};

const examPath = (examId: string) =>
  `/alerts/exams/${encodeURIComponent(examId)}`;

export async function listAlerts(
  examId: string,
  filters: AlertFilters = {},
): Promise<InvigilatorAlert[]> {
  return (
    await httpClient.get<InvigilatorAlert[]>(examPath(examId), {
      params: filters,
    })
  ).data;
}

export async function createAlert(
  examId: string,
  payload: {
    attempt_id: string;
    alert_type: "TEMPORAL_SIGNAL" | "INCIDENT_FLAG" | "CONTINUITY_GAP" | "MANUAL_PROCTOR_DISPATCH";
    severity?: AlertSeverity;
    title: string;
    message: string;
    payload?: Record<string, unknown>;
  },
): Promise<InvigilatorAlert> {
  const { data: csrf } = await httpClient.get<{ csrf_token: string }>(
    "/auth/csrf",
  );
  return (
    await httpClient.post<InvigilatorAlert>(
      examPath(examId),
      payload,
      { headers: { "X-CSRF-Token": csrf.csrf_token } },
    )
  ).data;
}

export async function acknowledgeAlert(
  alertId: string,
  dismiss = false,
  notes?: string,
): Promise<InvigilatorAlert> {
  const { data: csrf } = await httpClient.get<{ csrf_token: string }>(
    "/auth/csrf",
  );
  const body: { dismiss: boolean; notes?: string } = { dismiss };
  if (notes) body.notes = notes;
  return (
    await httpClient.post<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}/acknowledge`,
      body,
      { headers: { "X-CSRF-Token": csrf.csrf_token } },
    )
  ).data;
}

export function subscribeToAlerts(
  examId: string,
  onAlert: (alert: InvigilatorAlert) => void,
  onError: () => void,
  onOpen: () => void,
): () => void {
  const relativeUrl = httpClient.getUri({
    url: `${examPath(examId)}/stream`,
  });
  const url = new URL(relativeUrl, window.location.origin);
  const source = new EventSource(url, { withCredentials: true });
  source.addEventListener("alert", (event) => {
    try {
      onAlert(JSON.parse((event as MessageEvent<string>).data) as InvigilatorAlert);
    } catch {
      onError();
    }
  });
  source.onopen = onOpen;
  source.onerror = onError;
  return () => source.close();
}
