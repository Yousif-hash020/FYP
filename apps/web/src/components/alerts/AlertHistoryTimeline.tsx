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
      <div className="p-4 text-xs text-white/50 italic border border-white/10">
        No state transition history recorded yet.
      </div>
    );
  }

  return (
    <div className="space-y-3" aria-label="Alert audit timeline">
      <div className="flex items-center gap-2 text-sm font-semibold text-white/80 uppercase tracking-wider">
        <History className="h-4 w-4" /> Immutable Audit Trail
      </div>
      <ol className="relative border-l border-white/20 ml-2 space-y-4">
        {history.map((entry, idx) => (
          <li key={entry.id || idx} className="ml-4">
            <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-white/50 bg-black" />
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="text-xs font-semibold uppercase text-cyan-300">
                {entry.new_status}
              </span>
              {entry.previous_status && (
                <span className="text-xs text-white/40">
                  (from {entry.previous_status})
                </span>
              )}
              <span className="text-xs text-white/50 flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {new Date(entry.created_at).toLocaleString()}
              </span>
            </div>
            <div className="text-xs text-white/70 mt-1">
              Actor: <span className="text-white font-medium">{entry.actor_name || "System"}</span>{" "}
              {entry.actor_role && (
                <span className="text-white/40">({entry.actor_role})</span>
              )}
            </div>
            {entry.notes && (
              <p className="text-xs text-white/90 mt-1 bg-white/5 border border-white/10 p-2 rounded-sm font-mono">
                {entry.notes}
              </p>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
