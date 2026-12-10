import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, Plus, Video } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import { ViewportDrawer, ViewportModal } from "../components/ui/ViewportOverlay";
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

const input = "np-input";
const button = "np-btn disabled:opacity-40";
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
    <fieldset className="space-y-4 rounded-lg border border-[#303D52] bg-[#101625] p-5">
      <legend className="text-[14px] font-semibold text-[#F1F5F9] px-1">
        Disclosed monitoring policy
      </legend>
      {(["camera_required", "screen_required"] as const).map((key) => (
        <label
          key={key}
          className="flex gap-3 items-center text-[14px] text-[#F1F5F9] cursor-pointer"
        >
          <input
            type="checkbox"
            className="w-4 h-4 accent-[#2563EB]"
            checked={policy[key]}
            onChange={(e) => onChange({ ...policy, [key]: e.target.checked })}
          />
          {key === "camera_required"
            ? "Camera required"
            : "Screen sharing required"}
        </label>
      ))}
      <p className="text-[#94A3B8] text-[13px]">
        Supervised alternative remains available. Flags do not start capture.
      </p>
      <label className="flex gap-3 items-center text-[14px] text-[#F1F5F9] cursor-pointer">
        <input
          type="checkbox"
          className="w-4 h-4 accent-[#2563EB]"
          checked={policy.live_requests_allowed ?? false}
          onChange={(e) =>
            onChange({ ...policy, live_requests_allowed: e.target.checked })
          }
        />
        Allow invigilator messages and supervised review requests
      </label>
      <label className="np-label block">
        Allowed tools (comma separated)
        <input
          className={input + " mt-1.5"}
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
      <label className="flex gap-3 items-center text-[14px] text-[#F1F5F9] cursor-pointer">
        <input
          type="checkbox"
          className="w-4 h-4 accent-[#2563EB]"
          checked={policy.recording_allowed ?? false}
          onChange={(e) =>
            onChange({ ...policy, recording_allowed: e.target.checked })
          }
        />
        Allow disclosed recording of required sources
      </label>
      {policy.recording_allowed && (
        <>
          <label className="np-label block">
            Recording notice
            <textarea
              className="np-textarea mt-1.5"
              required
              maxLength={500}
              value={policy.recording_notice ?? ""}
              onChange={(e) =>
                onChange({ ...policy, recording_notice: e.target.value })
              }
            />
          </label>
          <label className="np-label block">
            Recording retention (days)
            <input
              className={input + " mt-1.5"}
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
      <label className="np-label block">
        Coverage notice
        <textarea
          className="np-textarea mt-1.5"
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
}: {
  exam: Exam | null;
  busy: boolean;
  save: (body: ExamCreate) => void;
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
      id="exam-schedule-form"
      aria-label={exam ? "Edit exam schedule" : "Create exam"}
      className="space-y-4"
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
      <label className="np-label block">
        Exam title
        <input
          className={input + " mt-1.5"}
          required
          maxLength={120}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </label>
      <label className="np-label block">
        Course
        <input
          className={input + " mt-1.5"}
          required
          maxLength={120}
          value={course}
          onChange={(e) => setCourse(e.target.value)}
        />
      </label>
      <p className="text-[#94A3B8] text-[13px]">
        Enter your local time (
        {Intl.DateTimeFormat().resolvedOptions().timeZone}); API stores UTC.
        Duration: 1 minute–8 hours.
      </p>
      <label className="np-label block">
        Start (local time)
        <input
          type="datetime-local"
          className={input + " mt-1.5"}
          required
          value={start}
          onChange={(e) => setStart(e.target.value)}
        />
      </label>
      <label className="np-label block">
        End (local time)
        <input
          type="datetime-local"
          className={input + " mt-1.5"}
          required
          value={end}
          onChange={(e) => setEnd(e.target.value)}
        />
      </label>
      {!exam && <PolicyFields policy={policy} onChange={changePolicy} />}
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
        <p className="text-[14px] leading-6 text-[#FBBF24]">
          This policy is read-only after the exam starts or closes.
        </p>
      )}
      <fieldset disabled={busy || frozen} className="min-w-0 space-y-3">
        <PolicyFields policy={policy} onChange={changePolicy} />
      </fieldset>
      <button className="np-btn np-btn-primary" disabled={busy || frozen}>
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
  const [detailTrigger, setDetailTrigger] = useState<HTMLElement | null>(null);
  const [formTrigger, setFormTrigger] = useState<HTMLElement | null>(null);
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
    <div className="space-y-6 w-full">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="np-page-title flex gap-3 items-center">
            <CalendarClock className="w-7 h-7 text-[#60A5FA]" /> Exam &amp; Policy Management
          </h1>
          <p className="text-[#B8C4D6] text-[14px] mt-1.5">
            Institution-scoped UTC schedules. Publication is authorized by the
            server.
          </p>
        </div>
        {canCreate && (
          <div className="flex gap-3 flex-wrap">
            <Link
              to="/app/sessions?create=1"
              className="np-btn np-btn-primary flex items-center gap-2"
            >
              <Plus className="inline w-4 h-4" /> Create &amp; Schedule Exam
            </Link>
            <button
              className={button}
              disabled={busy}
              onClick={(e) => {
                clearDetail();
                setFormTrigger(e.currentTarget);
                setForm("create");
              }}
            >
              Draft Only
            </button>
          </div>
        )}
      </div>
      <p className="np-card p-4 text-[#B8C4D6] text-[14px]">
        Development uses synthetic data only. AI models are not configured; no
        exam analysis or live media is implemented. University monitoring-policy
        approval is still required.
      </p>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-400/35 bg-red-500/10 p-4 text-[14px] text-[#F87171]"
        >
          {error}
        </p>
      )}
      {form && (
        <ViewportModal
          title={form === "edit" ? "Edit Exam Schedule" : "Create Draft Exam"}
          ariaLabel={form === "edit" ? "Edit exam schedule" : "Create exam"}
          closeLabel="Close exam schedule modal"
          icon={<CalendarClock className="w-5 h-5 text-[#60A5FA]" />}
          maxWidthClass="max-w-2xl"
          returnFocusTo={formTrigger}
          onClose={() => {
            setForm(null);
            setFormTrigger(null);
          }}
          footer={({ requestClose }) => (
            <>
              <button
                type="button"
                className={button}
                disabled={busy}
                onClick={requestClose}
              >
                Cancel
              </button>
              <button
                type="submit"
                form="exam-schedule-form"
                className="np-btn np-btn-primary"
                disabled={busy}
              >
                Save schedule
              </button>
            </>
          )}
        >
          <ScheduleForm
            key={form === "create" ? "create" : selected?.id}
            exam={form === "edit" ? selected : null}
            busy={busy}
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
        </ViewportModal>
      )}
      <div className="flex gap-3 flex-wrap">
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
      {loading && (
        <p role="status" className="text-[14px] text-[#94A3B8]">
          Loading authorized exams…
        </p>
      )}
      <div className="grid gap-5 md:grid-cols-2">
        {exams.map((exam) => (
          <article
            key={exam.id}
            className="np-card-interactive p-5 space-y-4"
          >
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-[16px] font-semibold text-[#F1F5F9] flex items-center gap-2.5">
                <Video className="w-5 h-5 text-[#60A5FA] shrink-0" />
                {exam.title}
              </h2>
              <span
                className={`np-badge shrink-0 ${
                  exam.status === "published"
                    ? "np-badge-success"
                    : exam.status === "draft"
                      ? "np-badge-warning"
                      : "np-badge-neutral"
                }`}
              >
                {exam.status}
              </span>
            </div>
            <p className="text-[14px] text-[#B8C4D6]">
              {exam.course} · policy v{exam.policy_version}
            </p>
            <div className="text-[13px] space-y-2 border-t border-b border-[#303D52] py-3">
              <div className="flex justify-between gap-2">
                <span className="text-[#94A3B8]">Window:</span>
                <span className="text-[#34D399] font-semibold">
                  {new Date(exam.start_at).toLocaleDateString()} {new Date(exam.start_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} – {new Date(exam.end_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#94A3B8]">Time Zone:</span>
                <span className="text-[#F1F5F9]">{exam.timezone || "UTC"}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#94A3B8]">Invigilator:</span>
                <span className="text-[#60A5FA] font-medium">{exam.invigilator_name || "Pending Assignment"}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#94A3B8]">Enrolled:</span>
                <span className="text-[#F1F5F9] font-medium">{exam.participant_count ?? "—"} students</span>
              </div>
            </div>
            <button
              className={button}
              disabled={busy}
              onClick={(e) => {
                setDetailTrigger(e.currentTarget);
                select(exam.id);
              }}
              aria-label={`Open ${exam.title}`}
            >
              Details
            </button>
          </article>
        ))}
      </div>
      {!loading && exams.length === 0 && (
        <p className="text-[14px] text-[#94A3B8]">No authorized exams available.</p>
      )}
      {selected && (
        <ViewportDrawer
          title={`${selected.title} — ${selected.status}`}
          ariaLabel="Exam details"
          closeLabel="Close exam details"
          icon={<Video className="w-5 h-5 text-[#60A5FA]" />}
          widthClass="sm:max-w-2xl lg:max-w-3xl"
          returnFocusTo={detailTrigger}
          onClose={() => {
            clearDetail();
            setDetailTrigger(null);
          }}
          subtitle={
            <p className="font-mono text-[12px] text-[#94A3B8] break-all">
              Exam ID: {selected.id} · revision {selected.revision} · policy v
              {selected.policy_version}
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
          <section aria-label="Exam details" className="space-y-5">
          <div className="p-4 rounded-lg bg-[#101625] border border-[#303D52] text-[13px] space-y-2">
            <div>
              <span className="text-[#94A3B8]">Scheduled Window:</span>{" "}
              <strong className="text-[#34D399]">
                {new Date(selected.start_at).toLocaleDateString()} {new Date(selected.start_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} – {new Date(selected.end_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} ({selected.timezone || "UTC"})
              </strong>
            </div>
            <div>
              <span className="text-[#94A3B8]">Assigned Primary Invigilator:</span>{" "}
              <strong className="text-[#60A5FA]">{selected.invigilator_name || "Pending Assignment"}</strong>
            </div>
            <div>
              <span className="text-[#94A3B8]">Enrolled Candidates:</span>{" "}
              <strong className="text-[#F1F5F9]">{selected.participant_count ?? students.length} students</strong>
            </div>
          </div>
          <p className="text-[14px] text-[#F1F5F9]">{selected.policy.coverage_notice}</p>
          <p className="text-[14px] text-[#B8C4D6]">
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
                onClick={(e) => {
                  setFormTrigger(e.currentTarget);
                  setForm("edit");
                }}
              >
                Edit schedule
              </button>
              <button
                className="np-btn np-btn-primary"
                disabled={busy || selected.status !== "draft"}
                onClick={() =>
                  void act(() => transitionExam(selected, "publish"))
                }
              >
                Publish exam
              </button>
              <button
                className="np-btn np-btn-danger"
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
          <div className="pt-2 border-t border-[#303D52] space-y-3">
            <h3 className="text-[15px] font-semibold text-[#F1F5F9]">Enrolled students</h3>
            <ul className="space-y-2">
              {students.map((pid) => (
                <li
                  key={pid}
                  className="flex gap-3 items-center justify-between p-3 rounded-lg bg-[#101625] border border-[#303D52] text-[13px] break-all"
                >
                  <span className="font-mono text-[#F1F5F9]">{pid}</span>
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
              <div className="grid gap-4 md:grid-cols-2 pt-2">
                <form
                  className="flex flex-col gap-3"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void act(() =>
                      setParticipant(selected, "enrollments", studentId),
                    );
                  }}
                >
                  <label className="np-label block">
                    Student internal ID
                    <input
                      className={input + " mt-1.5"}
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
                  <label className="np-label block">
                    Roster internal ID
                    <input
                      className={input + " mt-1.5"}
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
              </div>
            )}
          </div>
          <div className="pt-2 border-t border-[#303D52] space-y-3">
            <h3 className="text-[15px] font-semibold text-[#F1F5F9]">Assigned invigilators</h3>
            <ul className="space-y-2">
              {staff.map((pid) => (
                <li
                  key={pid}
                  className="flex gap-3 items-center justify-between p-3 rounded-lg bg-[#101625] border border-[#303D52] text-[13px] break-all"
                >
                  <span className="font-mono text-[#F1F5F9]">{pid}</span>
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
                className="flex flex-col gap-3 max-w-md pt-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  void act(() =>
                    setParticipant(selected, "invigilators", staffId),
                  );
                }}
              >
                <label className="np-label block">
                  Staff internal ID
                  <input
                    className={input + " mt-1.5"}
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
          </div>
          <div className="pt-2 border-t border-[#303D52] space-y-3">
            <h3 className="text-[15px] font-semibold text-[#F1F5F9]">
              Immutable policy history
            </h3>
            <ul className="space-y-2">
              {history.map((version) => (
                <li
                  key={version.version}
                  className="p-3 rounded-lg bg-[#101625] border border-[#303D52] text-[14px] text-[#B8C4D6]"
                >
                  <span className="font-semibold text-[#F1F5F9]">
                    Policy v{version.version}
                  </span>{" "}
                  · <span className="text-[#94A3B8]">{version.created_at}</span>{" "}
                  — {version.policy.coverage_notice}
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
          </div>
          </section>
        </ViewportDrawer>
      )}
    </div>
  );
}
