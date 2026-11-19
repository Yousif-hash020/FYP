import React, { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  Bell,
  BellRing,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Plus,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  Sparkles,
  User,
  X,
  XCircle,
} from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";
import {
  acknowledgeAlert,
  createAlert,
  listAlerts,
  subscribeToAlerts,
  type AlertSeverity,
  type AlertStatus,
  type InvigilatorAlert,
} from "../services/alertsService";

const button =
  "inline-flex items-center gap-2 border border-white/20 px-3 py-2 text-sm hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-50";
const input = "min-h-11 w-full border border-white/20 bg-black px-3 text-white text-sm";
const severities: AlertSeverity[] = ["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"];
const statuses: AlertStatus[] = ["UNACKNOWLEDGED", "ACKNOWLEDGED", "DISMISSED"];

function formatTime(value?: string): string {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Time unavailable"
    : date.toLocaleString();
}

export default function AlertsCenter() {
  const { authorization: rawAuthorization } = useContext(AuthContext);
  const authorization = rawAuthorization as AuthorizationContext | null;
  const assignments = authorization?.assignments ?? [];

  const roles = useMemo(
    () => new Set(assignments.map((a) => a.role)),
    [assignments],
  );
  const isAdmin = roles.has("university_admin") || roles.has("exam_admin");

  const [exams, setExams] = useState<Exam[]>([]);
  const [examOffset, setExamOffset] = useState(0);
  const [moreExams, setMoreExams] = useState(false);
  const [examLoading, setExamLoading] = useState(true);
  const [examError, setExamError] = useState("");
  const [examId, setExamId] = useState("");
  const [alerts, setAlerts] = useState<InvigilatorAlert[]>([]);
  const [status, setStatus] = useState<AlertStatus | "ALL">("ALL");
  const [severity, setSeverity] = useState<AlertSeverity | "ALL">("ALL");
  const [alertType, setAlertType] = useState<string>("ALL");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [actionId, setActionId] = useState("");
  const [error, setError] = useState("");
  const [connection, setConnection] = useState<"idle" | "connecting" | "live" | "reconnecting">("idle");

  // Evidence & Details Modal state
  const [selectedAlert, setSelectedAlert] = useState<InvigilatorAlert | null>(null);
  const [reviewNotes, setReviewNotes] = useState("");

  // Manual Alert Creation Modal state
  const [showManualModal, setShowManualModal] = useState(false);
  const [manualAttemptId, setManualAttemptId] = useState("");
  const [manualTitle, setManualTitle] = useState("");
  const [manualMessage, setManualMessage] = useState("");
  const [manualSeverity, setManualSeverity] = useState<AlertSeverity>("MEDIUM");
  const [creatingAlert, setCreatingAlert] = useState(false);
  const [actionSuccess, setActionSuccess] = useState("");

  const generation = useRef(0);
  const lastCatchUp = useRef(0);
  const alertGeneration = useRef(0);

  const assignedIds = useMemo(
    () =>
      new Set(
        isAdmin
          ? exams.map((item) => item.id)
          : assignments
              .filter(
                (item) => item.role === "invigilator" && item.scope_type === "exam",
              )
              .map((item) => item.scope_id),
      ),
    [assignments, exams, isAdmin],
  );

  const assignedKey = [...assignedIds].sort().join(",");

  const refreshExams = useCallback(async () => {
    const stamp = ++generation.current;
    setExamLoading(true);
    setExamError("");
    try {
      const result = await listExams(examOffset);
      if (stamp !== generation.current) return;
      if (isAdmin) {
        setExams(result.items);
      } else {
        const invigilatorAllowed = new Set(
          assignments
            .filter((a) => a.role === "invigilator" && a.scope_type === "exam")
            .map((a) => a.scope_id),
        );
        setExams(result.items.filter((exam) => invigilatorAllowed.has(exam.id)));
      }
      setMoreExams(result.items.length === 20);
    } catch (cause) {
      if (stamp !== generation.current) return;
      setExams([]);
      setExamError(apiErrorMessage(cause));
    } finally {
      if (stamp === generation.current) setExamLoading(false);
    }
  }, [assignments, examOffset, isAdmin]);

  useEffect(() => {
    void refreshExams();
    return () => {
      generation.current += 1;
    };
  }, [refreshExams]);

  const refreshAlerts = useCallback(async () => {
    if (!examId || !assignedIds.has(examId)) return;
    const stamp = ++alertGeneration.current;
    setLoading(true);
    setError("");
    try {
      const result = await listAlerts(examId, {
        ...(status === "ALL" ? {} : { status }),
        ...(severity === "ALL" ? {} : { severity }),
        limit: 200,
      });
      if (stamp === alertGeneration.current) setAlerts(result);
    } catch (cause) {
      if (stamp === alertGeneration.current) setError(apiErrorMessage(cause));
    } finally {
      if (stamp === alertGeneration.current) setLoading(false);
    }
  }, [assignedIds, examId, severity, status]);

  useEffect(() => {
    setAlerts([]);
    setError("");
    setConnection("idle");
    if (!examId || !assignedIds.has(examId)) return;
    void refreshAlerts();
    setConnection("connecting");
    const close = subscribeToAlerts(
      examId,
      (incoming) => {
        if (incoming.exam_id !== examId) return;
        setConnection("live");
        setAlerts((current) => {
          const withoutDuplicate = current.filter((item) => item.id !== incoming.id);
          return [incoming, ...withoutDuplicate].slice(0, 200);
        });
      },
      () => {
        setConnection("reconnecting");
        const now = Date.now();
        if (now - lastCatchUp.current >= 10000) {
          lastCatchUp.current = now;
          void refreshAlerts();
        }
      },
      () => setConnection("live"),
    );
    return () => {
      close();
      setConnection("idle");
    };
  }, [assignedKey, examId, refreshAlerts]);

  const visible = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase();
    return alerts.filter((item) => {
      if (status !== "ALL" && item.status !== status) return false;
      if (severity !== "ALL" && item.severity !== severity) return false;
      if (alertType !== "ALL" && item.alert_type !== alertType) return false;
      return (
        !normalized ||
        `${item.title} ${item.message} ${item.student_id} ${item.attempt_id} ${item.alert_type}`
          .toLocaleLowerCase()
          .includes(normalized)
      );
    });
  }, [alertType, alerts, query, severity, status]);

  const updateAlert = async (alert: InvigilatorAlert, dismiss: boolean, notes?: string) => {
    if (!alert.id || actionId) return;
    setActionId(alert.id);
    setError("");
    try {
      const saved =
        notes !== undefined
          ? await acknowledgeAlert(alert.id, dismiss, notes)
          : await acknowledgeAlert(alert.id, dismiss);
      setAlerts((current) => current.map((item) => (item.id === saved.id ? saved : item)));
      if (selectedAlert && selectedAlert.id === alert.id) {
        setSelectedAlert(saved);
      }
      setActionSuccess(dismiss ? "Alert dismissed." : "Alert acknowledged.");
      setTimeout(() => setActionSuccess(""), 3000);
    } catch (cause) {
      setError(apiErrorMessage(cause));
    } finally {
      setActionId("");
    }
  };

  const handleCreateManualAlert = async () => {
    if (!examId || !manualAttemptId.trim() || !manualTitle.trim()) return;
    try {
      setCreatingAlert(true);
      setError("");
      await createAlert(examId, {
        attempt_id: manualAttemptId.trim(),
        alert_type: "MANUAL_PROCTOR_DISPATCH",
        severity: manualSeverity,
        title: manualTitle.trim(),
        message: manualMessage.trim() || `Manual proctor dispatch on candidate ${manualAttemptId.trim()}`,
      });
      setShowManualModal(false);
      setManualAttemptId("");
      setManualTitle("");
      setManualMessage("");
      setActionSuccess("Manual alert broadcasted successfully.");
      void refreshAlerts();
      setTimeout(() => setActionSuccess(""), 4000);
    } catch (cause) {
      setError(apiErrorMessage(cause));
    } finally {
      setCreatingAlert(false);
    }
  };

  const moreThanOnePage = exams.length > 0 && examOffset > 0;
  const selectedExamAllowed = examId && assignedIds.has(examId);

  return (
    <div className="space-y-6">
      <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start gap-4">
          <ShieldAlert aria-hidden className="h-8 w-8 shrink-0 text-amber-400" />
          <div>
            <h1 className="text-3xl font-bold uppercase tracking-widest">Exam alerts</h1>
            <p className="mt-2 text-white/70">
              Review alerts for exams assigned to you. Alerts are review prompts, not findings of misconduct.
            </p>
          </div>
        </div>

        {selectedExamAllowed && (
          <button
            onClick={() => setShowManualModal(true)}
            className="px-4 py-2 bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500 text-amber-200 text-xs uppercase tracking-widest font-bold flex items-center gap-2 self-start sm:self-auto"
          >
            <Plus className="w-4 h-4" /> Issue Manual Alert
          </button>
        )}
      </header>

      {actionSuccess && (
        <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-mono flex items-center justify-between">
          <span>{actionSuccess}</span>
          <button onClick={() => setActionSuccess("")}><X className="w-4 h-4" /></button>
        </div>
      )}

      {/* Filter Section */}
      <section className="glass-panel grid gap-4 p-5 md:grid-cols-2 lg:grid-cols-4" aria-label="Alert filters">
        <label className="space-y-2 md:col-span-2">
          Assigned exam
          <select
            aria-label="Assigned exam"
            className={input}
            value={selectedExamAllowed ? examId : ""}
            disabled={examLoading || exams.length === 0}
            onChange={(event) => setExamId(event.target.value)}
          >
            <option value="">{examLoading ? "Loading assigned exams…" : "Select an exam"}</option>
            {exams.map((exam) => (
              <option key={exam.id} value={exam.id}>
                {exam.title} — {exam.course}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2 md:col-span-2">
          Search alerts
          <span className="relative block">
            <Search aria-hidden className="absolute left-3 top-3 h-5 w-5 text-white/50" />
            <input
              aria-label="Search alerts"
              className={`${input} pl-10`}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Title, message, student or attempt"
              disabled={!selectedExamAllowed}
            />
          </span>
        </label>

        <label className="space-y-2">
          Status
          <select
            aria-label="Alert status"
            className={input}
            value={status}
            disabled={!selectedExamAllowed || loading}
            onChange={(event) => setStatus(event.target.value as AlertStatus | "ALL")}
          >
            <option value="ALL">All statuses</option>
            {statuses.map((item) => (
              <option key={item} value={item}>
                {item.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2">
          Severity
          <select
            aria-label="Alert severity"
            className={input}
            value={severity}
            disabled={!selectedExamAllowed || loading}
            onChange={(event) => setSeverity(event.target.value as AlertSeverity | "ALL")}
          >
            <option value="ALL">All severities</option>
            {severities.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2 md:col-span-2">
          Alert Source / Type
          <select
            aria-label="Alert type"
            className={input}
            value={alertType}
            disabled={!selectedExamAllowed || loading}
            onChange={(event) => setAlertType(event.target.value)}
          >
            <option value="ALL">All Sources & Types</option>
            <option value="TEMPORAL_SIGNAL">AI Observation: Temporal Signal</option>
            <option value="INCIDENT_FLAG">AI Observation: Incident Flag</option>
            <option value="CONTINUITY_GAP">Telemetry: Continuity Gap</option>
            <option value="MANUAL_PROCTOR_DISPATCH">Human: Manual Proctor Dispatch</option>
          </select>
        </label>

        <div className="flex flex-wrap items-center gap-3 md:col-span-2 lg:col-span-4">
          <button className={button} onClick={() => void refreshExams()} disabled={examLoading}>
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh exams
          </button>
          <button
            className={button}
            onClick={() => void refreshAlerts()}
            disabled={!selectedExamAllowed || loading}
          >
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh alerts
          </button>
          <span role="status" aria-live="polite" className="text-sm text-white/70">
            {connection === "live"
              ? "Live updates connected"
              : connection === "connecting"
              ? "Connecting to live updates"
              : connection === "reconnecting"
              ? "Live updates reconnecting; refreshing saved alerts"
              : "Live updates disconnected"}
          </span>
        </div>

        {examError && <p role="alert" className="md:col-span-2 lg:col-span-4 text-red-200">{examError}</p>}
        {error && <p role="alert" className="md:col-span-2 lg:col-span-4 text-red-200">{error}</p>}
      </section>

      {!examLoading && !examError && assignedIds.size === 0 && (
        <p role="status" className="glass-panel p-5 text-white/75">
          No examination is assigned to your invigilator account yet. Contact your exam administrator if this is unexpected.
        </p>
      )}
      {examLoading && <p role="status" className="text-white/70">Loading assigned exams…</p>}
      {!examLoading && !examError && assignedIds.size > 0 && exams.length === 0 && (
        <p role="status" className="glass-panel p-5 text-white/75">
          No assigned exams are on this page. Use the exam page controls or refresh to check again.
        </p>
      )}

      {moreThanOnePage || moreExams ? (
        <nav aria-label="Assigned exam pages" className="flex gap-3">
          <button
            className={button}
            disabled={examOffset === 0 || examLoading}
            onClick={() => setExamOffset((value) => Math.max(0, value - 20))}
          >
            Previous exams
          </button>
          <button
            className={button}
            disabled={!moreExams || examLoading}
            onClick={() => {
              setExamOffset((value) => value + 20);
              setExamId("");
            }}
          >
            Next exams
          </button>
        </nav>
      ) : null}

      {selectedExamAllowed && loading && <p role="status" className="text-white/70">Loading saved alerts…</p>}
      {selectedExamAllowed && !loading && visible.length === 0 && (
        <p role="status" className="glass-panel p-5 text-white/75">
          {alerts.length === 0 ? "No saved alerts for this exam." : "No alerts match these filters."}
        </p>
      )}

      {selectedExamAllowed && visible.length > 0 && (
        <ul className="space-y-4" aria-label="Exam alert list">
          {visible.map((alert) => {
            const isManual = alert.alert_type === "MANUAL_PROCTOR_DISPATCH";

            return (
              <li
                key={alert.id}
                className={`glass-panel p-5 space-y-3 border transition-colors ${
                  isManual
                    ? "border-amber-500/40 bg-amber-950/10"
                    : alert.severity === "CRITICAL" || alert.severity === "HIGH"
                    ? "border-red-500/40 bg-red-950/10"
                    : "border-white/15"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 mb-1.5">
                      {isManual ? (
                        <span className="px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-amber-500/20 border border-amber-500/40 text-amber-300 font-bold">
                          [MANUAL PROCTOR DISPATCH]
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded text-[9px] font-mono uppercase bg-blue-500/20 border border-blue-500/40 text-blue-300 font-bold">
                          [AI OBSERVATION · {alert.alert_type}]
                        </span>
                      )}
                      <span className="text-[10px] text-white/40 font-mono">
                        {formatTime(alert.created_at)}
                      </span>
                    </div>
                    <h2 className="font-semibold text-base text-white">{alert.title}</h2>
                    <p className="mt-1 text-sm text-white/80">{alert.message}</p>
                  </div>

                  <div className="flex flex-wrap gap-2 text-xs font-mono">
                    <span
                      className={`px-2 py-1 border ${
                        alert.severity === "CRITICAL" || alert.severity === "HIGH"
                          ? "border-red-500/50 text-red-300 bg-red-950/30"
                          : alert.severity === "MEDIUM"
                          ? "border-amber-500/50 text-amber-300 bg-amber-950/30"
                          : "border-white/20 text-white/70"
                      }`}
                    >
                      Severity: {alert.severity}
                    </span>
                    <span className="border border-white/20 px-2 py-1 text-white/80">
                      Status: {alert.status.replaceAll("_", " ")}
                    </span>
                    {alert.requires_action && (
                      <span className="border border-amber-500/40 bg-amber-500/10 text-amber-300 px-2 py-1">
                        Action requested
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between text-xs text-white/60 font-mono pt-2 border-t border-white/5">
                  <span>Student: {alert.student_id} · Attempt: {alert.attempt_id}</span>
                  {alert.acknowledged_at && (
                    <span className="text-emerald-400">
                      Acknowledged: {new Date(alert.acknowledged_at).toLocaleTimeString()}
                    </span>
                  )}
                </div>

                {/* Actions Footer */}
                <div className="flex flex-wrap items-center gap-3 pt-1">
                  {alert.status === "UNACKNOWLEDGED" && (
                    <button
                      className={button}
                      disabled={Boolean(actionId)}
                      onClick={() => void updateAlert(alert, false)}
                    >
                      <BellRing aria-hidden className="h-4 w-4" /> Acknowledge
                    </button>
                  )}
                  {alert.status !== "DISMISSED" && (
                    <button
                      className={button}
                      disabled={Boolean(actionId)}
                      onClick={() => void updateAlert(alert, true)}
                    >
                      <XCircle aria-hidden className="h-4 w-4" /> Dismiss
                    </button>
                  )}
                  {alert.status === "ACKNOWLEDGED" && (
                    <span className="inline-flex items-center gap-2 text-sm text-emerald-400 font-mono">
                      <CheckCircle2 aria-hidden className="h-4 w-4" /> Acknowledged
                    </span>
                  )}
                  <button
                    onClick={() => {
                      setSelectedAlert(alert);
                      setReviewNotes("");
                    }}
                    className="inline-flex items-center gap-1.5 border border-white/20 px-3 py-2 text-xs font-mono uppercase text-white/70 hover:text-white"
                  >
                    <Eye className="w-3.5 h-3.5" /> Details & Evidence
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {/* ======================================================================
          DETAILS & EVIDENCE MODAL
      ====================================================================== */}
      {selectedAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-lg p-6 border-white/20 space-y-4 max-h-[90vh] flex flex-col font-mono text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
              <div>
                <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-amber-400" /> Alert Investigation & Evidence
                </h3>
                <p className="text-[10px] text-white/50 uppercase mt-0.5">{selectedAlert.id}</p>
              </div>
              <button onClick={() => setSelectedAlert(null)} className="text-white/40 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-4 pr-1">
              <div className="p-3 bg-white/5 border border-white/10 rounded space-y-2">
                <div className="flex justify-between">
                  <span className="text-white/40">Alert Title:</span>
                  <span className="font-bold text-white">{selectedAlert.title}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-white/40">Source / Type:</span>
                  <span className="text-blue-300">{selectedAlert.alert_type}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-white/40">Severity:</span>
                  <span className="text-amber-400 font-bold">{selectedAlert.severity}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-white/40">Current Status:</span>
                  <span className="text-white uppercase">{selectedAlert.status}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-white/40">Created At:</span>
                  <span className="text-white">{formatTime(selectedAlert.created_at)}</span>
                </div>
              </div>

              <div>
                <span className="text-[10px] uppercase tracking-wider text-white/60 block mb-1">
                  Full Observation Statement:
                </span>
                <p className="p-3 bg-black border border-white/20 text-white/90 leading-relaxed text-xs">
                  {selectedAlert.message}
                </p>
              </div>

              {selectedAlert.payload && Object.keys(selectedAlert.payload).length > 0 && (
                <div>
                  <span className="text-[10px] uppercase tracking-wider text-white/60 block mb-1">
                    Evidence Metadata Payload:
                  </span>
                  <pre className="p-3 bg-black border border-white/20 text-blue-300 text-[10px] overflow-x-auto">
                    {JSON.stringify(selectedAlert.payload, null, 2)}
                  </pre>
                </div>
              )}

              <div>
                <label className="text-[10px] uppercase tracking-wider text-white/60 block mb-1">
                  Proctor Review Notes / Resolution Notes:
                </label>
                <textarea
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Record formal human review outcome, justification, or candidate explanation..."
                  rows={3}
                  className="bg-black border border-white/20 p-2 text-white text-xs w-full focus:outline-none focus:border-white/50"
                />
              </div>
            </div>

            <div className="pt-3 border-t border-white/10 flex justify-between items-center shrink-0">
              <div className="flex gap-2">
                {selectedAlert.status !== "ACKNOWLEDGED" && (
                  <button
                    disabled={Boolean(actionId)}
                    onClick={() => void updateAlert(selectedAlert, false, reviewNotes)}
                    className="px-3 py-1.5 bg-emerald-600/30 hover:bg-emerald-600/50 border border-emerald-500 text-emerald-300 text-xs uppercase tracking-wider font-bold"
                  >
                    Acknowledge
                  </button>
                )}
                {selectedAlert.status !== "DISMISSED" && (
                  <button
                    disabled={Boolean(actionId)}
                    onClick={() => void updateAlert(selectedAlert, true, reviewNotes)}
                    className="px-3 py-1.5 bg-red-600/30 hover:bg-red-600/50 border border-red-500 text-red-300 text-xs uppercase tracking-wider font-bold"
                  >
                    Dismiss
                  </button>
                )}
              </div>
              <button
                onClick={() => setSelectedAlert(null)}
                className="px-4 py-1.5 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================================
          BROADCAST MANUAL ALERT MODAL
      ====================================================================== */}
      {showManualModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="glass-panel w-full max-w-md p-6 border-white/20 space-y-4 font-mono text-xs">
            <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400" />
              Broadcast Manual Proctor Alert
            </h3>

            <div className="space-y-3">
              <div>
                <label className="block text-[10px] uppercase text-white/60 mb-1">
                  Candidate Attempt ID (UUID)
                </label>
                <input
                  value={manualAttemptId}
                  onChange={(e) => setManualAttemptId(e.target.value)}
                  placeholder="Paste attempt UUID or candidate ID"
                  className="bg-black border border-white/20 p-2 text-white w-full"
                />
              </div>

              <div>
                <label className="block text-[10px] uppercase text-white/60 mb-1">Severity</label>
                <select
                  value={manualSeverity}
                  onChange={(e) => setManualSeverity(e.target.value as AlertSeverity)}
                  className="bg-black border border-white/20 p-2 text-white w-full"
                >
                  <option value="INFO">INFO</option>
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
              </div>

              <div>
                <label className="block text-[10px] uppercase text-white/60 mb-1">Alert Title</label>
                <input
                  value={manualTitle}
                  onChange={(e) => setManualTitle(e.target.value)}
                  placeholder="e.g. Unexplained off-screen gaze"
                  className="bg-black border border-white/20 p-2 text-white w-full"
                />
              </div>

              <div>
                <label className="block text-[10px] uppercase text-white/60 mb-1">
                  Proctor Observation Message
                </label>
                <textarea
                  value={manualMessage}
                  onChange={(e) => setManualMessage(e.target.value)}
                  placeholder="Detailed description of observation..."
                  rows={3}
                  className="bg-black border border-white/20 p-2 text-white w-full"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                onClick={() => setShowManualModal(false)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Cancel
              </button>
              <button
                disabled={creatingAlert || !manualAttemptId.trim() || !manualTitle.trim()}
                onClick={() => void handleCreateManualAlert()}
                className="px-5 py-2 bg-amber-600/30 hover:bg-amber-600/50 border border-amber-500 text-amber-200 text-xs uppercase tracking-widest font-bold disabled:opacity-30"
              >
                {creatingAlert ? "Broadcasting..." : "Broadcast Alert"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
