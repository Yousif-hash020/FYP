import React from "react";
import type { AlertSeverity, AlertSource, AlertStatus } from "../../services/alertsService";

export function SeverityBadge({ severity }: { severity: AlertSeverity }) {
  const styles: Record<AlertSeverity, string> = {
    CRITICAL: "np-badge np-badge-danger font-bold",
    HIGH: "np-badge np-badge-warning font-semibold",
    MEDIUM: "np-badge bg-[#FBBF24]/10 border-[#FBBF24]/35 text-[#FBBF24]",
    LOW: "np-badge np-badge-info",
    INFO: "np-badge np-badge-neutral",
  };

  return (
    <span
      data-testid={`badge-severity-${severity.toLowerCase()}`}
      className={styles[severity] || styles.INFO}
    >
      {severity}
    </span>
  );
}

export function StatusBadge({ status }: { status: AlertStatus }) {
  const styles: Record<string, string> = {
    NEW: "np-badge np-badge-info",
    UNACKNOWLEDGED: "np-badge np-badge-info",
    ACKNOWLEDGED: "np-badge np-badge-warning",
    UNDER_REVIEW: "np-badge bg-[#818CF8]/15 border-[#818CF8]/45 text-[#A5B4FC]",
    RESOLVED: "np-badge np-badge-success",
    DISMISSED: "np-badge np-badge-neutral",
  };

  return (
    <span
      data-testid={`badge-status-${status.toLowerCase()}`}
      className={styles[status] || styles.NEW}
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
      className={`np-badge ${
        isManual
          ? "bg-[#818CF8]/15 border-[#818CF8]/45 text-[#A5B4FC]"
          : "np-badge-info"
      }`}
    >
      {isManual ? "Proctor Manual" : "Face AI Telemetry"}
    </span>
  );
}
