import React, { useState } from "react";
import { AlertTriangle, ShieldAlert, X } from "lucide-react";
import type {
  AlertSeverity,
  CreateManualAlertRequest,
} from "../../services/alertsService";

export function ManualAlertModal({
  examId,
  groupSessionId,
  onSubmit,
  onClose,
}: {
  examId?: string;
  groupSessionId?: string;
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
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Create Manual Alert"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4"
    >
      <div className="glass-panel w-full max-w-lg border border-white/20 bg-zinc-950 p-6 space-y-4 shadow-2xl">
        <header className="flex items-center justify-between border-b border-white/10 pb-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-amber-400" />
            <h2 className="text-lg font-bold uppercase tracking-wider text-white">
              Raise Manual Invigilator Alert
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 hover:bg-white/10 rounded-sm text-white/70 hover:text-white"
            aria-label="Close manual alert modal"
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        <form onSubmit={handleSubmit} className="space-y-4">
          <label className="block space-y-1 text-xs text-white/80">
            Student ID (UUID)
            <input
              required
              className="w-full bg-black border border-white/20 p-2 text-white font-mono text-xs"
              placeholder="e.g. 00000000-0000-0000-0000-000000000001"
              value={studentId}
              onChange={(e) => setStudentId(e.target.value)}
            />
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="block space-y-1 text-xs text-white/80">
              Severity Level
              <select
                className="w-full bg-black border border-white/20 p-2 text-white text-xs"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as AlertSeverity)}
              >
                <option value="LOW">LOW</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="CRITICAL">CRITICAL</option>
              </select>
            </label>

            <label className="block space-y-1 text-xs text-white/80">
              Observation Category
              <select
                className="w-full bg-black border border-white/20 p-2 text-white text-xs"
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

          <label className="block space-y-1 text-xs text-white/80">
            Alert Headline / Title
            <input
              required
              minLength={3}
              maxLength={120}
              className="w-full bg-black border border-white/20 p-2 text-white text-xs"
              placeholder="Brief summary of observed activity"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </label>

          <label className="block space-y-1 text-xs text-white/80">
            Observation Description
            <textarea
              required
              minLength={3}
              maxLength={2000}
              rows={3}
              className="w-full bg-black border border-white/20 p-2 text-white text-xs"
              placeholder="Detailed objective description of what was observed..."
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          </label>

          <label className="block space-y-1 text-xs text-white/80">
            Internal Invigilator Notes (Optional)
            <input
              maxLength={500}
              className="w-full bg-black border border-white/20 p-2 text-white text-xs"
              placeholder="Initial notes for investigation record"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </label>

          {error && <p className="text-xs text-red-300 bg-red-950/50 p-2 border border-red-800">{error}</p>}

          <footer className="flex justify-end gap-2 pt-2 border-t border-white/10">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="border border-white/20 px-3 py-2 text-xs hover:bg-white/10 text-white"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="border border-amber-500 bg-amber-950/60 px-4 py-2 text-xs font-semibold text-amber-200 hover:bg-amber-900/60 disabled:opacity-50"
            >
              {submitting ? "Dispatching…" : "Dispatch Alert"}
            </button>
          </footer>
        </form>
      </div>
    </div>
  );
}
