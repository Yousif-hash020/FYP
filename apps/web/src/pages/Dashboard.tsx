import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Activity, CalendarDays, ClipboardCheck, Clock, Radio, RefreshCw, Shield, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { eligibleExams, listAttempts, type Attempt } from "../services/attemptService";
import { listExams, type Exam } from "../services/examService";
import { listGroupSessions, type GroupSessionResponse } from "../services/groupSessionService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";

const button = "inline-flex min-h-11 items-center gap-2 border border-white/25 px-4 text-sm hover:bg-white/10";
const time = (value: string) => new Date(value).toLocaleString();

export default function Dashboard() {
  const auth = useContext(AuthContext);
  const authorization = auth.authorization as AuthorizationContext | null;
  const rawRole = ((auth.user as { role?: string } | null)?.role || "").toLowerCase();
  const roles = useMemo(() => {
    const set = new Set<string>(authorization?.assignments.map((assignment) => assignment.role) ?? []);
    if (rawRole) {
      set.add(rawRole);
      if (rawRole === "admin" || rawRole === "university_admin") {
        set.add("university_admin");
        set.add("admin");
      }
      if (rawRole === "invigilator") {
        set.add("invigilator");
      }
    }
    return set;
  }, [authorization, rawRole]);

  const isAdmin = roles.has("university_admin") || roles.has("admin");
  const isInvigilator = roles.has("invigilator") || rawRole === "invigilator";
  const isStudent = roles.has("student") && !isAdmin && !isInvigilator;
  const canManageExams =
    isAdmin ||
    isInvigilator ||
    roles.has("exam_admin");
  const isReviewer = roles.has("reviewer");
  const [exams, setExams] = useState<Exam[]>([]);
  const [available, setAvailable] = useState<Exam[]>([]);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [groupSessions, setGroupSessions] = useState<GroupSessionResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      if (isStudent) {
        const [eligible, ownAttempts] = await Promise.all([
          eligibleExams(),
          listAttempts(),
        ]);
        setAvailable(eligible.items);
        setAttempts(ownAttempts.items);
        setExams([]);
        setGroupSessions([]);
      } else if (canManageExams) {
        const page = await listExams(0);
        setExams(page.items);
        setAvailable([]);
        setAttempts([]);
      } else {
        setExams([]);
        setAvailable([]);
        setAttempts([]);
        setGroupSessions([]);
      }
    } catch (cause) {
      setExams([]);
      setAvailable([]);
      setAttempts([]);
      setGroupSessions([]);
      setError(apiErrorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, [canManageExams, isStudent]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (canManageExams) {
      void listGroupSessions().then((s) => setGroupSessions(s || [])).catch(() => { });
    }
  }, [canManageExams]);

  const activeAttempts = attempts.filter((attempt) => attempt.effective_state === "ACTIVE").length;
  const publishedExams = exams.filter((exam) => exam.status === "published").length;
  const title = isAdmin
    ? "University Administration Overview"
    : isInvigilator
      ? "My Examination Duties"
      : isStudent
        ? "My exam access"
        : canManageExams
          ? "My Examination Duties"
          : isReviewer
            ? "Human review"
            : "Institutional access";

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold uppercase tracking-widest">{title}</h1>
          <p className="mt-2 text-sm text-white/70">
            {isAdmin
              ? "Institutional administration: monitor campus examinations, invigilators, and real-time proctoring."
              : isInvigilator
                ? "Assigned invigilation duties, session schedules, and live proctoring monitoring."
                : isStudent
                  ? "Your examination access and attempt status from the server."
                  : canManageExams
                    ? "Exams visible to your current institutional assignment."
                    : isReviewer
                      ? "Open assigned evidence to review recorded events. No combined review summary is available here."
                      : "Your account does not have an examination overview."}
          </p>
        </div>
        {(isStudent || canManageExams) && (
          <button className={button} onClick={() => void refresh()} disabled={loading}>
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh
          </button>
        )}
      </header>

      {error && (
        <div role="alert" className="glass-panel space-y-3 border border-red-300/40 p-4 text-red-100">
          <p>{error}</p>
          <button className={button} onClick={() => void refresh()} disabled={loading}>Try again</button>
        </div>
      )}

      {loading && <p role="status" className="text-white/75">Loading current exam data…</p>}

      {!loading && !error && isStudent && (
        <>
          <section aria-label="Attempt summary" className="grid gap-4 sm:grid-cols-3">
            <Summary label="Your attempts" value={attempts.length} icon={ClipboardCheck} />
            <Summary label="In progress" value={activeAttempts} icon={Activity} />
            <Summary label="Available exams" value={available.length} icon={CalendarDays} />
          </section>
          <section className="glass-panel space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold">Available exams</h2>
                <p className="text-sm text-white/65">Only published exams you are eligible to join are listed.</p>
              </div>
              <Link className={button} to="/app/attempts">Open attempts</Link>
            </div>
            {available.length === 0 ? (
              <p role="status" className="border border-white/15 p-4 text-white/70">No eligible exams are available right now.</p>
            ) : (
              <ul className="divide-y divide-white/15">
                {available.map((exam) => (
                  <li key={exam.id} className="flex flex-wrap justify-between gap-2 py-4">
                    <span><strong>{exam.title}</strong><span className="text-white/65"> · {exam.course}</span></span>
                    <time className="text-sm text-white/65" dateTime={exam.start_at}>{time(exam.start_at)}</time>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className="glass-panel space-y-4 p-5">
            <h2 className="text-lg font-semibold">Your recent attempts</h2>
            {attempts.length === 0 ? (
              <p role="status" className="text-white/70">You have not started an exam attempt.</p>
            ) : (
              <ul className="divide-y divide-white/15">
                {attempts.slice(0, 10).map((attempt) => (
                  <li key={attempt.id} className="flex flex-wrap justify-between gap-2 py-4">
                    <span><strong>{attempt.exam.title}</strong><span className="text-white/65"> · {attempt.exam.course}</span></span>
                    <span>Attempt status: {attempt.effective_state.replaceAll("_", " ")}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      {!loading && !error && canManageExams && (
        <>
          {/* Live Examination Duty Notification */}
          {groupSessions.filter((s) => s.status === "LIVE").length > 0 && (
            <div className="p-4 bg-emerald-950/40 border border-emerald-500/60 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-4 font-mono shadow-lg">
              <div className="flex items-center gap-3">
                <Radio className="w-6 h-6 text-emerald-400 shrink-0 animate-pulse" />
                <div>
                  <span className="text-emerald-300 font-bold uppercase text-xs tracking-wider block">
                    ● Examination Session Currently Live
                  </span>
                  <p className="text-white text-sm font-semibold">
                    {groupSessions.filter((s) => s.status === "LIVE")[0].title} ({groupSessions.filter((s) => s.status === "LIVE")[0].session_code})
                  </p>
                </div>
              </div>
              <Link
                to={`/app/live-monitoring?session=${groupSessions.filter((s) => s.status === "LIVE")[0].session_code}`}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs uppercase tracking-widest rounded text-center shrink-0"
              >
                Launch Live Monitoring →
              </Link>
            </div>
          )}

          {/* Pending Duty Invigilator Notification */}
          {roles.has("invigilator") && groupSessions.filter((s) => s.assignment_status === "PENDING").length > 0 && (
            <div className="p-4 bg-amber-950/40 border border-amber-500/60 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-4 font-mono">
              <div className="flex items-center gap-3">
                <Clock className="w-5 h-5 text-amber-400 shrink-0" />
                <div>
                  <span className="text-amber-300 font-bold uppercase text-xs tracking-wider block">
                    Duty Assignment Response Required
                  </span>
                  <p className="text-white/80 text-xs">
                    You have {groupSessions.filter((s) => s.assignment_status === "PENDING").length} pending examination duty assignment(s) waiting for confirmation.
                  </p>
                </div>
              </div>
              <Link
                to="/app/sessions?tab=PENDING"
                className="px-4 py-2 bg-amber-600/40 hover:bg-amber-600/60 border border-amber-500 text-amber-200 font-bold text-xs uppercase tracking-wider rounded text-center shrink-0"
              >
                Review Duties
              </Link>
            </div>
          )}

          <section aria-label="Exam summary" className="grid gap-4 sm:grid-cols-2">
            <Summary label="Exams on this page" value={exams.length} icon={CalendarDays} />
            <Summary label="Published on this page" value={publishedExams} icon={Activity} />
          </section>
          <section className="glass-panel space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold">Exams</h2>
                <p className="text-sm text-white/65">Showing the first page of exams available to your role.</p>
              </div>
              <div className="flex flex-wrap gap-3">
                <Link className={button} to="/app/sessions">Manage exams</Link>
                {roles.has("invigilator") && <Link className={button} to="/app/live-monitoring">Open live monitoring</Link>}
              </div>
            </div>
            {exams.length === 0 ? (
              <p role="status" className="text-white/70">No exams are available in this page.</p>
            ) : (
              <ul className="divide-y divide-white/15">
                {exams.map((exam) => (
                  <li key={exam.id} className="flex flex-wrap justify-between gap-2 py-4">
                    <span><strong>{exam.title}</strong><span className="text-white/65"> · {exam.course}</span></span>
                    <span>Exam status: {exam.status}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      {!loading && !error && isReviewer && !isStudent && !canManageExams && (
        <section className="glass-panel space-y-4 p-5">
          <p className="text-white/75">Review data is available per assigned evidence item; there is no combined dashboard count.</p>
          <Link className={button} to="/app/evidence">Open evidence review</Link>
        </section>
      )}
    </div>
  );
}

function Summary({ label, value, icon: Icon }: { label: string; value: number; icon: typeof Activity }) {
  return (
    <div className="glass-panel flex items-center gap-4 p-5">
      <Icon aria-hidden className="h-6 w-6 shrink-0 text-white/70" />
      <div>
        <p className="text-sm text-white/70">{label}</p>
        <p className="text-2xl font-semibold" aria-label={`${label}: ${value}`}>{value}</p>
      </div>
    </div>
  );
}
