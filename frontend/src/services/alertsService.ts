import { httpClient } from "./httpClient";

export type AlertSeverity = "INFO" | "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type AlertStatus =
  | "NEW"
  | "UNACKNOWLEDGED"
  | "ACKNOWLEDGED"
  | "UNDER_REVIEW"
  | "RESOLVED"
  | "DISMISSED";
export type AlertSource = "AI" | "MANUAL";

export type AlertEvidence = {
  id: string;
  alert_id: string;
  evidence_type: "FRAME" | "VIDEO_CLIP" | "METADATA" | string;
  storage_ref: string;
  media_url?: string | null;
  confidence?: number | null;
  metadata?: Record<string, unknown>;
  captured_at: string;
};

export type AlertAuditLogEntry = {
  id: string;
  alert_id: string;
  previous_status?: string | null;
  new_status: string;
  actor_id?: string | null;
  actor_name?: string | null;
  actor_role?: string | null;
  notes?: string | null;
  created_at: string;
};

export type InvigilatorAlert = {
  id: string;
  institution_id: string;
  exam_id: string;
  attempt_id: string;
  student_id: string;
  group_session_id?: string | null;
  student_name?: string | null;
  student_number?: string | null;
  severity: AlertSeverity;
  alert_type: string;
  source?: AlertSource;
  title: string;
  message: string;
  confidence?: number | null;
  payload?: Record<string, unknown>;
  evidence_data?: Record<string, unknown> | null;
  occurrence_count?: number;
  last_occurred_at?: string | null;
  status: AlertStatus;
  requires_action: boolean;
  created_at?: string;
  acknowledged_at?: string | null;
  acknowledged_by?: string | null;
  review_started_at?: string | null;
  reviewed_by?: string | null;
  resolved_at?: string | null;
  resolved_by?: string | null;
  resolution_notes?: string | null;
  dismissal_reason?: string | null;
  history?: AlertAuditLogEntry[];
  evidence_refs?: AlertEvidence[];
};

export type AlertFilters = {
  examId?: string;
  exam_id?: string;
  groupSessionId?: string;
  group_session_id?: string;
  studentId?: string;
  student_id?: string;
  status?: AlertStatus;
  severity?: AlertSeverity;
  source?: AlertSource;
  alertType?: string;
  alert_type?: string;
  since?: string;
  limit?: number;
};

export type CreateManualAlertRequest = {
  group_session_id?: string | null;
  exam_id?: string | null;
  attempt_id?: string | null;
  student_id: string;
  severity?: AlertSeverity;
  alert_type?: string;
  title: string;
  message: string;
  evidence_ref?: string | null;
  notes?: string | null;
  requires_action?: boolean;
};

export type AlertStats = {
  total_alerts: number;
  new_alerts: number;
  acknowledged_alerts: number;
  under_review_alerts: number;
  resolved_alerts: number;
  dismissed_alerts: number;
  critical_severity_count: number;
  high_severity_count: number;
  medium_severity_count: number;
  low_severity_count: number;
  ai_source_count: number;
  manual_source_count: number;
};

async function getCsrfToken(): Promise<string> {
  const { data: csrf } = await httpClient.get<{ csrf_token: string }>(
    "/auth/csrf",
  );
  return csrf.csrf_token;
}

const examPath = (examId: string) =>
  `/alerts/exams/${encodeURIComponent(examId)}`;

/**
 * List alerts. Supports legacy examId parameter or generalized filter object.
 */
export async function listAlerts(
  examIdOrFilters?: string | AlertFilters,
  filters: AlertFilters = {},
): Promise<InvigilatorAlert[]> {
  if (typeof examIdOrFilters === "string") {
    return (
      await httpClient.get<InvigilatorAlert[]>(examPath(examIdOrFilters), {
        params: filters,
      })
    ).data;
  }

  const rawParams = (examIdOrFilters || {}) as Record<string, any>;
  const queryParams: Record<string, any> = { ...rawParams };
  if (queryParams.groupSessionId && !queryParams.group_session_id) {
    queryParams.group_session_id = queryParams.groupSessionId;
  }
  if (queryParams.group_session_id && !queryParams.groupSessionId) {
    queryParams.groupSessionId = queryParams.group_session_id;
  }
  return (
    await httpClient.get<InvigilatorAlert[]>("/alerts", {
      params: queryParams,
    })
  ).data;
}

export async function getAlertDetails(
  alertId: string,
): Promise<InvigilatorAlert> {
  return (
    await httpClient.get<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}`,
    )
  ).data;
}

export async function createManualAlert(
  request: CreateManualAlertRequest,
): Promise<InvigilatorAlert> {
  const csrfToken = await getCsrfToken();
  return (
    await httpClient.post<InvigilatorAlert>("/alerts/manual", request, {
      headers: { "X-CSRF-Token": csrfToken },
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
  const csrfToken = await getCsrfToken();
  return (
    await httpClient.post<InvigilatorAlert>(
      examPath(examId),
      payload,
      { headers: { "X-CSRF-Token": csrfToken } },
    )
  ).data;
}

export async function acknowledgeAlert(
  alertId: string,
  dismiss = false,
  notes?: string,
): Promise<InvigilatorAlert> {
  const csrfToken = await getCsrfToken();
  const payload: { dismiss: boolean; notes?: string } = { dismiss };
  if (notes) payload.notes = notes;

  return (
    await httpClient.post<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}/acknowledge`,
      payload,
      { headers: { "X-CSRF-Token": csrfToken } },
    )
  ).data;
}

export async function startAlertReview(
  alertId: string,
  notes?: string,
): Promise<InvigilatorAlert> {
  const csrfToken = await getCsrfToken();
  return (
    await httpClient.post<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}/review`,
      { notes },
      { headers: { "X-CSRF-Token": csrfToken } },
    )
  ).data;
}

export async function resolveAlert(
  alertId: string,
  resolutionReason: string,
  notes?: string,
): Promise<InvigilatorAlert> {
  const csrfToken = await getCsrfToken();
  return (
    await httpClient.post<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}/resolve`,
      { resolution_reason: resolutionReason, notes },
      { headers: { "X-CSRF-Token": csrfToken } },
    )
  ).data;
}

export async function dismissAlert(
  alertId: string,
  dismissalReason: string,
  notes?: string,
): Promise<InvigilatorAlert> {
  const csrfToken = await getCsrfToken();
  return (
    await httpClient.post<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}/dismiss`,
      { dismissal_reason: dismissalReason, notes },
      { headers: { "X-CSRF-Token": csrfToken } },
    )
  ).data;
}

export async function addReviewNote(
  alertId: string,
  notes: string,
): Promise<InvigilatorAlert> {
  const csrfToken = await getCsrfToken();
  return (
    await httpClient.post<InvigilatorAlert>(
      `/alerts/${encodeURIComponent(alertId)}/notes`,
      { notes },
      { headers: { "X-CSRF-Token": csrfToken } },
    )
  ).data;
}

export async function getAlertHistory(
  alertId: string,
): Promise<AlertAuditLogEntry[]> {
  return (
    await httpClient.get<AlertAuditLogEntry[]>(
      `/alerts/${encodeURIComponent(alertId)}/history`,
    )
  ).data;
}

export async function getAlertEvidence(
  alertId: string,
): Promise<AlertEvidence[]> {
  return (
    await httpClient.get<AlertEvidence[]>(
      `/alerts/${encodeURIComponent(alertId)}/evidence`,
    )
  ).data;
}

export async function getAlertStats(params?: {
  examId?: string;
  groupSessionId?: string;
}): Promise<AlertStats> {
  return (
    await httpClient.get<AlertStats>("/alerts/stats", {
      params,
    })
  ).data;
}

export function subscribeToAlerts(
  examIdOrOptions: string | { examId?: string; groupSessionId?: string },
  onAlert: (alert: InvigilatorAlert) => void,
  onError: () => void,
  onOpen: () => void,
): () => void {
  let relativeUrl: string;

  if (typeof examIdOrOptions === "string") {
    relativeUrl = httpClient.getUri({
      url: `${examPath(examIdOrOptions)}/stream`,
    });
  } else {
    const params = new URLSearchParams();
    if (examIdOrOptions.examId) params.set("exam_id", examIdOrOptions.examId);
    if (examIdOrOptions.groupSessionId) {
      params.set("group_session_id", examIdOrOptions.groupSessionId);
    }
    relativeUrl = httpClient.getUri({
      url: `/alerts/stream?${params.toString()}`,
    });
  }

  const url = new URL(relativeUrl, window.location.origin);
  const source = new EventSource(url, { withCredentials: true });

  source.addEventListener("alert", (event) => {
    try {
      onAlert(
        JSON.parse((event as MessageEvent<string>).data) as InvigilatorAlert,
      );
    } catch {
      onError();
    }
  });

  source.onopen = onOpen;
  source.onerror = onError;
  return () => source.close();
}
