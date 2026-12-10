import React from "react";
import { Camera, Lock, ShieldCheck } from "lucide-react";
import type { AlertEvidence, InvigilatorAlert } from "../../services/alertsService";
import { ViewportModal } from "../ui/ViewportOverlay";

export function extractAlertEvidence(alert: InvigilatorAlert): AlertEvidence[] {
  if (alert.evidence_refs && alert.evidence_refs.length > 0) {
    return alert.evidence_refs;
  }
  if (alert.evidence_data) {
    return [
      {
        id: (alert.evidence_data.id as string) || `${alert.id}-ev-0`,
        alert_id: alert.id,
        evidence_type: (alert.evidence_data.evidence_type as string) || "FRAME",
        storage_ref: (alert.evidence_data.storage_ref as string) || "local://evidence-data",
        media_url: (alert.evidence_data.media_url as string) || null,
        confidence: (alert.evidence_data.confidence as number) ?? alert.confidence ?? null,
        captured_at:
          (alert.evidence_data.captured_at as string) ||
          alert.created_at ||
          new Date().toISOString(),
        metadata: alert.evidence_data,
      },
    ];
  }
  return [];
}

export function AlertEvidenceList({ evidenceList }: { evidenceList: AlertEvidence[] }) {
  if (evidenceList.length === 0) {
    return (
      <p className="p-5 text-center text-sm text-[#94A3B8] border border-[#303D52] rounded-lg bg-[#101625]">
        No attached evidence records for this alert.
      </p>
    );
  }

  return (
    <div className="space-y-3.5">
      {evidenceList.map((item, idx) => (
        <div
          key={item.id || idx}
          className="border border-[#303D52] bg-[#101625] p-4 space-y-2.5 rounded-lg"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-[#B8C4D6]">
            <span className="flex items-center gap-1.5 font-semibold text-[#60A5FA]">
              <Camera className="h-4 w-4" /> {item.evidence_type}
            </span>
            <span>Captured: {new Date(item.captured_at).toLocaleString()}</span>
          </div>

          <div className="text-[13px] font-mono text-[#F1F5F9] bg-[#0D101B] border border-[#303D52] rounded-md p-2.5 break-all">
            Ref: {item.storage_ref}
          </div>

          {item.confidence !== undefined && item.confidence !== null && (
            <div className="text-sm text-[#B8C4D6]">
              Detection Confidence:{" "}
              <span className="font-semibold text-[#FBBF24]">
                {(item.confidence * 100).toFixed(1)}%
              </span>
            </div>
          )}

          {item.media_url && (
            <div className="pt-1">
              <span className="np-badge np-badge-success">
                <ShieldCheck className="h-3.5 w-3.5" /> Tokenized Authorized Access URL Protected
              </span>
            </div>
          )}

          {item.metadata && Object.keys(item.metadata).length > 0 && (
            <details className="text-[13px] pt-1">
              <summary className="cursor-pointer text-[#60A5FA] hover:text-[#93C5FD] font-medium">
                View sensor telemetry &amp; metadata
              </summary>
              <pre className="mt-2 p-3 bg-[#0D101B] border border-[#303D52] rounded-md text-[#B8C4D6] overflow-x-auto text-xs font-mono">
                {JSON.stringify(item.metadata, null, 2)}
              </pre>
            </details>
          )}
        </div>
      ))}
    </div>
  );
}

export function AlertEvidenceViewer({
  evidenceList,
  returnFocusTo,
  onClose,
}: {
  evidenceList: AlertEvidence[];
  returnFocusTo?: HTMLElement | null;
  onClose: () => void;
}) {
  return (
    <ViewportModal
      title={`Authorized Evidence Records (${evidenceList.length})`}
      ariaLabel="Secure Evidence Inspector"
      closeLabel="Close evidence viewer"
      icon={<Lock className="h-5 w-5 text-[#FBBF24]" />}
      maxWidthClass="max-w-2xl"
      returnFocusTo={returnFocusTo}
      onClose={onClose}
      footer={
        <button type="button" onClick={onClose} className="np-btn np-btn-secondary">
          Close
        </button>
      }
    >
      <AlertEvidenceList evidenceList={evidenceList} />
    </ViewportModal>
  );
}
