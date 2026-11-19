import React, { useState } from "react";
import { CheckCircle2, Search, X, XCircle } from "lucide-react";
import type { InvigilatorAlert } from "../../services/alertsService";

export type ActionType = "REVIEW" | "RESOLVE" | "DISMISS" | "NOTE";

export function AlertActionModal({
  alert,
  actionType,
  onConfirm,
  onClose,
}: {
  alert: InvigilatorAlert;
  actionType: ActionType;
  onConfirm: (reasonOrNotes: string, secondaryNotes?: string) => Promise<void>;
  onClose: () => void;
}) {
  const [primaryInput, setPrimaryInput] = useState("");
  const [secondaryInput, setSecondaryInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const titles: Record<ActionType, { title: string; primaryLabel: string; buttonText: string }> = {
    REVIEW: {
      title: "Initiate Formal Investigation",
      primaryLabel: "Investigation Notes / Plan",
      buttonText: "Start Investigation",
    },
    RESOLVE: {
      title: "Resolve Proctoring Alert",
      primaryLabel: "Documented Resolution Reason / Findings",
      buttonText: "Resolve Alert",
    },
    DISMISS: {
      title: "Dismiss Proctoring Alert",
      primaryLabel: "Dismissal Reason (e.g. Benign Behavior / False Trigger)",
      buttonText: "Dismiss Alert",
    },
    NOTE: {
      title: "Append Review Note",
      primaryLabel: "Investigation Note",
      buttonText: "Save Note",
    },
  };

  const config = titles[actionType];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (actionType !== "REVIEW" && !primaryInput.trim()) {
      setError("Please provide an objective justification.");
      return;
    }

    setLoading(true);
    setError("");
    try {
      await onConfirm(primaryInput.trim(), secondaryInput.trim() || undefined);
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Action failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={config.title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4"
    >
      <div className="glass-panel w-full max-w-md border border-white/20 bg-zinc-950 p-6 space-y-4 shadow-2xl">
        <header className="flex items-center justify-between border-b border-white/10 pb-3">
          <h2 className="text-base font-bold uppercase tracking-wider text-white">
            {config.title}
          </h2>
          <button
            onClick={onClose}
            className="p-1 hover:bg-white/10 rounded-sm text-white/70 hover:text-white"
            aria-label="Close action modal"
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        <div className="text-xs text-white/70 space-y-1 bg-white/5 border border-white/10 p-3">
          <div className="font-semibold text-white">{alert.title}</div>
          <div>Student: {alert.student_number || alert.student_id}</div>
          <div>Current Status: <span className="uppercase text-cyan-300">{alert.status}</span></div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <label className="block space-y-1 text-xs text-white/80">
            {config.primaryLabel}
            <textarea
              required={actionType !== "REVIEW"}
              rows={3}
              className="w-full bg-black border border-white/20 p-2 text-white text-xs"
              placeholder="Record detailed objective observations or findings..."
              value={primaryInput}
              onChange={(e) => setPrimaryInput(e.target.value)}
            />
          </label>

          {(actionType === "RESOLVE" || actionType === "DISMISS") && (
            <label className="block space-y-1 text-xs text-white/80">
              Additional Review Notes (Optional)
              <input
                className="w-full bg-black border border-white/20 p-2 text-white text-xs"
                placeholder="Supplementary notes for audit trail"
                value={secondaryInput}
                onChange={(e) => setSecondaryInput(e.target.value)}
              />
            </label>
          )}

          {error && <p className="text-xs text-red-300 bg-red-950/50 p-2 border border-red-800">{error}</p>}

          <footer className="flex justify-end gap-2 pt-2 border-t border-white/10">
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              className="border border-white/20 px-3 py-1.5 text-xs hover:bg-white/10 text-white"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className={`border px-4 py-1.5 text-xs font-semibold disabled:opacity-50 ${
                actionType === "RESOLVE"
                  ? "border-emerald-500 bg-emerald-950/70 text-emerald-200 hover:bg-emerald-900/60"
                  : actionType === "DISMISS"
                  ? "border-zinc-500 bg-zinc-900 text-zinc-300 hover:bg-zinc-800"
                  : "border-purple-500 bg-purple-950/70 text-purple-200 hover:bg-purple-900/60"
              }`}
            >
              {loading ? "Processing…" : config.buttonText}
            </button>
          </footer>
        </form>
      </div>
    </div>
  );
}
