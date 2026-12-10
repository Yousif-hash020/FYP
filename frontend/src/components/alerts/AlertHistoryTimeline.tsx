import React from "react";
import { CheckCircle2, Clock, History, ShieldAlert, XCircle } from "lucide-react";
import type { AlertAuditLogEntry } from "../../services/alertsService";

export function AlertHistoryTimeline({
  history,
}: {
  history: AlertAuditLogEntry[];
}) {
  if (!history || history.length === 0) {
    return (
      <div className="p-4 text-[13px] text-[#94A3B8] border border-[#303D52] rounded-lg bg-[#101625]">
        No state transition history recorded yet.
      </div>
    );
  }

  return (
    <div className="space-y-3" aria-label="Alert audit timeline">
      <div className="flex items-center gap-2 text-[15px] font-semibold text-[#F1F5F9]">
        <History className="h-4 w-4 text-[#60A5FA]" /> Immutable Audit Trail
      </div>
      <ol className="relative border-l border-[#303D52] ml-2 space-y-4">
        {history.map((entry, idx) => (
          <li key={entry.id || idx} className="ml-4">
            <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-[#60A5FA] bg-[#0D101B]" />
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="text-[13px] font-semibold text-[#60A5FA]">
                {entry.new_status}
              </span>
              {entry.previous_status && (
                <span className="text-[13px] text-[#94A3B8]">
                  (from {entry.previous_status})
                </span>
              )}
              <span className="text-[13px] text-[#94A3B8] flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {new Date(entry.created_at).toLocaleString()}
              </span>
            </div>
            <div className="text-[13px] text-[#B8C4D6] mt-1">
              Actor: <span className="text-[#F1F5F9] font-medium">{entry.actor_name || "System"}</span>{" "}
              {entry.actor_role && (
                <span className="text-[#94A3B8]">({entry.actor_role})</span>
              )}
            </div>
            {entry.notes && (
              <p className="text-sm text-[#F1F5F9] mt-1.5 bg-[#101625] border border-[#303D52] p-2.5 rounded-lg">
                {entry.notes}
              </p>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
