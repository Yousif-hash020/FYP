import React, { useEffect, useMemo, useState } from "react";
import {
  BellRing,
  CheckCircle2,
  Lock,
  Search,
  XCircle,
} from "lucide-react";
import {
  getAlertDetails,
  type InvigilatorAlert,
} from "../../services/alertsService";
import { apiErrorMessage } from "../../services/httpClient";
import { ViewportDrawer } from "../ui/ViewportOverlay";
import { SeverityBadge, SourceBadge, StatusBadge } from "./AlertBadge";
import { AlertEvidenceList, extractAlertEvidence } from "./AlertEvidenceViewer";
import { AlertHistoryTimeline } from "./AlertHistoryTimeline";

function formatTimestamp(value?: string | null): string {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Time unavailable" : date.toLocaleString();
}

export function AlertInvestigationDrawer({
  alert,
  actionBusy,
  returnFocusTo,
  onSyncAlert,
  onAcknowledge,
  onStartInvestigation,
  onAddNote,
  onOpenResolve,
  onOpenDismiss,
  onClose,
}: {
  alert: InvigilatorAlert;
  actionBusy: boolean;
  returnFocusTo?: HTMLElement | null;
  onSyncAlert: (updated: InvigilatorAlert) => void;
  onAcknowledge: (alert: InvigilatorAlert) => Promise<void>;
  onStartInvestigation: (alert: InvigilatorAlert, notes?: string) => Promise<void>;
  onAddNote: (alert: InvigilatorAlert, notes: string) => Promise<void>;
  onOpenResolve: (alert: InvigilatorAlert, triggerEl?: HTMLElement | null) => void;
  onOpenDismiss: (alert: InvigilatorAlert, triggerEl?: HTMLElement | null) => void;
  onClose: () => void;
}) {
  const [notesInput, setNotesInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setNotesInput("");
    setError("");
    let cancelled = false;
    setDetailsLoading(true);
    getAlertDetails(alert.id)
      .then((details) => {
        if (!cancelled) {
          onSyncAlert(details);
        }
      })
      .catch(() => {
        // Retain current alert summary if background hydration fails
      })
      .finally(() => {
        if (!cancelled) setDetailsLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // Only re-fetch when inspecting a different alert ID
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alert.id]);

  const isTerminal = alert.status === "RESOLVED" || alert.status === "DISMISSED";
  const isNew = alert.status === "NEW" || alert.status === "UNACKNOWLEDGED";
  const isUnderReview = alert.status === "UNDER_REVIEW";

  const evidenceList = useMemo(() => extractAlertEvidence(alert), [alert]);
  const hasUnsavedChanges = !submitting && notesInput.trim().length > 0;

  const handleInvestigationSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isUnderReview && !notesInput.trim()) {
      setError("Please provide an objective investigation note.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      if (isUnderReview) {
        await onAddNote(alert, notesInput.trim());
      } else {
        await onStartInvestigation(alert, notesInput.trim() || undefined);
      }
      setNotesInput("");
    } catch (cause) {
      setError(apiErrorMessage(cause));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ViewportDrawer
      title={alert.title}
      ariaLabel={`Investigate ${alert.title}`}
      closeLabel="Close investigation drawer"
      icon={<Search className="h-5 w-5 text-[#60A5FA]" />}
      hasUnsavedChanges={hasUnsavedChanges}
      returnFocusTo={returnFocusTo}
      onClose={onClose}
      subtitle={
        <div className="flex flex-wrap items-center gap-2 mt-1">
          <SeverityBadge severity={alert.severity} />
          <StatusBadge status={alert.status} />
          <SourceBadge source={alert.source} />
          {(alert.occurrence_count || 1) > 1 && (
            <span className="np-badge np-badge-warning">
              {alert.occurrence_count}x Repeated
            </span>
          )}
        </div>
      }
      footer={({ requestClose }) => (
        <>
          <div className="flex flex-wrap items-center gap-2">
            {!isTerminal && isNew && (
              <button
                type="button"
                disabled={actionBusy || submitting}
                onClick={() => void onAcknowledge(alert)}
                className="np-btn np-btn-sm np-btn-secondary"
              >
                <BellRing aria-hidden className="h-4 w-4 text-[#60A5FA]" /> Acknowledge
              </button>
            )}
            {!isTerminal && (
              <button
                type="button"
                disabled={actionBusy || submitting}
                onClick={(e) => onOpenResolve(alert, e.currentTarget)}
                className="np-btn np-btn-sm bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
              >
                <CheckCircle2 aria-hidden className="h-4 w-4" /> Resolve
              </button>
            )}
            {!isTerminal && (
              <button
                type="button"
                disabled={actionBusy || submitting}
                onClick={(e) => onOpenDismiss(alert, e.currentTarget)}
                className="np-btn np-btn-sm np-btn-secondary"
              >
                <XCircle aria-hidden className="h-4 w-4 text-[#F87171]" /> Dismiss
              </button>
            )}
          </div>
          <button
            type="button"
            onClick={requestClose}
            className="np-btn np-btn-sm np-btn-secondary ml-auto"
          >
            Close
          </button>
        </>
      )}
    >
      {/* Alert Details & Metadata */}
      <section className="space-y-3 rounded-lg border border-[#303D52] bg-[#101625] p-4">
        <p className="text-sm text-[#F1F5F9] leading-relaxed">{alert.message}</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2 border-t border-[#303D52] text-[13px] text-[#B8C4D6]">
          <div>
            <span className="text-[#94A3B8]">Student:</span>{" "}
            <span className="text-[#F1F5F9] font-medium">
              {alert.student_name
                ? `${alert.student_name} (${alert.student_number || alert.student_id})`
                : alert.student_number || alert.student_id || "Room Observation (Unassigned)"}
            </span>
          </div>
          <div>
            <span className="text-[#94A3B8]">Observed:</span>{" "}
            <span className="text-[#F1F5F9]">{formatTimestamp(alert.created_at)}</span>
          </div>
          <div className="sm:col-span-2">
            <span className="text-[#94A3B8]">Attempt ID:</span>{" "}
            <span className="font-mono text-[#F1F5F9] break-all">{alert.attempt_id}</span>
          </div>
          <div>
            <span className="text-[#94A3B8]">Alert Type:</span>{" "}
            <span className="font-mono text-[#F1F5F9]">{alert.alert_type}</span>
          </div>
          {alert.confidence !== undefined && alert.confidence !== null && (
            <div>
              <span className="text-[#94A3B8]">Confidence:</span>{" "}
              <span className="text-[#F1F5F9] font-semibold">
                {(alert.confidence * 100).toFixed(0)}%
              </span>
            </div>
          )}
        </div>

        {alert.resolution_notes && (
          <div className="pt-2 border-t border-[#303D52] text-[13px]">
            <span className="text-[#34D399] font-semibold">Resolution Findings:</span>{" "}
            <span className="text-[#F1F5F9]">{alert.resolution_notes}</span>
          </div>
        )}

        {alert.dismissal_reason && (
          <div className="pt-2 border-t border-[#303D52] text-[13px]">
            <span className="text-[#94A3B8] font-semibold">Dismissal Reason:</span>{" "}
            <span className="text-[#F1F5F9]">{alert.dismissal_reason}</span>
          </div>
        )}

        {alert.payload && Object.keys(alert.payload).length > 0 && (
          <details className="text-[13px] pt-1">
            <summary className="cursor-pointer text-[#60A5FA] hover:text-[#93C5FD] font-medium">
              View alert telemetry payload
            </summary>
            <pre className="mt-2 p-3 bg-[#0D101B] border border-[#303D52] rounded-md text-[#B8C4D6] overflow-x-auto text-xs font-mono">
              {JSON.stringify(alert.payload, null, 2)}
            </pre>
          </details>
        )}
      </section>

      {/* Investigation Controls */}
      {!isTerminal && (
        <section className="space-y-3 rounded-lg border border-[#303D52] bg-[#101625] p-4">
          <h3 className="text-[15px] font-semibold text-[#F1F5F9]">
            {isUnderReview
              ? "Active Investigation — Append Review Note"
              : "Initiate Formal Investigation"}
          </h3>
          <form onSubmit={handleInvestigationSubmit} className="space-y-3">
            <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
              {isUnderReview ? "Investigation Note" : "Investigation Notes / Plan"}
              <textarea
                required={isUnderReview}
                rows={3}
                className="np-textarea"
                placeholder="Record detailed objective observations or findings..."
                value={notesInput}
                onChange={(e) => setNotesInput(e.target.value)}
              />
            </label>

            {error && (
              <p
                role="alert"
                className="text-sm text-[#F87171] bg-[#F87171]/15 p-3 rounded-lg border border-[#F87171]/40"
              >
                {error}
              </p>
            )}

            <div className="flex flex-wrap justify-end gap-2">
              <button
                type="submit"
                disabled={submitting || actionBusy}
                className="np-btn np-btn-primary font-semibold"
              >
                {submitting
                  ? "Processing…"
                  : isUnderReview
                    ? "Save Note"
                    : "Start Investigation"}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Associated Evidence */}
      <section className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-[15px] font-semibold text-[#F1F5F9] flex items-center gap-2">
            <Lock className="h-4 w-4 text-[#FBBF24]" />
            Associated Evidence ({evidenceList.length})
          </h3>
          {detailsLoading && (
            <span className="text-[12px] text-[#94A3B8]">Syncing details…</span>
          )}
        </div>
        <AlertEvidenceList evidenceList={evidenceList} />
      </section>

      {/* Audit Trail Timeline */}
      <section className="pt-2 border-t border-[#303D52]">
        <AlertHistoryTimeline history={alert.history || []} />
      </section>
    </ViewportDrawer>
  );
}
