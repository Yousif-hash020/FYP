import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  BellRing,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  FileText,
  History,
  Lock,
  PlusCircle,
  RefreshCw,
  Search,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import { listGroupSessions, type GroupSessionResponse } from "../services/groupSessionService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";
import {
  acknowledgeAlert,
  addReviewNote,
  createManualAlert,
  dismissAlert,
  getAlertDetails,
  listAlerts,
  resolveAlert,
  startAlertReview,
  subscribeToAlerts,
  type AlertSeverity,
  type AlertSource,
  type AlertStatus,
  type CreateManualAlertRequest,
  type InvigilatorAlert,
} from "../services/alertsService";
import {
  SeverityBadge,
  SourceBadge,
  StatusBadge,
} from "../components/alerts/AlertBadge";
import {
  AlertEvidenceViewer,
  extractAlertEvidence,
} from "../components/alerts/AlertEvidenceViewer";
import { AlertHistoryTimeline } from "../components/alerts/AlertHistoryTimeline";
import { AlertInvestigationDrawer } from "../components/alerts/AlertInvestigationDrawer";
import { ManualAlertModal } from "../components/alerts/ManualAlertModal";
import {
  AlertActionModal,
  type ActionType,
} from "../components/alerts/AlertActionModal";

const button = "np-btn np-btn-sm np-btn-secondary";
const primaryButton =
  "np-btn bg-[#D97706] hover:bg-[#B45309] text-[#F1F5F9] font-semibold";
const input =
  "min-h-11 w-full rounded-lg border border-[#303D52] bg-[#0D101B] px-3.5 text-sm text-[#F1F5F9] placeholder-[#94A3B8] focus:outline-none focus:border-[#60A5FA]";

const severities: AlertSeverity[] = ["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"];
const statuses: AlertStatus[] = [
  "NEW",
  "UNACKNOWLEDGED",
  "ACKNOWLEDGED",
  "UNDER_REVIEW",
  "RESOLVED",
  "DISMISSED",
];

function formatTime(value?: string): string {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Time unavailable"
    : date.toLocaleString();
}

export default function AlertsCenter() {
  const [searchParams] = useSearchParams();
  const sessionQuery = searchParams.get("session") || "";
  const examQuery = searchParams.get("exam") || "";

  const { user, authorization: rawAuthorization } = useContext(AuthContext);
  const authorization = rawAuthorization as AuthorizationContext | null;
  const assignments = authorization?.assignments ?? [];
  const userRole = ((user as { role?: string } | null)?.role || "").toLowerCase();
  const roles = useMemo(() => {
    const s = new Set<string>(assignments.map((a) => a.role));
    if (userRole) {
      s.add(userRole);
      if (userRole === "admin") s.add("university_admin");
    }
    return s;
  }, [assignments, userRole]);
  const isAdmin = roles.has("university_admin") || roles.has("exam_admin");

  const [exams, setExams] = useState<Exam[]>([]);
  const [groupSessions, setGroupSessions] = useState<GroupSessionResponse[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState<string>("");
  const [examOffset, setExamOffset] = useState(0);
  const [moreExams, setMoreExams] = useState(false);
  const [examLoading, setExamLoading] = useState(true);
  const [examError, setExamError] = useState("");
  const [examId, setExamId] = useState("");

  const assignedIds = useMemo(() => {
    if (isAdmin) {
      return new Set([
        ...exams.map((item) => item.id),
        ...groupSessions.map((item) => item.id),
        ...groupSessions.map((item) => item.exam_id),
      ]);
    }
    const invigilatorAllowed = new Set(
      assignments
        .filter((item) => item.role === "invigilator" && item.scope_type === "exam")
        .map((item) => item.scope_id),
    );
    groupSessions.forEach((s) => {
      invigilatorAllowed.add(s.exam_id);
      invigilatorAllowed.add(s.id);
    });
    return invigilatorAllowed;
  }, [assignments, exams, groupSessions, isAdmin]);

  const [alerts, setAlerts] = useState<InvigilatorAlert[]>([]);
  const [statusFilter, setStatusFilter] = useState<
    "ALL" | "SCHEDULED" | "LIVE" | "COMPLETED" | "CANCELED"
  >("ALL");
  const [status, setStatus] = useState<AlertStatus | "ALL">("ALL");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [actionId, setActionId] = useState("");
  const [error, setError] = useState("");
  const [connection, setConnection] = useState<
    "idle" | "connecting" | "live" | "reconnecting" | "historical"
  >("idle");

  const filteredSessions = useMemo(() => {
    if (statusFilter === "ALL") return groupSessions;
    return groupSessions.filter((s) => {
      const st = s.status?.toUpperCase();
      if (statusFilter === "CANCELED") return st === "CANCELLED" || st === "CANCELED";
      return st === statusFilter;
    });
  }, [groupSessions, statusFilter]);

  const activeSession = useMemo(() => {
    if (selectedSessionId) {
      return groupSessions.find((s) => s.id === selectedSessionId);
    }
    if (examId) {
      return groupSessions.find((s) => s.exam_id === examId);
    }
    return null;
  }, [groupSessions, selectedSessionId, examId]);

  // Phase 3 Modal & Drawer states
  const [manualModalTrigger, setManualModalTrigger] = useState<HTMLElement | null>(null);
  const [showManualModal, setShowManualModal] = useState(false);
  const [activeEvidenceState, setActiveEvidenceState] = useState<{
    alert: InvigilatorAlert;
    triggerEl?: HTMLElement | null;
  } | null>(null);
  const [activeInvestigation, setActiveInvestigation] = useState<{
    alert: InvigilatorAlert;
    triggerEl?: HTMLElement | null;
  } | null>(null);
  const [activeAction, setActiveAction] = useState<{
    alert: InvigilatorAlert;
    type: ActionType;
    triggerEl?: HTMLElement | null;
  } | null>(null);
  const [expandedTimelineId, setExpandedTimelineId] = useState<string | null>(null);

  const lastCatchUp = useRef(0);
  const alertGeneration = useRef(0);
  const activeScopeRef = useRef<{
    id: number;
    examId: string;
    selectedSessionId: string;
    statusFilter: string;
    status: string;
  }>({
    id: 0,
    examId: "",
    selectedSessionId: "",
    statusFilter: "ALL",
    status: "ALL",
  });
  const loadedScopeRef = useRef<{
    examId: string;
    selectedSessionId: string;
    statusFilter: string;
    status: string;
  } | null>(null);
  const assignedKey = [...assignedIds].sort().join(",");

  useEffect(() => {
    let cancelled = false;
    async function loadExams() {
      setExamLoading(true);
      setExamError("");
      try {
        const [result, sessList] = await Promise.all([
          listExams(examOffset),
          listGroupSessions().catch(() => []),
        ]);
        if (cancelled) return;
        const allSessions = sessList || [];
        setGroupSessions(allSessions);
        const invigilatorAllowed = new Set([
          ...assignments
            .filter((a) => a.role === "invigilator" && a.scope_type === "exam")
            .map((a) => a.scope_id),
          ...allSessions.map((s) => s.exam_id),
        ]);
        const availableExams = isAdmin
          ? result.items
          : result.items.filter((exam) => invigilatorAllowed.has(exam.id));
        setExams(availableExams);

        if (sessionQuery) {
          const matched = allSessions.find(
            (s) => s.session_code === sessionQuery || s.id === sessionQuery
          );
          if (matched) {
            setSelectedSessionId(matched.id);
            setExamId(matched.exam_id);
            setMoreExams(result.items.length === 20);
            return;
          }
        }
        if (examQuery) {
          setExamId(examQuery);
          setSelectedSessionId("");
          setMoreExams(result.items.length === 20);
          return;
        }

        if (allSessions.length === 0 && availableExams.length > 0) {
          // Simple exam fallback when no group sessions exist
          setExamId((prev) => {
            if (prev && (isAdmin || invigilatorAllowed.has(prev))) return prev;
            return availableExams[0].id;
          });
          setSelectedSessionId("");
          setMoreExams(result.items.length === 20);
          return;
        }

        // When group sessions exist and no session/exam query is provided in the URL, remain in "ALL EXAMINATIONS" global scope
        setSelectedSessionId("");
        setExamId("");
        setMoreExams(result.items.length === 20);
      } catch (cause) {
        if (cancelled) return;
        setExams([]);
        setExamError(apiErrorMessage(cause));
      } finally {
        if (!cancelled) setExamLoading(false);
      }
    }
    void loadExams();
    return () => {
      cancelled = true;
    };
  }, [assignments, examOffset, examQuery, isAdmin, sessionQuery]);

  const refreshAlerts = useCallback(async () => {
    // If a scheduled session is specifically selected, no monitoring alerts exist yet
    if (selectedSessionId && activeSession?.status === "SCHEDULED") {
      setAlerts([]);
      loadedScopeRef.current = {
        examId,
        selectedSessionId,
        statusFilter,
        status,
      };
      setLoading(false);
      return;
    }

    const currentStamp = ++alertGeneration.current;
    const currentScope = {
      id: currentStamp,
      examId,
      selectedSessionId,
      statusFilter,
      status,
    };
    activeScopeRef.current = currentScope;

    const isScopeChange =
      loadedScopeRef.current !== null &&
      (loadedScopeRef.current.examId !== examId ||
        loadedScopeRef.current.selectedSessionId !== selectedSessionId ||
        loadedScopeRef.current.statusFilter !== statusFilter);

    if (isScopeChange) {
      setAlerts([]);
    }

    setLoading(true);
    setError("");

    try {
      let result: InvigilatorAlert[] = [];
      if (selectedSessionId) {
        // Query specific group session alerts
        result = await listAlerts(examId || undefined, {
          groupSessionId: selectedSessionId,
          group_session_id: selectedSessionId,
          ...(status === "ALL" ? {} : { status }),
          limit: 200,
        });
      } else if (examId) {
        // Query specific exam alerts
        result = await listAlerts(examId, {
          ...(status === "ALL" ? {} : { status }),
          limit: 200,
        });
      } else {
        // Query all authorized alerts across all sessions
        result = await listAlerts({
          ...(status === "ALL" ? {} : { status }),
          limit: 200,
        });
      }

      // Drop responses that do not match the currently active scope (request race prevention)
      if (activeScopeRef.current.id === currentStamp) {
        // Filter by lifecycle status if in global scope with a lifecycle filter active
        if (!selectedSessionId && statusFilter !== "ALL" && groupSessions.length > 0) {
          const allowedSessionIds = new Set(filteredSessions.map((s) => s.id));
          result = result.filter(
            (item) => !item.group_session_id || allowedSessionIds.has(item.group_session_id)
          );
        }
        setAlerts(result);
        loadedScopeRef.current = {
          examId,
          selectedSessionId,
          statusFilter,
          status,
        };
      }
    } catch (cause) {
      if (activeScopeRef.current.id === currentStamp) {
        setError(apiErrorMessage(cause));
        // If scope change failed, ensure stale alerts from old scope are not displayed
        if (isScopeChange) {
          setAlerts([]);
        }
        // Otherwise on same-scope refresh failure, retain previously loaded alerts
      }
    } finally {
      if (activeScopeRef.current.id === currentStamp) {
        setLoading(false);
      }
    }
  }, [activeSession?.status, examId, filteredSessions, groupSessions, selectedSessionId, status, statusFilter]);

  useEffect(() => {
    if (examLoading) return;
    setError("");
    void refreshAlerts();

    // If viewing a completed or cancelled session, do NOT attempt an endless live connection
    const isCompleted = selectedSessionId && (activeSession?.status === "COMPLETED" || activeSession?.status === "CANCELLED" || activeSession?.status === "CANCELED");
    const isScheduled = selectedSessionId && activeSession?.status === "SCHEDULED";

    if (isCompleted) {
      setConnection("historical");
      return;
    }
    if (isScheduled) {
      setConnection("idle");
      return;
    }

    setConnection("connecting");
    const close = subscribeToAlerts(
      selectedSessionId ? { examId: examId || undefined, groupSessionId: selectedSessionId } : (examId || {}),
      (incoming) => {
        if (examId && incoming.exam_id !== examId) return;
        if (selectedSessionId && incoming.group_session_id && incoming.group_session_id !== selectedSessionId) {
          return;
        }
        setConnection("live");
        setAlerts((current) => {
          const withoutDuplicate = current.filter((item) => item.id !== incoming.id);
          return [incoming, ...withoutDuplicate].slice(0, 200);
        });
      },
      () => {
        setConnection("reconnecting");
        const nowMs = Date.now();
        if (nowMs - lastCatchUp.current >= 10000) {
          lastCatchUp.current = nowMs;
          void refreshAlerts();
        }
      },
      () => setConnection("live"),
    );

    return () => {
      close();
      setConnection("idle");
    };
  }, [activeSession?.status, examId, examLoading, refreshAlerts, selectedSessionId]);


  const visible = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase();
    return alerts.filter((item) => {
      if (status !== "ALL" && item.status !== status) {
        if (!(status === "NEW" && item.status === "UNACKNOWLEDGED")) return false;
      }
      return (
        !normalized ||
        `${item.title} ${item.message} ${item.student_id} ${item.student_number || ""} ${item.attempt_id} ${item.alert_type}`
          .toLocaleLowerCase()
          .includes(normalized)
      );
    });
  }, [alerts, query, status]);

  const syncUpdatedAlert = useCallback((saved: InvigilatorAlert) => {
    setAlerts((current) =>
      current.map((item) => (item.id === saved.id ? saved : item)),
    );
    setActiveInvestigation((prev) =>
      prev && prev.alert.id === saved.id ? { ...prev, alert: saved } : prev,
    );
    setActiveEvidenceState((prev) =>
      prev && prev.alert.id === saved.id ? { ...prev, alert: saved } : prev,
    );
  }, []);

  const handleAcknowledge = async (alert: InvigilatorAlert, dismiss = false) => {
    if (!alert.id || actionId) return;
    setActionId(alert.id);
    setError("");
    try {
      const saved = await acknowledgeAlert(alert.id, dismiss);
      syncUpdatedAlert(saved);
    } catch (cause) {
      setError(apiErrorMessage(cause));
    } finally {
      setActionId("");
    }
  };

  const handleModalAction = async (primary: string, secondary?: string) => {
    if (!activeAction) return;
    const { alert, type } = activeAction;
    let saved: InvigilatorAlert;

    if (type === "REVIEW") {
      saved = await startAlertReview(alert.id, primary || undefined);
    } else if (type === "RESOLVE") {
      saved = await resolveAlert(alert.id, primary, secondary);
    } else if (type === "DISMISS") {
      saved = await dismissAlert(alert.id, primary, secondary);
    } else {
      saved = await addReviewNote(alert.id, primary);
    }

    syncUpdatedAlert(saved);
  };

  const handleDrawerStartInvestigation = async (
    alert: InvigilatorAlert,
    notes?: string,
  ) => {
    const saved = await startAlertReview(alert.id, notes || undefined);
    syncUpdatedAlert(saved);
  };

  const handleDrawerAddNote = async (
    alert: InvigilatorAlert,
    notes: string,
  ) => {
    const saved = await addReviewNote(alert.id, notes);
    syncUpdatedAlert(saved);
  };

  const handleManualAlertSubmit = async (req: CreateManualAlertRequest) => {
    const created = await createManualAlert(req);
    setAlerts((current) => [created, ...current.filter((i) => i.id !== created.id)]);
  };

  const toggleTimeline = async (alert: InvigilatorAlert) => {
    if (expandedTimelineId === alert.id) {
      setExpandedTimelineId(null);
      return;
    }
    setExpandedTimelineId(alert.id);
    if (!alert.history || alert.history.length === 0) {
      try {
        const details = await getAlertDetails(alert.id);
        setAlerts((current) =>
          current.map((item) => (item.id === details.id ? details : item)),
        );
      } catch {
        // Fallback
      }
    }
  };

  const moreThanOnePage = exams.length > 0 && examOffset > 0;
  const isScopeAllowed = !examId || isAdmin || assignedIds.has(examId);
  const canRaiseManualAlert = Boolean((selectedSessionId || examId) && isScopeAllowed);

  return (
    <div className="space-y-6 w-full">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className="p-2.5 rounded-xl bg-[#202C42] border border-[#303D52] shrink-0">
            <ShieldAlert aria-hidden className="h-7 w-7 text-[#60A5FA]" />
          </div>
          <div>
            <h1 className="np-page-title">
              Exam Alerts &amp; AI Telemetry
            </h1>
            <p className="mt-1 text-sm text-[#B8C4D6] max-w-2xl">
              Active proctoring alerts for assigned examination sessions. Alerts represent
              objective sensor observations requiring human verification, not findings of misconduct.
            </p>
          </div>
        </div>
        {canRaiseManualAlert && (
          <button
            onClick={(e) => {
              setManualModalTrigger(e.currentTarget);
              setShowManualModal(true);
            }}
            className={primaryButton}
          >
            <PlusCircle className="h-4 w-4" /> Raise Manual Alert
          </button>
        )}
      </header>

      {/* Filter Toolbar */}
      <section
        className="np-card grid gap-4 md:grid-cols-4"
        aria-label="Alert filters"
      >
        <label className="space-y-1.5 text-sm font-medium text-[#F1F5F9] md:col-span-1">
          <span>Examination Status</span>
          <select
            aria-label="Examination status"
            className={input}
            value={statusFilter}
            onChange={(event) => {
              const newStatus = event.target.value as any;
              setStatusFilter(newStatus);
              if (selectedSessionId) {
                const compatible = groupSessions.filter((s) => {
                  if (newStatus === "ALL") return true;
                  const st = s.status?.toUpperCase();
                  if (newStatus === "CANCELED") return st === "CANCELLED" || st === "CANCELED";
                  return st === newStatus;
                });
                if (!compatible.some((s) => s.id === selectedSessionId)) {
                  setSelectedSessionId("");
                  setExamId("");
                }
              }
            }}
          >
            <option value="ALL">ALL (All Lifecycle States)</option>
            <option value="SCHEDULED">SCHEDULED (Upcoming)</option>
            <option value="LIVE">LIVE (In Progress)</option>
            <option value="COMPLETED">COMPLETED (Archived)</option>
            <option value="CANCELED">CANCELED (Withdrawn)</option>
          </select>
        </label>

        <label className="space-y-1.5 text-sm font-medium text-[#F1F5F9] md:col-span-2">
          <span>Select Examination</span>
          <select
            aria-label="Assigned exam"
            className={input}
            value={selectedSessionId || (exams.length > 0 ? examId : "")}
            disabled={examLoading}
            onChange={(event) => {
              const val = event.target.value;
              const match = groupSessions.find((s) => s.id === val);
              if (match) {
                setSelectedSessionId(match.id);
                setExamId(match.exam_id);
              } else {
                setExamId(val);
                setSelectedSessionId("");
              }
            }}
          >
            {groupSessions.length > 0 ? (
              <>
                <option value="">ALL EXAMINATIONS {statusFilter !== "ALL" ? `(${statusFilter})` : "(All Lifecycle States)"}</option>
                {filteredSessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.title} — {s.session_code} — {s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "Date unassigned"} — {s.status}
                  </option>
                ))}
              </>
            ) : (
              <>
                <option value="">ALL EXAMINATIONS (All Assigned Exams)</option>
                {exams.map((exam) => (
                  <option key={exam.id} value={exam.id}>
                    {exam.title} — {exam.course}
                  </option>
                ))}
              </>
            )}
          </select>
        </label>

        <div className="flex flex-wrap items-end gap-2 md:col-span-1">
          <button
            className="np-btn np-btn-secondary w-full md:w-auto"
            onClick={() => void refreshAlerts()}
            disabled={!isScopeAllowed || loading}
          >
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh alerts
          </button>
        </div>

        <label className="space-y-1.5 text-sm font-medium text-[#F1F5F9] md:col-span-4">
          <span>Search alerts</span>
          <span className="relative block">
            <Search
              aria-hidden
              className="absolute left-3.5 top-3.5 h-4 w-4 text-[#94A3B8]"
            />
            <input
              aria-label="Search alerts"
              className={`${input} pl-10`}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Title, message, student number, or alert type"
              disabled={!isScopeAllowed}
            />
          </span>
        </label>

        <div className="flex flex-wrap items-center gap-3 md:col-span-4 border-t border-[#303D52] pt-3">
          <span
            role="status"
            aria-live="polite"
            className="text-[13px] text-[#B8C4D6] flex items-center gap-2"
          >
            <span
              className={`h-2.5 w-2.5 rounded-full ${connection === "live"
                ? "bg-[#34D399] animate-pulse"
                : connection === "connecting"
                  ? "bg-[#FBBF24]"
                  : connection === "reconnecting"
                    ? "bg-[#A5B4FC]"
                    : connection === "historical"
                      ? "bg-[#60A5FA]"
                      : "bg-[#94A3B8]"
                }`}
            />
            {connection === "live"
              ? "Live updates connected"
              : connection === "connecting"
                ? "Connecting to live updates"
                : connection === "reconnecting"
                  ? "Live updates reconnecting; refreshing saved alerts"
                  : connection === "historical"
                    ? "Completed Examination — Historical Alerts"
                    : "Live updates disconnected"}
          </span>
        </div>

        {examError && (
          <p role="alert" className="md:col-span-4 text-sm text-[#F87171] bg-[#F87171]/15 p-3 rounded-lg border border-[#F87171]/40">
            {examError}
          </p>
        )}
        {error && alerts.length > 0 && (
          <p role="alert" className="md:col-span-4 text-sm text-[#FBBF24] bg-[#FBBF24]/15 p-3 rounded-lg border border-[#FBBF24]/40 flex items-center justify-between gap-2">
            <span>Showing previously loaded alerts. Refresh failed: {error}</span>
            <button
              type="button"
              onClick={() => void refreshAlerts()}
              className="underline text-[#F1F5F9] font-semibold ml-2"
            >
              Retry
            </button>
          </p>
        )}
        {error && alerts.length === 0 && (
          <p role="alert" className="md:col-span-4 text-sm text-[#F87171] bg-[#F87171]/15 p-3 rounded-lg border border-[#F87171]/40 flex items-center justify-between gap-2">
            <span>{error}</span>
            <button
              type="button"
              onClick={() => void refreshAlerts()}
              className="underline text-[#F1F5F9] font-semibold ml-2"
            >
              Retry
            </button>
          </p>
        )}
      </section>

      {/* Completed Examination Historical Mode Banner */}
      {activeSession?.status === "COMPLETED" && (
        <div role="status" className="p-4 rounded-xl border border-[#60A5FA]/40 bg-[#151D2E] text-[#F1F5F9] flex flex-wrap items-center justify-between gap-3 text-sm">
          <div className="flex items-center gap-2.5">
            <History className="w-5 h-5 text-[#60A5FA] shrink-0" />
            <span>
              <strong>Completed Examination — Historical Alerts Mode</strong> ({activeSession.title} — <span className="font-mono text-[#60A5FA]">{activeSession.session_code}</span>)
            </span>
          </div>
          <span className="text-[13px] text-[#B8C4D6]">
            {alerts.length} historical record{alerts.length === 1 ? "" : "s"} archived
          </span>
        </div>
      )}

      {/* Empty / Loading States */}
      {!examLoading && !examError && assignedIds.size === 0 && (
        <p role="status" className="np-card text-sm text-[#B8C4D6]">
          No examination is assigned to your invigilator account yet. Contact your exam
          administrator if this is unexpected.
        </p>
      )}
      {!examLoading && !examError && exams.length > 0 && !isScopeAllowed && (
        <div role="status" className="np-card p-8 text-center text-[#B8C4D6] text-sm space-y-2">
          <ShieldAlert className="w-8 h-8 text-[#60A5FA] mx-auto" />
          <p className="font-semibold text-[#F1F5F9] text-base">Please Select an Examination</p>
          <p>Choose an examination above to monitor real-time candidate security alerts, anomaly timelines, and biometric logs.</p>
        </div>
      )}
      {examLoading && (
        <p role="status" className="text-sm text-[#B8C4D6]">
          Loading assigned exams…
        </p>
      )}

      {moreThanOnePage || moreExams ? (
        <nav aria-label="Assigned exam pages" className="flex gap-3">
          <button
            className="np-btn np-btn-secondary"
            disabled={examOffset === 0 || examLoading}
            onClick={() => setExamOffset((value) => Math.max(0, value - 20))}
          >
            Previous exams
          </button>
          <button
            className="np-btn np-btn-secondary"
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

      {activeSession?.status === "SCHEDULED" && (
        <div role="status" className="np-card border-[#60A5FA]/45 text-[#F1F5F9] space-y-2">
          <div className="flex items-center gap-2 text-[#60A5FA] font-semibold text-[15px]">
            <Clock className="w-5 h-5 shrink-0" />
            <span>Examination has not started. Monitoring alerts are not available yet.</span>
          </div>
          <p className="text-sm text-[#B8C4D6]">
            Session <strong className="font-mono text-[#F1F5F9]">{activeSession.session_code}</strong> ({activeSession.title}) is scheduled for {formatTime(activeSession.scheduled_start)}. Telemetry and real-time alerts will stream when the examination commences.
          </p>
          {activeSession.assignment_status === "PENDING" && (
            <p className="text-[13px] text-[#FBBF24] font-medium flex items-center gap-2 pt-2 border-t border-[#303D52]">
              <span className="h-2 w-2 rounded-full bg-[#FBBF24]" />
              Invigilator acceptance pending: {activeSession.primary_invigilator_name || "Unassigned"}.
            </p>
          )}
        </div>
      )}

      {(activeSession?.status === "CANCELLED" || activeSession?.status === "CANCELED") && (
        <div role="status" className="np-card border-[#F87171]/45 text-[#F1F5F9] space-y-2">
          <div className="flex items-center gap-2 text-[#F87171] font-semibold text-[15px]">
            <XCircle className="w-5 h-5 shrink-0" />
            <span>Examination was cancelled.</span>
          </div>
          <p className="text-sm text-[#B8C4D6]">
            Session <strong className="font-mono text-[#F1F5F9]">{activeSession.session_code}</strong> ({activeSession.title}) was cancelled and withdrawn.
          </p>
          {activeSession.cancellation_reason && (
            <p className="text-[13px] text-[#F87171] pt-2 border-t border-[#303D52]">
              Reason: "{activeSession.cancellation_reason}"
            </p>
          )}
        </div>
      )}

      {isScopeAllowed && loading && activeSession?.status !== "SCHEDULED" && activeSession?.status !== "CANCELLED" && activeSession?.status !== "CANCELED" && (
        <p role="status" className="text-sm text-[#B8C4D6]">
          Loading saved alerts…
        </p>
      )}

      {isScopeAllowed && !loading && visible.length === 0 && activeSession?.status !== "SCHEDULED" && activeSession?.status !== "CANCELLED" && activeSession?.status !== "CANCELED" && (
        <div role="status" className="np-card text-sm text-[#B8C4D6] space-y-1.5">
          <p className="font-semibold text-[#34D399] flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-[#34D399] shrink-0" />
            {alerts.length === 0
              ? selectedSessionId
                ? activeSession?.status === "COMPLETED"
                  ? "No archived incidents recorded for this completed session."
                  : "No alerts recorded for this session."
                : examId
                  ? "No saved alerts for this exam."
                  : "No alerts recorded across all authorized examinations."
              : "No alerts match these filters."}
          </p>
          <p className="text-[13px] text-[#94A3B8]">
            {alerts.length === 0
              ? "No alerts recorded in this scope. (Note: Zero alerts does not guarantee candidate compliance; continuous invigilator vigilance remains required.)"
              : "Try adjusting your search query filter."}
          </p>
        </div>
      )}

      {/* Alert Feed List */}
      {isScopeAllowed && visible.length > 0 && (
        <ul className="space-y-4" aria-label="Exam alert list">
          {visible.map((item) => {
            const isTerminal = item.status === "RESOLVED" || item.status === "DISMISSED";
            const isNew = item.status === "NEW" || item.status === "UNACKNOWLEDGED";
            const isTimelineOpen = expandedTimelineId === item.id;

            return (
              <li
                key={item.id}
                className="np-card space-y-3.5 hover:border-[#425470] transition-colors"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1.5 max-w-2xl">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-semibold text-[15px] text-[#F1F5F9]">{item.title}</h2>
                      <SeverityBadge severity={item.severity} />
                      <StatusBadge status={item.status} />
                      <SourceBadge source={item.source} />
                      {(item.occurrence_count || 1) > 1 && (
                        <span className="np-badge np-badge-warning">
                          {item.occurrence_count}x Repeated
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-[#B8C4D6] leading-relaxed">{item.message}</p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {/* Primary Lifecycle Controls */}
                    {isNew && (
                      <button
                        className={button}
                        disabled={Boolean(actionId)}
                        onClick={() => void handleAcknowledge(item, false)}
                      >
                        <BellRing aria-hidden className="h-4 w-4 text-[#60A5FA]" /> Acknowledge
                      </button>
                    )}

                    {!isTerminal && (
                      <button
                        type="button"
                        className={button}
                        disabled={Boolean(actionId)}
                        onClick={(e) =>
                          setActiveInvestigation({
                            alert: item,
                            triggerEl: e.currentTarget,
                          })
                        }
                      >
                        <Search aria-hidden className="h-4 w-4 text-[#60A5FA]" /> Investigate
                      </button>
                    )}

                    {!isTerminal && (
                      <button
                        type="button"
                        className="np-btn np-btn-sm bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
                        disabled={Boolean(actionId)}
                        onClick={(e) =>
                          setActiveAction({
                            alert: item,
                            type: "RESOLVE",
                            triggerEl: e.currentTarget,
                          })
                        }
                      >
                        <CheckCircle2 aria-hidden className="h-4 w-4" /> Resolve
                      </button>
                    )}

                    {!isTerminal && (
                      <button
                        type="button"
                        className={button}
                        disabled={Boolean(actionId)}
                        onClick={(e) =>
                          setActiveAction({
                            alert: item,
                            type: "DISMISS",
                            triggerEl: e.currentTarget,
                          })
                        }
                      >
                        <XCircle aria-hidden className="h-4 w-4 text-[#F87171]" /> Dismiss
                      </button>
                    )}

                    {item.status === "ACKNOWLEDGED" && (
                      <span className="inline-flex items-center gap-1.5 text-[13px] text-[#FBBF24] font-medium">
                        <CheckCircle2 aria-hidden className="h-4 w-4" /> Acknowledged
                      </span>
                    )}

                    {item.status === "RESOLVED" && (
                      <span className="inline-flex items-center gap-1.5 text-[13px] text-[#34D399] font-medium">
                        <CheckCircle2 aria-hidden className="h-4 w-4" /> Resolved
                      </span>
                    )}

                    {item.status === "DISMISSED" && (
                      <span className="inline-flex items-center gap-1.5 text-[13px] text-[#94A3B8] font-medium">
                        <XCircle aria-hidden className="h-4 w-4" /> Dismissed
                      </span>
                    )}
                  </div>
                </div>

                {/* Metadata & References */}
                <div className="flex flex-wrap items-center justify-between text-[13px] text-[#94A3B8] border-t border-[#303D52] pt-3 gap-3">
                  <div className="flex flex-wrap items-center gap-4">
                    <span>Observed: <span className="text-[#B8C4D6]">{formatTime(item.created_at)}</span></span>
                    <span>Student: <span className="text-[#F1F5F9] font-medium">{item.student_number || item.student_id || "Room Observation (Unassigned)"}</span></span>
                    <span className="font-mono">Attempt: {item.attempt_id}</span>
                    {item.confidence !== undefined && item.confidence !== null && (
                      <span>Confidence: <span className="text-[#F1F5F9] font-medium">{(item.confidence * 100).toFixed(0)}%</span></span>
                    )}
                  </div>

                  <div className="flex items-center gap-4">
                    <button
                      type="button"
                      onClick={(e) =>
                        setActiveEvidenceState({
                          alert: item,
                          triggerEl: e.currentTarget,
                        })
                      }
                      className="text-[#60A5FA] hover:text-[#93C5FD] font-medium inline-flex items-center gap-1.5"
                    >
                      <Lock className="h-3.5 w-3.5" /> View Evidence ({item.evidence_refs?.length || (item.evidence_data ? 1 : 0)})
                    </button>
                    <button
                      onClick={() => void toggleTimeline(item)}
                      className="text-[#B8C4D6] hover:text-[#F1F5F9] font-medium inline-flex items-center gap-1.5"
                    >
                      <History className="h-3.5 w-3.5" />
                      Audit Trail
                      {isTimelineOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                </div>

                {/* Collapsible Timeline */}
                {isTimelineOpen && (
                  <div className="pt-3 border-t border-[#303D52] bg-[#101625] rounded-lg p-4">
                    <AlertHistoryTimeline history={item.history || []} />
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {/* Modals & Drawers */}
      {showManualModal && (
        <ManualAlertModal
          examId={examId}
          returnFocusTo={manualModalTrigger}
          onSubmit={handleManualAlertSubmit}
          onClose={() => {
            setShowManualModal(false);
            setManualModalTrigger(null);
          }}
        />
      )}

      {activeEvidenceState && (
        <AlertEvidenceViewer
          evidenceList={extractAlertEvidence(activeEvidenceState.alert)}
          returnFocusTo={activeEvidenceState.triggerEl}
          onClose={() => setActiveEvidenceState(null)}
        />
      )}

      {activeInvestigation && (
        <AlertInvestigationDrawer
          alert={activeInvestigation.alert}
          actionBusy={Boolean(actionId)}
          returnFocusTo={activeInvestigation.triggerEl}
          onSyncAlert={syncUpdatedAlert}
          onAcknowledge={(target) => handleAcknowledge(target, false)}
          onStartInvestigation={handleDrawerStartInvestigation}
          onAddNote={handleDrawerAddNote}
          onOpenResolve={(target, triggerEl) =>
            setActiveAction({ alert: target, type: "RESOLVE", triggerEl })
          }
          onOpenDismiss={(target, triggerEl) =>
            setActiveAction({ alert: target, type: "DISMISS", triggerEl })
          }
          onClose={() => setActiveInvestigation(null)}
        />
      )}

      {activeAction && (
        <AlertActionModal
          alert={activeAction.alert}
          actionType={activeAction.type}
          returnFocusTo={activeAction.triggerEl}
          onConfirm={handleModalAction}
          onClose={() => setActiveAction(null)}
        />
      )}
    </div>
  );
}
