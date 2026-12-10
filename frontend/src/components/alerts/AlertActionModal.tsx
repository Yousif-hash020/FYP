import React, { useId, useState } from "react";
import type { InvigilatorAlert } from "../../services/alertsService";
import { ViewportModal } from "../ui/ViewportOverlay";

export type ActionType = "REVIEW" | "RESOLVE" | "DISMISS" | "NOTE";

export function AlertActionModal({
  alert,
  actionType,
  returnFocusTo,
  onConfirm,
  onClose,
}: {
  alert: InvigilatorAlert;
  actionType: ActionType;
  returnFocusTo?: HTMLElement | null;
  onConfirm: (reasonOrNotes: string, secondaryNotes?: string) => Promise<void>;
  onClose: () => void;
}) {
  const [primaryInput, setPrimaryInput] = useState("");
  const [secondaryInput, setSecondaryInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const formId = useId();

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
  const hasUnsavedChanges =
    !loading && (primaryInput.trim().length > 0 || secondaryInput.trim().length > 0);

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
    <ViewportModal
      title={config.title}
      ariaLabel={config.title}
      closeLabel="Close action modal"
      maxWidthClass="max-w-md"
      hasUnsavedChanges={hasUnsavedChanges}
      returnFocusTo={returnFocusTo}
      onClose={onClose}
      footer={({ requestClose }) => (
        <>
          <button
            type="button"
            onClick={requestClose}
            disabled={loading}
            className="np-btn np-btn-secondary"
          >
            Cancel
          </button>
          <button
            type="submit"
            form={formId}
            disabled={loading}
            className={`np-btn font-semibold ${
              actionType === "RESOLVE"
                ? "bg-[#059669] hover:bg-[#047857] text-[#F1F5F9]"
                : actionType === "DISMISS"
                  ? "np-btn-secondary"
                  : "np-btn-primary"
            }`}
          >
            {loading ? "Processing…" : config.buttonText}
          </button>
        </>
      )}
    >
      <div className="text-[13px] text-[#B8C4D6] space-y-1.5 bg-[#101625] border border-[#303D52] rounded-lg p-3.5">
        <div className="font-semibold text-[#F1F5F9] text-sm">{alert.title}</div>
        <div>
          Student:{" "}
          <span className="text-[#F1F5F9]">{alert.student_number || alert.student_id}</span>
        </div>
        <div>
          Current Status:{" "}
          <span className="font-semibold text-[#60A5FA]">{alert.status}</span>
        </div>
      </div>

      <form id={formId} onSubmit={handleSubmit} className="space-y-4">
        <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
          {config.primaryLabel}
          <textarea
            required={actionType !== "REVIEW"}
            rows={3}
            className="np-textarea"
            placeholder="Record detailed objective observations or findings..."
            value={primaryInput}
            onChange={(e) => setPrimaryInput(e.target.value)}
          />
        </label>

        {(actionType === "RESOLVE" || actionType === "DISMISS") && (
          <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
            Additional Review Notes (Optional)
            <input
              className="np-input"
              placeholder="Supplementary notes for audit trail"
              value={secondaryInput}
              onChange={(e) => setSecondaryInput(e.target.value)}
            />
          </label>
        )}

        {error && (
          <p className="text-sm text-[#F87171] bg-[#F87171]/15 p-3 rounded-lg border border-[#F87171]/40">
            {error}
          </p>
        )}
      </form>
    </ViewportModal>
  );
}
