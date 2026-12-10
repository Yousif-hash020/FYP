import React, { useId, useState } from "react";
import { ShieldAlert } from "lucide-react";
import type {
  AlertSeverity,
  CreateManualAlertRequest,
} from "../../services/alertsService";
import { ViewportModal } from "../ui/ViewportOverlay";

export function ManualAlertModal({
  examId,
  groupSessionId,
  returnFocusTo,
  onSubmit,
  onClose,
}: {
  examId?: string;
  groupSessionId?: string;
  returnFocusTo?: HTMLElement | null;
  onSubmit: (request: CreateManualAlertRequest) => Promise<void>;
  onClose: () => void;
}) {
  const [studentId, setStudentId] = useState("");
  const [severity, setSeverity] = useState<AlertSeverity>("MEDIUM");
  const [alertType, setAlertType] = useState("SUSPICIOUS_ACTIVITY");
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const formId = useId();

  const hasUnsavedChanges =
    !submitting &&
    Boolean(studentId.trim() || title.trim() || message.trim() || notes.trim());

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!studentId.trim() || !title.trim() || !message.trim()) {
      setError("Student ID, Title, and Description are required.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      await onSubmit({
        exam_id: examId || null,
        group_session_id: groupSessionId || null,
        student_id: studentId.trim(),
        severity,
        alert_type: alertType,
        title: title.trim(),
        message: message.trim(),
        notes: notes.trim() || null,
      });
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to raise alert");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ViewportModal
      title="Raise Manual Invigilator Alert"
      ariaLabel="Create Manual Alert"
      closeLabel="Close manual alert modal"
      icon={<ShieldAlert className="h-5 w-5 text-[#FBBF24]" />}
      maxWidthClass="max-w-lg"
      hasUnsavedChanges={hasUnsavedChanges}
      returnFocusTo={returnFocusTo}
      onClose={onClose}
      footer={({ requestClose }) => (
        <>
          <button
            type="button"
            onClick={requestClose}
            disabled={submitting}
            className="np-btn np-btn-secondary"
          >
            Cancel
          </button>
          <button
            type="submit"
            form={formId}
            disabled={submitting}
            className="np-btn bg-[#D97706] hover:bg-[#B45309] text-[#F1F5F9] font-semibold"
          >
            {submitting ? "Dispatching…" : "Dispatch Alert"}
          </button>
        </>
      )}
    >
      <form id={formId} onSubmit={handleSubmit} className="space-y-4">
        <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
          Student ID (UUID)
          <input
            required
            className="np-input font-mono"
            placeholder="e.g. 00000000-0000-0000-0000-000000000001"
            value={studentId}
            onChange={(e) => setStudentId(e.target.value)}
          />
        </label>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
            Severity Level
            <select
              className="np-select"
              value={severity}
              onChange={(e) => setSeverity(e.target.value as AlertSeverity)}
            >
              <option value="LOW">LOW</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HIGH">HIGH</option>
              <option value="CRITICAL">CRITICAL</option>
            </select>
          </label>

          <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
            Observation Category
            <select
              className="np-select"
              value={alertType}
              onChange={(e) => setAlertType(e.target.value)}
            >
              <option value="SUSPICIOUS_ACTIVITY">Suspicious Activity</option>
              <option value="UNUSUAL_BEHAVIOUR">Unusual Student Behaviour</option>
              <option value="CAMERA_OBSTRUCTION">Camera Obstruction</option>
              <option value="TECHNICAL_ISSUE">Technical Issue</option>
              <option value="EXAMINATION_CONCERN">Examination Concern</option>
            </select>
          </label>
        </div>

        <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
          Alert Headline / Title
          <input
            required
            minLength={3}
            maxLength={120}
            className="np-input"
            placeholder="Brief summary of observed activity"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>

        <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
          Observation Description
          <textarea
            required
            minLength={3}
            maxLength={2000}
            rows={3}
            className="np-textarea"
            placeholder="Detailed objective description of what was observed..."
            value={message}
            onChange={(e) => setMessage(e.target.value)}
          />
        </label>

        <label className="block space-y-1.5 text-sm font-medium text-[#F1F5F9]">
          Internal Invigilator Notes (Optional)
          <input
            maxLength={500}
            className="np-input"
            placeholder="Initial notes for investigation record"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </label>

        {error && (
          <p className="text-sm text-[#F87171] bg-[#F87171]/15 p-3 rounded-lg border border-[#F87171]/40">
            {error}
          </p>
        )}
      </form>
    </ViewportModal>
  );
}
