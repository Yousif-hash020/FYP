import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, Plus, Video } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import VerificationPolicyFields from "../components/VerificationPolicyFields";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";
import {
  createExam,
  enrollRoster,
  listExams,
  participants,
  policyHistory,
  readExam,
  setParticipant,
  setPolicy,
  transitionExam,
  updateExam,
  type Exam,
  type ExamCreate,
  type MonitoringPolicy,
} from "../services/examService";

const input =
  "bg-black border border-white/20 px-3 py-2 text-white text-sm w-full focus:outline-none focus:border-white/60";
const button =
  "glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white disabled:opacity-40";
const notice =
  "Models are not configured. This exam has not been analyzed. A supervised alternative is available.";

function localDate(value: string) {
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}

function PolicyFields({
  policy,
  onChange,
}: {
  policy: MonitoringPolicy;
  onChange: (value: MonitoringPolicy) => void;
}) {
  return (
    <fieldset className="space-y-3 border border-white/10 p-4">
      <legend>Disclosed monitoring policy</legend>
      {(["camera_required", "screen_required"] as const).map((key) => (
        <label key={key} className="flex gap-3 items-center">
          <input
            type="checkbox"
            checked={policy[key]}
            onChange={(e) => onChange({ ...policy, [key]: e.target.checked })}
          />
          {key === "camera_required"
            ? "Camera required"
            : "Screen sharing required"}
        </label>
      ))}
      <p className="text-white/50 text-sm">
        Supervised alternative remains available. Flags do not start capture.
      </p>
      <label className="flex gap-3 items-center">
        <input
          type="checkbox"
          checked={policy.live_requests_allowed ?? false}
          onChange={(e) =>
            onChange({ ...policy, live_requests_allowed: e.target.checked })
          }
        />
        Allow invigilator messages and supervised review requests
      </label>
      <label className="block">
        Allowed tools (comma separated)
        <input
          className={input}
          value={policy.allowed_tools?.join(", ") ?? ""}
          maxLength={2400}
          onChange={(e) =>
            onChange({
              ...policy,
              allowed_tools: e.target.value
                .split(",")
                .map((v) => v.trim())
                .filter(Boolean),
            })
          }
        />
      </label>
      <label className="flex gap-3 items-center">
        <input
          type="checkbox"
          checked={policy.recording_allowed ?? false}
          onChange={(e) =>
            onChange({ ...policy, recording_allowed: e.target.checked })
          }
        />
        Allow disclosed recording of required sources
      </label>
      {policy.recording_allowed && (
        <>
          <label className="block">
            Recording notice
            <textarea
              className={input}
              required
              maxLength={500}
              value={policy.recording_notice ?? ""}
              onChange={(e) =>
                onChange({ ...policy, recording_notice: e.target.value })
              }
            />
          </label>
          <label className="block">
            Recording retention (days)
            <input
              className={input}
              type="number"
              required
              min={1}
              max={30}
              value={policy.recording_retention_days ?? 7}
              onChange={(e) =>
                onChange({
                  ...policy,
                  recording_retention_days: Number(e.target.value),
                })
              }
            />
          </label>
        </>
      )}
      <label className="block">
        Coverage notice
        <textarea
          className={input}
          required
          maxLength={500}
          value={policy.coverage_notice}
          onChange={(e) =>
            onChange({ ...policy, coverage_notice: e.target.value })
          }
        />
      </label>
      <VerificationPolicyFields
        value={policy.verification ?? null}
        onChange={(verification) => onChange({ ...policy, verification })}
      />
    </fieldset>
  );
}

function ScheduleForm({
  exam,
  busy,
  save,
  cancel,
}: {
  exam: Exam | null;
  busy: boolean;
  save: (body: ExamCreate) => void;
  cancel: () => void;
}) {
  const tomorrow = new Date(Date.now() + 86400000).toISOString();
  const [title, setTitle] = useState(exam?.title ?? "");
  const [course, setCourse] = useState(exam?.course ?? "");
  const [start, setStart] = useState(localDate(exam?.start_at ?? tomorrow));
  const [end, setEnd] = useState(
    localDate(exam?.end_at ?? new Date(Date.now() + 90000000).toISOString()),
  );
  const [policy, changePolicy] = useState<MonitoringPolicy>(
    exam?.policy ?? {
      schema_version: "1.0",
      camera_required: true,
      screen_required: false,
      live_requests_allowed: false,
      recording_allowed: false,
      recording_notice: null,
      recording_retention_days: 7,
      supervised_alternative: true,
      allowed_tools: [],
      coverage_notice: notice,
    },
  );
  return (
    <form
      aria-label={exam ? "Edit exam schedule" : "Create exam"}
      className="glass-panel p-5 space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        save({
          title,
          course,
          start_at: new Date(start).toISOString(),
          end_at: new Date(end).toISOString(),
          policy,
        });
      }}
    >
      <label className="block">
        Exam title
        <input
          className={input}
          required
          maxLength={120}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </label>
      <label className="block">
        Course
        <input
          className={input}
          required
          maxLength={120}
          value={course}
          onChange={(e) => setCourse(e.target.value)}
        />
      </label>
      <p className="text-white/50 text-sm">
        Enter your local time (
        {Intl.DateTimeFormat().resolvedOptions().timeZone}); API stores UTC.
        Duration: 1 minute–8 hours.
      </p>
      <label className="block">
        Start (local time)
        <input
          type="datetime-local"
          className={input}
          required
          value={start}
          onChange={(e) => setStart(e.target.value)}
        />
      </label>
      <label className="block">
        End (local time)
        <input
          type="datetime-local"
          className={input}
          required
          value={end}
          onChange={(e) => setEnd(e.target.value)}
        />
      </label>
      {!exam && <PolicyFields policy={policy} onChange={changePolicy} />}
      <div className="flex gap-3">
        <button className={button} disabled={busy}>
          Save schedule
        </button>
        <button
          type="button"
          className={button}
          disabled={busy}
          onClick={cancel}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}

function PolicyEditor({
  exam,
  busy,
  save,
}: {
  exam: Exam;
  busy: boolean;
  save: (policy: MonitoringPolicy) => void;
}) {
  const [policy, changePolicy] = useState(exam.policy);
  const frozen =
    exam.status === "closed" || Date.parse(exam.start_at) <= Date.now();
  return (
    <form
      className="space-y-3"
      aria-label="New policy version"
      onSubmit={(event) => {
        event.preventDefault();
        save(policy);
      }}
    >
      {frozen && (
        <p className="text-sm leading-6 text-white/75">
          This policy is read-only after the exam starts or closes.
        </p>
      )}
      <fieldset disabled={busy || frozen} className="min-w-0 space-y-3">
        <PolicyFields policy={policy} onChange={changePolicy} />
      </fieldset>
      <button className={button} disabled={busy || frozen}>
        Save new policy version
      </button>
    </form>
  );
}

export default function ExamManagement() {
  const context = useContext(AuthContext);
  const authorization = context.authorization as AuthorizationContext | null;
  const [exams, setExams] = useState<Exam[]>([]);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<Exam | null>(null);
  const [form, setForm] = useState<"create" | "edit" | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [students, setStudents] = useState<string[]>([]);
  const [staff, setStaff] = useState<string[]>([]);
  const [studentOffset, setStudentOffset] = useState(0);
  const [staffOffset, setStaffOffset] = useState(0);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [history, setHistory] = useState<
    Awaited<ReturnType<typeof policyHistory>>["items"]
  >([]);
  const [studentId, setStudentId] = useState("");
  const [staffId, setStaffId] = useState("");
  const [rosterId, setRosterId] = useState("");
  const generation = useRef(0);
  const detailGeneration = useRef(0);
  const selectedId = useRef<string | null>(null);
  const busyRef = useRef(false);
  const canCreate =
    authorization?.assignments.some(
      (a) =>
        a.scope_type === "institution" &&
        a.scope_id === authorization.principal.institution_id &&
        ["university_admin", "exam_admin"].includes(a.role),
    ) ?? false;
  const canManage =
    canCreate ||
    (authorization?.assignments.some(
      (a) =>
        a.role === "exam_admin" &&
        a.scope_type === "exam" &&
        a.scope_id === selected?.id,
    ) ??
      false);

  const clearDetail = useCallback(() => {
    detailGeneration.current++;
    selectedId.current = null;
    setSelected(null);
    setStudents([]);
    setStaff([]);
    setHistory([]);
    setForm(null);
  }, []);
  const refresh = useCallback(async () => {
    const current = ++generation.current;
    setLoading(true);
    try {
      const result = await listExams(offset);
      if (current !== generation.current) return;
      setExams(result.items);
      if (
        selectedId.current &&
        !result.items.some((exam) => exam.id === selectedId.current)
      )
        clearDetail();
    } catch (err) {
      if (current === generation.current) {
        setExams([]);
        clearDetail();
        setError(apiErrorMessage(err));
      }
    } finally {
      if (current === generation.current) setLoading(false);
    }
  }, [offset, clearDetail]);
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      if (!busyRef.current) void refresh();
    }, 15000);
    return () => {
      window.clearInterval(timer);
      generation.current++;
      detailGeneration.current++;
    };
  }, [refresh]);
  const open = useCallback(
    async (eid: string) => {
      const current = ++detailGeneration.current;
      try {
        const [exam, enrolled, assigned, policies] = await Promise.all([
          readExam(eid),
          participants(eid, "enrollments", studentOffset),
          participants(eid, "invigilators", staffOffset),
          policyHistory(eid, historyOffset),
        ]);
        if (current !== detailGeneration.current) return;
        selectedId.current = eid;
        setSelected(exam);
        setStudents(enrolled.principal_ids);
        setStaff(assigned.principal_ids);
        setHistory(policies.items);
      } catch (err) {
        if (current === detailGeneration.current) {
          clearDetail();
          setError(apiErrorMessage(err));
        }
      }
    },
    [studentOffset, staffOffset, historyOffset, clearDetail],
  );
  useEffect(() => {
    if (selectedId.current) void open(selectedId.current);
  }, [open]);

  async function act(work: () => Promise<Exam>) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError("");
    try {
      const exam = await work();
      setForm(null);
      await open(exam.id);
      await refresh();
    } catch (err) {
      clearDetail();
      setError(apiErrorMessage(err));
      await refresh();
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }
  function select(eid: string) {
    clearDetail();
    selectedId.current = eid;
    setStudentOffset(0);
    setStaffOffset(0);
    setHistoryOffset(0);
    void open(eid);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold uppercase tracking-widest flex gap-3 items-center">
            <CalendarClock /> Exam &amp; Policy Management
          </h1>
          <p className="text-white/50 text-sm mt-2">
            Institution-scoped UTC schedules. Publication is authorized by the
            server.
          </p>
        </div>
        {canCreate && (
          <div className="flex gap-2">
            <Link
              to="/app/sessions?create=1"
              className="glass-button px-4 py-2 text-xs uppercase tracking-widest border border-blue-500 bg-blue-600/30 text-white flex items-center gap-1.5 hover:bg-blue-600/50"
            >
              <Plus className="inline w-4" /> Create &amp; Schedule Exam
            </Link>
            <button
              className={button}
              disabled={busy}
              onClick={() => {
                clearDetail();
                setForm("create");
              }}
            >
              Draft Only
            </button>
          </div>
        )}
      </div>
      <p className="glass-panel p-4 text-white/60 text-sm">
        Development uses synthetic data only. AI models are not configured; no
        exam analysis or live media is implemented. University monitoring-policy
        approval is still required.
      </p>
      {error && (
        <p role="alert" className="glass-panel p-4 text-red-300">
          {error}
        </p>
      )}
      {form && (
        <ScheduleForm
          key={form === "create" ? "create" : selected?.id}
          exam={form === "edit" ? selected : null}
          busy={busy}
          cancel={() => setForm(null)}
          save={(body) =>
            void act(() =>
              form === "edit" && selected
                ? updateExam(selected.id, {
                    title: body.title,
                    course: body.course,
                    start_at: body.start_at,
                    end_at: body.end_at,
                    expected_revision: selected.revision,
                  })
                : createExam(body),
            )
          }
        />
      )}
      <div className="flex gap-3">
        <button
          className={button}
          disabled={busy}
          onClick={() => {
            setError("");
            void refresh();
          }}
        >
          Refresh exams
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
      {loading && <p role="status">Loading authorized exams…</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {exams.map((exam) => (
          <article
            key={exam.id}
            className="glass-panel p-5 border-white/10 space-y-3"
          >
            <h2 className="uppercase tracking-widest font-bold flex items-center gap-2">
              <Video className="w-4" />
              {exam.title}
            </h2>
            <p>
              {exam.course} · {exam.status} · policy v{exam.policy_version}
            </p>
            <div className="text-xs font-mono space-y-1 border-t border-b border-white/5 py-2">
              <div className="flex justify-between">
                <span className="text-white/40">Window:</span>
                <span className="text-emerald-400 font-bold">
                  {new Date(exam.start_at).toLocaleDateString()} {new Date(exam.start_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} – {new Date(exam.end_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">Time Zone:</span>
                <span className="text-white/80">{exam.timezone || "UTC"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">Invigilator:</span>
                <span className="text-blue-300 font-bold">{exam.invigilator_name || "Pending Assignment"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">Enrolled:</span>
                <span className="text-white/90">{exam.participant_count ?? "—"} students</span>
              </div>
            </div>
            <button
              className={button}
              disabled={busy}
              onClick={() => select(exam.id)}
              aria-label={`Open ${exam.title}`}
            >
              Details
            </button>
          </article>
        ))}
      </div>
      {!loading && exams.length === 0 && <p>No authorized exams available.</p>}
      {selected && (
        <section
          aria-label="Exam details"
          className="glass-panel p-5 space-y-5"
        >
          <h2 className="font-bold uppercase tracking-widest">
            {selected.title} — {selected.status}
          </h2>
          <p className="font-mono text-xs break-all">
            Exam ID: {selected.id} · revision {selected.revision} · policy v
            {selected.policy_version}
          </p>
          <div className="p-3 bg-white/5 border border-white/10 text-xs font-mono space-y-1.5">
            <div>
              <span className="text-white/40">Scheduled Window:</span>{" "}
              <strong className="text-emerald-400">
                {new Date(selected.start_at).toLocaleDateString()} {new Date(selected.start_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} – {new Date(selected.end_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} ({selected.timezone || "UTC"})
              </strong>
            </div>
            <div>
              <span className="text-white/40">Assigned Primary Invigilator:</span>{" "}
              <strong className="text-blue-300">{selected.invigilator_name || "Pending Assignment"}</strong>
            </div>
            <div>
              <span className="text-white/40">Enrolled Candidates:</span>{" "}
              <strong className="text-white">{selected.participant_count ?? students.length} students</strong>
            </div>
          </div>
          <p>{selected.policy.coverage_notice}</p>
          <p className="text-sm text-white/50">
            Camera:{" "}
            {selected.policy.camera_required ? "required" : "not required"};
            screen:{" "}
            {selected.policy.screen_required ? "required" : "not required"}.
            Supervised alternative available.
          </p>
          {canManage && (
            <div className="flex gap-3 flex-wrap">
              <button
                className={button}
                disabled={busy || selected.status !== "draft"}
                onClick={() => setForm("edit")}
              >
                Edit schedule
              </button>
              <button
                className={button}
                disabled={busy || selected.status !== "draft"}
                onClick={() =>
                  void act(() => transitionExam(selected, "publish"))
                }
              >
                Publish exam
              </button>
              <button
                className={button}
                disabled={busy || selected.status === "closed"}
                onClick={() => {
                  if (
                    window.confirm(
                      "Close this exam? This is not an academic outcome.",
                    )
                  )
                    void act(() => transitionExam(selected, "close"));
                }}
              >
                Close exam
              </button>
            </div>
          )}
          <h3 className="uppercase tracking-widest">Enrolled students</h3>
          <ul>
            {students.map((pid) => (
              <li
                key={pid}
                className="flex gap-3 items-center py-2 text-xs break-all"
              >
                <span>{pid}</span>
                {canManage && (
                  <button
                    className={button}
                    disabled={busy || selected.status !== "draft"}
                    aria-label={`Remove student ${pid}`}
                    onClick={() =>
                      void act(() =>
                        setParticipant(selected, "enrollments", pid, true),
                      )
                    }
                  >
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            <button
              className={button}
              disabled={busy || !studentOffset}
              onClick={() => setStudentOffset(Math.max(0, studentOffset - 20))}
            >
              Previous students
            </button>
            <button
              className={button}
              disabled={busy || students.length < 20}
              onClick={() => setStudentOffset(studentOffset + 20)}
            >
              Next students
            </button>
          </div>
          {canManage && (
            <>
              <form
                className="flex flex-col gap-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  void act(() =>
                    setParticipant(selected, "enrollments", studentId),
                  );
                }}
              >
                <label>
                  Student internal ID
                  <input
                    className={input}
                    required
                    maxLength={36}
                    value={studentId}
                    onChange={(e) => setStudentId(e.target.value)}
                  />
                </label>
                <button
                  className={button}
                  disabled={busy || selected.status !== "draft"}
                >
                  Enroll student
                </button>
              </form>
              <form
                className="flex flex-col gap-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  void act(() => enrollRoster(selected, rosterId));
                }}
              >
                <label>
                  Roster internal ID
                  <input
                    className={input}
                    required
                    maxLength={36}
                    value={rosterId}
                    onChange={(e) => setRosterId(e.target.value)}
                  />
                </label>
                <button
                  className={button}
                  disabled={busy || selected.status !== "draft"}
                >
                  Enroll roster
                </button>
              </form>
            </>
          )}
          <h3 className="uppercase tracking-widest">Assigned invigilators</h3>
          <ul>
            {staff.map((pid) => (
              <li
                key={pid}
                className="flex gap-3 items-center py-2 text-xs break-all"
              >
                <span>{pid}</span>
                {canManage && (
                  <button
                    className={button}
                    disabled={busy}
                    aria-label={`Remove invigilator ${pid}`}
                    onClick={() =>
                      void act(() =>
                        setParticipant(selected, "invigilators", pid, true),
                      )
                    }
                  >
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            <button
              className={button}
              disabled={busy || !staffOffset}
              onClick={() => setStaffOffset(Math.max(0, staffOffset - 20))}
            >
              Previous invigilators
            </button>
            <button
              className={button}
              disabled={busy || staff.length < 20}
              onClick={() => setStaffOffset(staffOffset + 20)}
            >
              Next invigilators
            </button>
          </div>
          {canManage && (
            <form
              className="flex flex-col gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                void act(() =>
                  setParticipant(selected, "invigilators", staffId),
                );
              }}
            >
              <label>
                Staff internal ID
                <input
                  className={input}
                  required
                  maxLength={36}
                  value={staffId}
                  onChange={(e) => setStaffId(e.target.value)}
                />
              </label>
              <button
                className={button}
                disabled={busy || selected.status === "closed"}
              >
                Assign invigilator
              </button>
            </form>
          )}
          <h3 className="uppercase tracking-widest">
            Immutable policy history
          </h3>
          <ul>
            {history.map((version) => (
              <li key={version.version} className="py-2 text-sm">
                Policy v{version.version} · {version.created_at} —{" "}
                {version.policy.coverage_notice}
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            <button
              className={button}
              disabled={busy || !historyOffset}
              onClick={() => setHistoryOffset(Math.max(0, historyOffset - 20))}
            >
              Previous policies
            </button>
            <button
              className={button}
              disabled={busy || history.length < 20}
              onClick={() => setHistoryOffset(historyOffset + 20)}
            >
              Next policies
            </button>
          </div>
          {canManage && (
            <PolicyEditor
              key={`${selected.id}:${selected.revision}`}
              exam={selected}
              busy={busy}
              save={(policy) => void act(() => setPolicy(selected, policy))}
            />
          )}
        </section>
      )}
    </div>
  );
}
