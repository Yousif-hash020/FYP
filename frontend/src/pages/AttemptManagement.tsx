import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { isAxiosError } from "axios";
import { ClipboardCheck } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import { ViewportDrawer } from "../components/ui/ViewportOverlay";
import StudentCapturePanel from "../components/StudentCapturePanel";
import LiveRequestsPanel from "../components/LiveRequestsPanel";
import RecordingPanel from "../components/RecordingPanel";
import VerificationPanel from "../components/VerificationPanel";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";
import { listExams, type Exam } from "../services/examService";
import {
  attemptHistory,
  eligibleExams,
  joinAttempt,
  listAttempts,
  readAttempt,
  staffCommand,
  studentCommand,
  type Attempt,
  type Command,
  type StudentCommand,
  type StaffAction,
  type StudentAction,
} from "../services/attemptService";

const button = "np-btn disabled:opacity-40";
const input = "np-input";
const final = (a: Attempt) =>
  ["SUBMITTED", "ENDED"].includes(a.effective_state);

export default function AttemptManagement() {
  const auth = useContext(AuthContext);
  const context = auth.authorization as AuthorizationContext | null;
  const student =
    context?.assignments.some((a) => a.role === "student") ?? false;
  const [exams, setExams] = useState<Exam[]>([]);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [selected, setSelected] = useState<Attempt | null>(null);
  const [selectedTrigger, setSelectedTrigger] = useState<HTMLElement | null>(null);
  const [examId, setExamId] = useState("");
  const [offset, setOffset] = useState(0);
  const [attemptOffset, setAttemptOffset] = useState(0);
  const [path, setPath] = useState<"standard" | "supervised">("standard");
  const [accepted, setAccepted] = useState(false);
  const [events, setEvents] = useState<
    Awaited<ReturnType<typeof attemptHistory>>["items"]
  >([]);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const device = useRef(crypto.randomUUID()); // Ephemeral conflict discriminator, no hardware fingerprint/storage.
  const selectedId = useRef<string | null>(null);
  const generation = useRef(0);
  const detailGeneration = useRef(0);
  const busyRef = useRef(false);
  const heldLeases = useRef(new Set<string>());
  const pending = useRef<{
    id: string;
    action: string;
    body: StudentCommand | Command;
  } | null>(null);

  const clear = useCallback(() => {
    selectedId.current = null;
    detailGeneration.current += 1;
    setSelected(null);
    setEvents([]);
    setAccepted(false);
  }, []);
  const refresh = useCallback(async () => {
    const current = ++generation.current;
    try {
      const page = student
        ? await eligibleExams(offset)
        : await listExams(offset);
      const records = student
        ? await listAttempts(undefined, attemptOffset)
        : examId
          ? await listAttempts(examId, attemptOffset)
          : { items: [] };
      if (current !== generation.current) return;
      setExams(page.items);
      setAttempts(records.items);
      setError("");
      const id = selectedId.current;
      if (id) {
        const detail = ++detailGeneration.current;
        const value = await readAttempt(id);
        if (
          current === generation.current &&
          detail === detailGeneration.current &&
          id === selectedId.current
        ) {
          setSelected(value);
          if (!value.acknowledgement_current) setAccepted(false);
        }
      }
    } catch (e) {
      if (current !== generation.current) return;
      setExams([]);
      setAttempts([]);
      clear();
      setError(apiErrorMessage(e));
    }
  }, [student, offset, examId, attemptOffset, clear]);
  useEffect(() => {
    void refresh();
    const timer = setInterval(() => {
      if (!busyRef.current) void refresh();
    }, 15000);
    return () => {
      clearInterval(timer);
      generation.current += 1;
      detailGeneration.current += 1;
    };
  }, [refresh]);

  const open = useCallback(
    async (id: string) => {
      clear();
      selectedId.current = id;
      setHistoryOffset(0);
      const current = ++detailGeneration.current;
      try {
        const value = await readAttempt(id);
        if (current === detailGeneration.current && selectedId.current === id)
          setSelected(value);
      } catch (e) {
        if (current === detailGeneration.current) {
          clear();
          setError(apiErrorMessage(e));
        }
      }
    },
    [clear],
  );
  useEffect(() => {
    const id = selected?.id;
    if (!id) return;
    let active = true;
    void attemptHistory(id, historyOffset)
      .then((data) => {
        if (active && id === selectedId.current) setEvents(data.items);
      })
      .catch((e) => {
        if (active) {
          clear();
          setError(apiErrorMessage(e));
        }
      });
    return () => {
      active = false;
    };
  }, [selected?.id, selected?.revision, historyOffset, clear]);

  async function mutate(action: StudentAction | StaffAction) {
    if (!selected || busyRef.current) return;
    if (
      action === "end" &&
      !window.confirm(
        "End this attempt? This is not a grade or misconduct finding.",
      )
    )
      return;
    // An older list refresh must not begin a selected-detail read while this
    // command is pending and invalidate its accepted state update.
    generation.current += 1;
    busyRef.current = true;
    setBusy(true);
    setError("");
    const id = selected.id;
    const base = {
      command_id: crypto.randomUUID(),
      expected_revision: selected.revision,
    };
    const body = student
      ? {
          ...base,
          device_id: device.current,
          lease_generation: selected.lease_generation,
          ...(action === "check_in" ? { path } : {}),
          ...(action === "acknowledge"
            ? { policy_version: selected.current_policy_version }
            : {}),
        }
      : base;
    const request =
      pending.current?.id === id && pending.current.action === action
        ? pending.current.body
        : body;
    pending.current = { id, action, body: request };
    const detail = ++detailGeneration.current;
    try {
      const value = student
        ? await studentCommand(
            id,
            action as StudentAction,
            request as StudentCommand,
          )
        : await staffCommand(id, action as StaffAction, request);
      pending.current = null;
      if (student && ["check_in", "rejoin"].includes(action))
        heldLeases.current.add(id);
      if (["disconnect", "submit", "end"].includes(action))
        heldLeases.current.delete(id);
      if (detail === detailGeneration.current && selectedId.current === id) {
        setSelected(value);
        setAttempts((items) =>
          items.map((item) => (item.id === id ? value : item)),
        );
      }
    } catch (e) {
      if (isAxiosError(e) && e.response) pending.current = null;
      if (detail === detailGeneration.current) setError(apiErrorMessage(e));
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }
  async function join(eid: string) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError("");
    try {
      const value = await joinAttempt(eid);
      await open(value.id);
    } catch (e) {
      clear();
      setError(apiErrorMessage(e));
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }
  const owned = selected?.student_id === context?.principal.id;
  const heartbeatId = selected?.id;
  const heartbeatState = selected?.state;
  const heartbeatRevision = selected?.revision;
  const heartbeatGeneration = selected?.lease_generation;
  useEffect(() => {
    if (
      !student ||
      !owned ||
      !heartbeatId ||
      !heartbeatRevision ||
      !heartbeatGeneration ||
      !["CHECK_IN", "READY", "ACTIVE"].includes(heartbeatState ?? "")
    )
      return;
    let live = true;
    const timer = setInterval(async () => {
      if (busyRef.current || !heldLeases.current.has(heartbeatId)) return;
      busyRef.current = true;
      const detail = ++detailGeneration.current;
      try {
        const value = await studentCommand(heartbeatId, "heartbeat", {
          command_id: crypto.randomUUID(),
          expected_revision: heartbeatRevision,
          device_id: device.current,
          lease_generation: heartbeatGeneration,
        });
        if (
          live &&
          detail === detailGeneration.current &&
          selectedId.current === heartbeatId
        ) {
          setSelected(value);
          setAttempts((items) =>
            items.map((item) => (item.id === heartbeatId ? value : item)),
          );
        }
      } catch (e) {
        if (live && detail === detailGeneration.current) {
          setError(apiErrorMessage(e));
          if (isAxiosError(e) && [401, 403].includes(e.response?.status ?? 0)) {
            heldLeases.current.delete(heartbeatId);
            clear();
          }
        }
      } finally {
        busyRef.current = false;
      }
    }, 20000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [
    student,
    owned,
    heartbeatId,
    heartbeatState,
    heartbeatRevision,
    heartbeatGeneration,
    clear,
  ]);
  return (
    <div className="space-y-6 w-full">
      <div>
        <h1 className="np-page-title flex gap-3 items-center">
          <ClipboardCheck className="w-7 h-7 text-[#60A5FA]" />
          Attempt &amp; check-in
        </h1>
        <p className="text-[#B8C4D6] text-[14px] mt-1.5">
          Server-controlled UTC timing. Network loss is uncertainty, never
          misconduct.
        </p>
      </div>
      <div
        role="note"
        className="np-card p-5 text-[14px] text-[#B8C4D6] leading-relaxed"
      >
        Synthetic development only. Models are not configured: NOT_ANALYZED.
        Identity verification is not implemented. READY means workflow
        readiness, not verified identity. Media capture requires your explicit
        source choices during an eligible active attempt. University
        privacy/monitoring approval is required before real use.
      </div>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-400/35 bg-red-500/10 p-4 text-[14px] text-[#F87171]"
        >
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <button
          className={button}
          disabled={busy}
          onClick={() => void refresh()}
        >
          Refresh attempts
        </button>
        <button
          className={button}
          disabled={busy || offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 20))}
        >
          Previous exams
        </button>
        <button
          className={button}
          disabled={busy || exams.length < 20}
          onClick={() => setOffset(offset + 20)}
        >
          Next exams
        </button>
      </div>
      {student ? (
        <div className="grid md:grid-cols-2 gap-5">
          {exams.map((exam) => (
            <div className="np-card-interactive p-5 space-y-2.5" key={exam.id}>
              <h2 className="text-[16px] font-semibold text-[#F1F5F9]">
                {exam.title}
              </h2>
              <p className="text-[14px] text-[#B8C4D6]">
                {exam.course} · policy v{exam.policy_version}
              </p>
              <p className="text-[#94A3B8] text-[13px] font-mono break-all">
                UTC: {exam.start_at} → {exam.end_at}
              </p>
              <button
                className="np-btn np-btn-primary mt-2"
                disabled={busy}
                onClick={(e) => {
                  setSelectedTrigger(e.currentTarget);
                  void join(exam.id);
                }}
              >
                Join / resume
              </button>
            </div>
          ))}
        </div>
      ) : (
        <div className="np-card p-5 max-w-xl">
          <label className="np-label block">
            Assigned exam oversight
            <select
              aria-label="Assigned exam oversight"
              className="np-select mt-2"
              value={examId}
              disabled={busy}
              onChange={(e) => {
                clear();
                setExamId(e.target.value);
                setAttemptOffset(0);
              }}
            >
              <option value="">Choose an authorized exam</option>
              {exams.map((exam) => (
                <option key={exam.id} value={exam.id}>
                  {exam.title}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      <section className="np-card p-6 space-y-4">
        <h2 className="np-section-title">
          {student ? "Your attempts" : "Authorized attempts"}
        </h2>
        <div className="space-y-2.5">
          {attempts.map((a) => (
            <button
              disabled={busy}
              className="border border-[#303D52] bg-[#101625] hover:bg-[#202C42] rounded-lg p-4 w-full text-left break-all disabled:opacity-40 transition-colors"
              key={a.id}
              onClick={(e) => {
                setSelectedTrigger(e.currentTarget);
                void open(a.id);
              }}
            >
              <div className="flex items-center justify-between gap-3 flex-wrap">
                <span className="text-[15px] font-semibold text-[#F1F5F9]">
                  {a.exam.title}
                </span>
                <span className="np-badge np-badge-info">{a.effective_state}</span>
              </div>
              <span className="block text-[12px] font-mono text-[#94A3B8] mt-1">
                Attempt ID: {a.id}
              </span>
            </button>
          ))}
        </div>
        <div className="flex gap-3 pt-1">
          <button
            className={button}
            disabled={busy || attemptOffset === 0}
            onClick={() => setAttemptOffset(Math.max(0, attemptOffset - 20))}
          >
            Previous attempts
          </button>
          <button
            className={button}
            disabled={busy || attempts.length < 20}
            onClick={() => setAttemptOffset(attemptOffset + 20)}
          >
            Next attempts
          </button>
        </div>
      </section>
      {selected && (
        <ViewportDrawer
          title={`${selected.exam.title} — ${selected.effective_state}`}
          ariaLabel="Attempt detail"
          closeLabel="Close attempt detail"
          icon={<ClipboardCheck className="w-5 h-5 text-[#60A5FA]" />}
          widthClass="sm:max-w-2xl lg:max-w-3xl"
          returnFocusTo={selectedTrigger}
          onClose={() => {
            clear();
            setSelectedTrigger(null);
          }}
          subtitle={
            <p className="text-[12px] font-mono text-[#94A3B8] break-all">
              Attempt ID: {selected.id} · recorded state {selected.state} ·
              revision {selected.revision} · lease generation{" "}
              {selected.lease_generation}
            </p>
          }
          footer={({ requestClose }) => (
            <button
              type="button"
              onClick={requestClose}
              className="np-btn np-btn-secondary ml-auto"
            >
              Close
            </button>
          )}
        >
          <section className="space-y-5" aria-label="Attempt detail">
          <div className="grid sm:grid-cols-2 gap-3 p-4 rounded-lg bg-[#101625] border border-[#303D52] text-[13px] text-[#B8C4D6]">
            <p className="break-all">Server UTC: <span className="font-mono text-[#F1F5F9]">{selected.server_time}</span></p>
            <p className="break-all">
              Start: <span className="font-mono text-[#F1F5F9]">{selected.exam.start_at}</span> · deadline: <span className="font-mono text-[#F1F5F9]">{selected.exam.end_at}</span>
            </p>
            <p>
              Path: <strong className="text-[#F1F5F9]">{selected.path}</strong> · supervised approval:{" "}
              <strong className="text-[#F1F5F9]">{selected.alternative_approved ? "approved" : "not approved"}</strong>
            </p>
            <p>
              Current policy v{selected.current_policy_version} · acknowledged{" "}
              {selected.acknowledged_policy_version
                ? `v${selected.acknowledged_policy_version}`
                : "none"}
            </p>
          </div>
          <p className="text-[14px] text-[#B8C4D6]">
            {selected.exam.policy.coverage_notice}
          </p>
          {selected.exam.policy.recording_allowed && (
            <aside
              role="note"
              className="rounded-lg border border-amber-400/35 bg-amber-500/10 p-4 text-[14px] text-amber-100 space-y-1"
            >
              <strong className="text-[#FBBF24] block">Recording policy</strong>
              <p>{selected.exam.policy.recording_notice}</p>
              <p className="text-[13px] text-amber-200/80">
                Authorized recordings are retained for{" "}
                {selected.exam.policy.recording_retention_days} days, subject to
                approved holds.
              </p>
            </aside>
          )}
          <div className="space-y-1.5 text-[14px] text-[#B8C4D6]">
            <p>
              Camera:{" "}
              <strong className="text-[#F1F5F9]">
                {selected.exam.policy.camera_required
                  ? "required by policy"
                  : "not required"}
              </strong>
              ; screen:{" "}
              <strong className="text-[#F1F5F9]">
                {selected.exam.policy.screen_required
                  ? "required by policy"
                  : "not required"}
              </strong>
              . Capture is controlled by your explicit choices below.
            </p>
            <p>
              Allowed tools:{" "}
              <span className="text-[#F1F5F9]">
                {selected.exam.policy.allowed_tools?.join(", ") || "none specified"}
              </span>
            </p>
          </div>
          {student && owned && !final(selected) && (
            <div className="space-y-4 pt-2 border-t border-[#303D52]">
              {selected.state === "CREATED" && (
                <label className="np-label block max-w-xl">
                  Disclosed check-in path
                  <select
                    aria-label="Disclosed check-in path"
                    className="np-select mt-1.5"
                    value={path}
                    onChange={(e) =>
                      setPath(e.target.value as "standard" | "supervised")
                    }
                    disabled={busy}
                  >
                    <option value="standard">
                      Standard (identity checks not yet implemented)
                    </option>
                    <option value="supervised">
                      Request supervised non-biometric alternative
                    </option>
                  </select>
                </label>
              )}
              {["CHECK_IN", "READY"].includes(selected.effective_state) && (
                <label className="flex gap-3 items-start text-[14px] text-[#F1F5F9] cursor-pointer">
                  <input
                    type="checkbox"
                    className="w-4 h-4 mt-1 accent-[#2563EB] shrink-0"
                    checked={accepted}
                    disabled={busy}
                    onChange={(e) => setAccepted(e.target.checked)}
                  />
                  <span>
                    I have read the current policy v
                    {selected.current_policy_version} and coverage limitations.
                    This acknowledgement is not biometric consent or institutional
                    legal approval.
                  </span>
                </label>
              )}
              <div className="flex flex-wrap gap-3">
                {selected.state === "CREATED" && (
                  <button
                    className="np-btn np-btn-primary"
                    disabled={busy}
                    onClick={() => void mutate("check_in")}
                  >
                    Begin check-in
                  </button>
                )}
                {["CHECK_IN", "READY"].includes(selected.effective_state) && (
                  <button
                    className={button}
                    disabled={busy || !accepted}
                    onClick={() => void mutate("acknowledge")}
                  >
                    Acknowledge policy
                  </button>
                )}
                {selected.effective_state === "CHECK_IN" && (
                  <button
                    className="np-btn np-btn-primary"
                    disabled={busy || !selected.acknowledgement_current}
                    onClick={() => void mutate("ready")}
                  >
                    Mark workflow ready
                  </button>
                )}
                {selected.effective_state === "READY" && (
                  <button
                    className="np-btn np-btn-primary"
                    disabled={busy || !selected.acknowledgement_current}
                    onClick={() => void mutate("start")}
                  >
                    Start attempt
                  </button>
                )}
                {["CHECK_IN", "READY", "ACTIVE"].includes(
                  selected.effective_state,
                ) && (
                  <>
                    <button
                      className={button}
                      disabled={busy}
                      onClick={() => void mutate("heartbeat")}
                    >
                      Send heartbeat
                    </button>
                    <button
                      className={button}
                      disabled={busy}
                      onClick={() => void mutate("disconnect")}
                    >
                      Report disconnection
                    </button>
                  </>
                )}
                {["CHECK_IN", "READY", "ACTIVE", "DISCONNECTED"].includes(
                  selected.effective_state,
                ) && (
                  <button
                    className={button}
                    disabled={busy}
                    onClick={() => void mutate("rejoin")}
                  >
                    Rejoin same attempt
                  </button>
                )}
                {selected.effective_state === "ACTIVE" && (
                  <button
                    className="np-btn np-btn-primary"
                    disabled={busy}
                    onClick={() => void mutate("submit")}
                  >
                    Submit attempt
                  </button>
                )}
              </div>
              <p className="text-[13px] text-[#94A3B8]">
                Another device/session cannot silently take over. Ask assigned
                staff to authorize recovery. Keep this page open; prolonged gaps
                require supervision. Disconnections do not create misconduct
                findings.
              </p>
            </div>
          )}
          {!student && !final(selected) && (
            <div className="flex flex-wrap gap-3 pt-2 border-t border-[#303D52]">
              <button
                className={button}
                disabled={busy || selected.path !== "supervised"}
                onClick={() => void mutate("approve_alternative")}
              >
                Approve supervised alternative
              </button>
              <button
                className={button}
                disabled={busy}
                onClick={() => void mutate("recover")}
              >
                Authorize device recovery
              </button>
              <button
                className="np-btn np-btn-danger"
                disabled={busy}
                onClick={() => void mutate("end")}
              >
                End attempt
              </button>
            </div>
          )}
          {selected.effective_state === "INTERRUPTED" && (
            <p
              role="status"
              className="rounded-lg border border-amber-400/35 bg-amber-500/10 p-3.5 text-[14px] text-[#FBBF24]"
            >
              Connection status is uncertain. Assigned supervision is needed to
              resume; this is not misconduct.
            </p>
          )}
          {student && owned && (
            <VerificationPanel
              attempt={selected}
              deviceId={device.current}
              ownedLease={heldLeases.current.has(selected.id)}
              parentBusy={busy}
            />
          )}
          {student && owned && (
            <StudentCapturePanel
              key={`capture-${selected.id}`}
              attempt={selected}
              deviceId={device.current}
              ownedLease={heldLeases.current.has(selected.id)}
            />
          )}
          <div className="pt-2 border-t border-[#303D52] space-y-3">
            <h3 className="text-[16px] font-semibold text-[#F1F5F9]">Workflow history</h3>
            <RecordingPanel
              key={`recording-${selected.id}`}
              attempt={selected}
              student={student}
              canRecord={
                !student &&
                !!context?.assignments.some(
                  (assignment) =>
                    assignment.role === "invigilator" &&
                    ((assignment.scope_type === "exam" &&
                      assignment.scope_id === selected.exam.id) ||
                      (assignment.scope_type === "attempt" &&
                        assignment.scope_id === selected.id)),
                )
              }
            />
            {student && (
              <LiveRequestsPanel
                key={`requests-${selected.id}`}
                attempt={selected}
                staff={false}
              />
            )}
            <div className="space-y-2">
              {events.map((e) => (
                <p
                  key={e.id}
                  className="text-[13px] text-[#B8C4D6] p-3 rounded-lg bg-[#101625] border border-[#303D52] break-all"
                >
                  <span className="font-mono text-[#94A3B8]">{e.created_at}</span> ·{" "}
                  <strong className="text-[#F1F5F9]">{e.from_state} → {e.to_state}</strong> ·{" "}
                  {e.reason}
                </p>
              ))}
            </div>
            <div className="flex gap-3">
              <button
                className={button}
                disabled={busy || historyOffset === 0}
                onClick={() => setHistoryOffset(Math.max(0, historyOffset - 20))}
              >
                Previous events
              </button>
              <button
                className={button}
                disabled={busy || events.length < 20}
                onClick={() => setHistoryOffset(historyOffset + 20)}
              >
                Next events
              </button>
            </div>
          </div>
          </section>
        </ViewportDrawer>
      )}
    </div>
  );
}
