import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { isAxiosError } from "axios";
import { ClipboardCheck } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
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

const button =
  "glass-button border border-white/20 px-4 py-2 text-xs uppercase tracking-widest disabled:opacity-40";
const input = "bg-black border border-white/20 p-3 w-full text-white";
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
    <div className="space-y-6">
      <h1 className="text-3xl font-bold uppercase tracking-wide flex gap-3 items-center">
        <ClipboardCheck />
        Attempt &amp; check-in
      </h1>
      <p className="text-white/50">
        Server-controlled UTC timing. Network loss is uncertainty, never
        misconduct.
      </p>
      <div role="note" className="glass-panel p-4 text-white/60">
        Synthetic development only. Models are not configured: NOT_ANALYZED.
        Identity verification is not implemented. READY means workflow
        readiness, not verified identity. Media capture requires your explicit
        source choices during an eligible active attempt. University
        privacy/monitoring approval is required before real use.
      </div>
      {error && (
        <p role="alert" className="border border-white/30 p-4">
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
        <div className="grid md:grid-cols-2 gap-4">
          {exams.map((exam) => (
            <div className="glass-panel p-5" key={exam.id}>
              <h2 className="uppercase font-bold">{exam.title}</h2>
              <p>
                {exam.course} · policy v{exam.policy_version}
              </p>
              <p className="text-white/50 text-sm break-all">
                UTC: {exam.start_at} → {exam.end_at}
              </p>
              <button
                className={button + " mt-3"}
                disabled={busy}
                onClick={() => void join(exam.id)}
              >
                Join / resume
              </button>
            </div>
          ))}
        </div>
      ) : (
        <label className="block">
          Assigned exam oversight
          <select
            aria-label="Assigned exam oversight"
            className={input}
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
      )}
      <section className="glass-panel p-5 space-y-3">
        <h2 className="uppercase font-bold">
          {student ? "Your attempts" : "Authorized attempts"}
        </h2>
        {attempts.map((a) => (
          <button
            disabled={busy}
            className="border border-white/20 p-3 w-full text-left break-all disabled:opacity-40"
            key={a.id}
            onClick={() => void open(a.id)}
          >
            {a.exam.title} · {a.effective_state}
            <span className="block text-xs text-white/50">
              Attempt ID: {a.id}
            </span>
          </button>
        ))}
        <div className="flex gap-3">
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
        <section
          className="glass-panel p-5 space-y-4"
          aria-label="Attempt detail"
        >
          <h2 className="uppercase font-bold">
            {selected.exam.title} — {selected.effective_state}
          </h2>
          <p className="text-xs text-white/50 break-all">
            Attempt ID: {selected.id} · recorded state {selected.state} ·
            revision {selected.revision} · lease generation{" "}
            {selected.lease_generation}
          </p>
          <p className="break-all">Server UTC: {selected.server_time}</p>
          <p className="break-all">
            Start: {selected.exam.start_at} · deadline: {selected.exam.end_at}
          </p>
          <p>
            Path: {selected.path} · supervised approval:{" "}
            {selected.alternative_approved ? "approved" : "not approved"}
          </p>
          <p>
            Current policy v{selected.current_policy_version} · acknowledged{" "}
            {selected.acknowledged_policy_version
              ? `v${selected.acknowledged_policy_version}`
              : "none"}
          </p>
          <p className="text-white/60">
            {selected.exam.policy.coverage_notice}
          </p>
          {selected.exam.policy.recording_allowed && (
            <aside
              role="note"
              className="border border-amber-300/50 p-4 text-amber-100"
            >
              <strong>Recording policy</strong>
              <p>{selected.exam.policy.recording_notice}</p>
              <p>
                Authorized recordings are retained for{" "}
                {selected.exam.policy.recording_retention_days} days, subject to
                approved holds.
              </p>
            </aside>
          )}
          <p>
            Camera:{" "}
            {selected.exam.policy.camera_required
              ? "required by policy"
              : "not required"}
            ; screen:{" "}
            {selected.exam.policy.screen_required
              ? "required by policy"
              : "not required"}
            ; microphone:{" "}
            {selected.exam.policy.microphone_required
              ? "required by policy; approval needed"
              : "disabled"}
            . Capture is controlled by your explicit choices below.
          </p>
          <p>
            Allowed tools:{" "}
            {selected.exam.policy.allowed_tools?.join(", ") || "none specified"}
          </p>
          {student && owned && !final(selected) && (
            <>
              {selected.state === "CREATED" && (
                <label className="block">
                  Disclosed check-in path
                  <select
                    aria-label="Disclosed check-in path"
                    className={input}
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
                <label className="flex gap-3 items-start">
                  <input
                    type="checkbox"
                    checked={accepted}
                    disabled={busy}
                    onChange={(e) => setAccepted(e.target.checked)}
                  />
                  I have read the current policy v
                  {selected.current_policy_version} and coverage limitations.
                  This acknowledgement is not biometric consent or institutional
                  legal approval.
                </label>
              )}
              <div className="flex flex-wrap gap-3">
                {selected.state === "CREATED" && (
                  <button
                    className={button}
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
                    className={button}
                    disabled={busy || !selected.acknowledgement_current}
                    onClick={() => void mutate("ready")}
                  >
                    Mark workflow ready
                  </button>
                )}
                {selected.effective_state === "READY" && (
                  <button
                    className={button}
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
                    className={button}
                    disabled={busy}
                    onClick={() => void mutate("submit")}
                  >
                    Submit attempt
                  </button>
                )}
              </div>
              <p className="text-white/50">
                Another device/session cannot silently take over. Ask assigned
                staff to authorize recovery. Keep this page open; prolonged gaps
                require supervision. Disconnections do not create misconduct
                findings.
              </p>
            </>
          )}
          {!student && !final(selected) && (
            <div className="flex flex-wrap gap-3">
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
                className={button}
                disabled={busy}
                onClick={() => void mutate("end")}
              >
                End attempt
              </button>
            </div>
          )}
          {selected.effective_state === "INTERRUPTED" && (
            <p role="status">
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
              key={selected.id}
              attempt={selected}
              deviceId={device.current}
              ownedLease={heldLeases.current.has(selected.id)}
            />
          )}
          <h3 className="uppercase font-bold">Workflow history</h3>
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
              key={selected.id}
              attempt={selected}
              staff={false}
            />
          )}
          {events.map((e) => (
            <p key={e.id} className="text-sm break-all">
              {e.created_at} · {e.from_state} → {e.to_state} · {e.reason}
            </p>
          ))}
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
        </section>
      )}
    </div>
  );
}
