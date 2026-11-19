import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { BellRing, CheckCircle2, RefreshCw, Search, ShieldAlert, XCircle } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";
import {
  acknowledgeAlert,
  listAlerts,
  subscribeToAlerts,
  type AlertSeverity,
  type AlertStatus,
  type InvigilatorAlert,
} from "../services/alertsService";

const button =
  "inline-flex items-center gap-2 border border-white/20 px-3 py-2 text-sm hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-50";
const input = "min-h-11 w-full border border-white/20 bg-black px-3 text-white";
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
  const assignedIds = useMemo(
    () =>
      new Set(
        assignments
          .filter(
            (item) => item.role === "invigilator" && item.scope_type === "exam",
          )
          .map((item) => item.scope_id),
      ),
    [assignments],
  );
  const [exams, setExams] = useState<Exam[]>([]);
  const [examOffset, setExamOffset] = useState(0);
  const [moreExams, setMoreExams] = useState(false);
  const [examLoading, setExamLoading] = useState(true);
  const [examError, setExamError] = useState("");
  const [examId, setExamId] = useState("");
  const [alerts, setAlerts] = useState<InvigilatorAlert[]>([]);
  const [status, setStatus] = useState<AlertStatus | "ALL">("ALL");
  const [severity, setSeverity] = useState<AlertSeverity | "ALL">("ALL");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [actionId, setActionId] = useState("");
  const [error, setError] = useState("");
  const [connection, setConnection] = useState<"idle" | "connecting" | "live" | "reconnecting">("idle");
  const generation = useRef(0);
  const lastCatchUp = useRef(0);
  const alertGeneration = useRef(0);
  const assignedKey = [...assignedIds].sort().join(",");

  const refreshExams = useCallback(async () => {
    const stamp = ++generation.current;
    setExamLoading(true);
    setExamError("");
    try {
      const result = await listExams(examOffset);
      if (stamp !== generation.current) return;
      setExams(result.items.filter((exam) => assignedIds.has(exam.id)));
      setMoreExams(result.items.length === 20);
    } catch (cause) {
      if (stamp !== generation.current) return;
      setExams([]);
      setExamError(apiErrorMessage(cause));
    } finally {
      if (stamp === generation.current) setExamLoading(false);
    }
  }, [assignedKey, examOffset]);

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
  }, [assignedKey, examId, severity, status]);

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
      return (
        !normalized ||
        `${item.title} ${item.message} ${item.student_id} ${item.attempt_id} ${item.alert_type}`
          .toLocaleLowerCase()
          .includes(normalized)
      );
    });
  }, [alerts, query, severity, status]);

  const updateAlert = async (alert: InvigilatorAlert, dismiss: boolean) => {
    if (!alert.id || actionId) return;
    setActionId(alert.id);
    setError("");
    try {
      const saved = await acknowledgeAlert(alert.id, dismiss);
      setAlerts((current) => current.map((item) => item.id === saved.id ? saved : item));
    } catch (cause) {
      setError(apiErrorMessage(cause));
    } finally {
      setActionId("");
    }
  };

  const moreThanOnePage = exams.length > 0 && examOffset > 0;
  const selectedExamAllowed = examId && assignedIds.has(examId);

  return (
    <div className="space-y-6">
      <header className="flex items-start gap-4">
        <ShieldAlert aria-hidden className="h-8 w-8 shrink-0" />
        <div>
          <h1 className="text-3xl font-bold uppercase tracking-widest">Exam alerts</h1>
          <p className="mt-2 text-white/70">
            Review alerts for exams assigned to you. Alerts are review prompts, not findings of misconduct.
          </p>
        </div>
      </header>

      <section className="glass-panel grid gap-4 p-5 md:grid-cols-2" aria-label="Alert filters">
        <label className="space-y-2">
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
        <label className="space-y-2">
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
            {statuses.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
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
            {severities.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
        <div className="flex flex-wrap items-center gap-3 md:col-span-2">
          <button className={button} onClick={() => void refreshExams()} disabled={examLoading}>
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh exams
          </button>
          <button className={button} onClick={() => void refreshAlerts()} disabled={!selectedExamAllowed || loading}>
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh alerts
          </button>
          <span role="status" aria-live="polite" className="text-sm text-white/70">
            {connection === "live" ? "Live updates connected" : connection === "connecting" ? "Connecting to live updates" : connection === "reconnecting" ? "Live updates reconnecting; refreshing saved alerts" : "Live updates disconnected"}
          </span>
        </div>
        {examError && <p role="alert" className="md:col-span-2 text-red-200">{examError}</p>}
        {error && <p role="alert" className="md:col-span-2 text-red-200">{error}</p>}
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
          <button className={button} disabled={examOffset === 0 || examLoading} onClick={() => setExamOffset((value) => Math.max(0, value - 20))}>Previous exams</button>
          <button className={button} disabled={!moreExams || examLoading} onClick={() => { setExamOffset((value) => value + 20); setExamId(""); }}>Next exams</button>
        </nav>
      ) : null}

      {selectedExamAllowed && loading && <p role="status" className="text-white/70">Loading saved alerts…</p>}
      {selectedExamAllowed && !loading && visible.length === 0 && (
        <p role="status" className="glass-panel p-5 text-white/75">
          {alerts.length === 0 ? "No saved alerts for this exam." : "No alerts match these filters."}
        </p>
      )}
      {selectedExamAllowed && visible.length > 0 && (
        <ul className="space-y-3" aria-label="Exam alert list">
          {visible.map((alert) => (
            <li key={alert.id} className="glass-panel space-y-3 border border-white/15 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="font-semibold">{alert.title}</h2>
                  <p className="mt-1 text-sm text-white/75">{alert.message}</p>
                </div>
                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="border border-white/30 px-2 py-1">Severity: {alert.severity}</span>
                  <span className="border border-white/30 px-2 py-1">Status: {alert.status.replaceAll("_", " ")}</span>
                  {alert.requires_action && <span className="border border-white/30 px-2 py-1">Action requested</span>}
                </div>
              </div>
              <p className="text-xs text-white/65">
                {formatTime(alert.created_at)} · Student {alert.student_id} · Attempt {alert.attempt_id}
              </p>
              <div className="flex flex-wrap gap-2">
                {alert.status === "UNACKNOWLEDGED" && (
                  <button className={button} disabled={Boolean(actionId)} onClick={() => void updateAlert(alert, false)}>
                    <BellRing aria-hidden className="h-4 w-4" /> Acknowledge
                  </button>
                )}
                {alert.status !== "DISMISSED" && (
                  <button className={button} disabled={Boolean(actionId)} onClick={() => void updateAlert(alert, true)}>
                    <XCircle aria-hidden className="h-4 w-4" /> Dismiss
                  </button>
                )}
                {alert.status === "ACKNOWLEDGED" && <span className="inline-flex items-center gap-2 text-sm text-white/70"><CheckCircle2 aria-hidden className="h-4 w-4" /> Acknowledged</span>}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
