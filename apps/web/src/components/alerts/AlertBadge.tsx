import React from "react";
import type { AlertSeverity, AlertSource, AlertStatus } from "../../services/alertsService";

export function SeverityBadge({ severity }: { severity: AlertSeverity }) {
  const styles: Record<AlertSeverity, string> = {
    CRITICAL: "bg-red-950 text-red-200 border-red-600 font-bold animate-pulse",
    HIGH: "bg-amber-950 text-amber-200 border-amber-600 font-semibold",
    MEDIUM: "bg-yellow-950 text-yellow-200 border-yellow-600",
    LOW: "bg-blue-950 text-blue-200 border-blue-600",
    INFO: "bg-zinc-900 text-zinc-300 border-zinc-700",
  };

  return (
    <span
      data-testid={`badge-severity-${severity.toLowerCase()}`}
      className={`inline-flex items-center border px-2 py-0.5 text-xs tracking-wider uppercase ${styles[severity] || styles.INFO}`}
    >
      {severity}
    </span>
  );
}

export function StatusBadge({ status }: { status: AlertStatus }) {
  const styles: Record<string, string> = {
    NEW: "border-cyan-500 text-cyan-200 bg-cyan-950/60",
    UNACKNOWLEDGED: "border-cyan-500 text-cyan-200 bg-cyan-950/60",
    ACKNOWLEDGED: "border-amber-500 text-amber-200 bg-amber-950/60",
    UNDER_REVIEW: "border-purple-500 text-purple-200 bg-purple-950/60",
    RESOLVED: "border-emerald-500 text-emerald-200 bg-emerald-950/60",
    DISMISSED: "border-zinc-500 text-zinc-400 bg-zinc-900/60",
  };

  return (
    <span
      data-testid={`badge-status-${status.toLowerCase()}`}
      className={`inline-flex items-center border px-2 py-0.5 text-xs tracking-wider uppercase ${styles[status] || styles.NEW}`}
    >
      {status.replaceAll("_", " ")}
    </span>
  );
}

export function SourceBadge({ source }: { source?: AlertSource }) {
  const isManual = source === "MANUAL";
  return (
    <span
      data-testid={`badge-source-${isManual ? "manual" : "ai"}`}
      className={`inline-flex items-center border px-2 py-0.5 text-xs tracking-wider uppercase ${
        isManual
          ? "border-indigo-400 text-indigo-200 bg-indigo-950/60"
          : "border-sky-400 text-sky-200 bg-sky-950/60"
      }`}
    >
      {isManual ? "Proctor Manual" : "Face AI Telemetry"}
    </span>
  );
}
