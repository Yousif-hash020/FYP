import { useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  Activity,
  CalendarDays,
  ClipboardCheck,
  RefreshCw,
  Shield,
} from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import AdminDashboard from "./admin/AdminDashboard";
import InvigilatorDashboard from "./InvigilatorDashboard";
import {
  eligibleExams,
  listAttempts,
  type Attempt,
} from "../services/attemptService";
import type { Exam } from "../services/examService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";

const button =
  "inline-flex min-h-11 items-center gap-2 border border-white/25 px-4 text-sm hover:bg-white/10";
const time = (value: string) => new Date(value).toLocaleString();

export default function Dashboard() {
  const auth = useContext(AuthContext);
  const authorization = auth?.authorization as AuthorizationContext | null;
  const user = auth?.user as { role?: string; name?: string; email?: string } | null;
  const rawRole = (user?.role || "").toLowerCase();

  const userRoles = useMemo(() => {
    const set = new Set<string>(
      authorization?.assignments.map((assignment) =>
        assignment.role.toLowerCase()
      ) ?? []
    );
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

  // Determine canonical role
  const isAdmin =
    userRoles.has("university_admin") ||
    userRoles.has("exam_admin") ||
    userRoles.has("admin") ||
    Boolean(auth?.isAdmin);

  const isInvigilator =
    !isAdmin &&
    (userRoles.has("invigilator") || Boolean(auth?.isInvigilator));

  const isStudent =
    !isAdmin && !isInvigilator && userRoles.has("student");

  const isReviewer =
    !isAdmin && !isInvigilator && !isStudent && userRoles.has("reviewer");

  // If Admin, render comprehensive institutional admin dashboard
  if (isAdmin) {
    return <AdminDashboard />;
  }

  // If Invigilator, render dedicated invigilator duty dashboard
  if (isInvigilator) {
    return <InvigilatorDashboard />;
  }

  // If Student or Reviewer, render student/reviewer examination view
  return (
    <StudentOrReviewerDashboard
      isStudent={isStudent}
      isReviewer={isReviewer}
    />
  );
}

function StudentOrReviewerDashboard({
  isStudent,
  isReviewer,
}: {
  isStudent: boolean;
  isReviewer: boolean;
}) {
  const [available, setAvailable] = useState<Exam[]>([]);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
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
      }
    } catch (cause) {
      setAvailable([]);
      setAttempts([]);
      setError(apiErrorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, [isStudent]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const activeAttempts = attempts.filter(
    (attempt) => attempt.effective_state === "ACTIVE"
  ).length;

  const title = isStudent
    ? "My Exam Access"
    : isReviewer
    ? "Human Review"
    : "Institutional Access";

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold uppercase tracking-widest text-white">
            {title}
          </h1>
          <p className="mt-2 text-sm text-white/70">
            {isStudent
              ? "Your examination access and attempt status from the server."
              : isReviewer
              ? "Open assigned evidence to review recorded events. No combined review summary is available here."
              : "Your account does not have an active examination overview."}
          </p>
        </div>
        {isStudent && (
          <button
            className={button}
            onClick={() => void refresh()}
            disabled={loading}
          >
            <RefreshCw aria-hidden className="h-4 w-4" /> Refresh
          </button>
        )}
      </header>

      {error && (
        <div
          role="alert"
          className="glass-panel space-y-3 border border-red-300/40 p-4 text-red-100"
        >
          <p>{error}</p>
          <button
            className={button}
            onClick={() => void refresh()}
            disabled={loading}
          >
            Try again
          </button>
        </div>
      )}

      {loading && (
        <p role="status" className="text-white/75">
          Loading current exam data…
        </p>
      )}

      {!loading && !error && isStudent && (
        <>
          <section
            aria-label="Attempt summary"
            className="grid gap-4 sm:grid-cols-3"
          >
            <Summary
              label="Your attempts"
              value={attempts.length}
              icon={ClipboardCheck}
            />
            <Summary
              label="In progress"
              value={activeAttempts}
              icon={Activity}
            />
            <Summary
              label="Available exams"
              value={available.length}
              icon={CalendarDays}
            />
          </section>

          <section className="glass-panel space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-white">
                  Available exams
                </h2>
                <p className="text-sm text-white/65">
                  Only published exams you are eligible to join are listed.
                </p>
              </div>
              <Link className={button} to="/app/attempts">
                Open attempts
              </Link>
            </div>
            {available.length === 0 ? (
              <p
                role="status"
                className="border border-white/15 p-4 text-white/70"
              >
                No eligible exams are available right now.
              </p>
            ) : (
              <ul className="divide-y divide-white/15">
                {available.map((exam) => (
                  <li
                    key={exam.id}
                    className="flex flex-wrap justify-between gap-2 py-4"
                  >
                    <span>
                      <strong>{exam.title}</strong>
                      <span className="text-white/65"> · {exam.course}</span>
                    </span>
                    <time
                      className="text-sm text-white/65"
                      dateTime={exam.start_at}
                    >
                      {time(exam.start_at)}
                    </time>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="glass-panel space-y-4 p-5">
            <h2 className="text-lg font-semibold text-white">
              Your recent attempts
            </h2>
            {attempts.length === 0 ? (
              <p role="status" className="text-white/70">
                You have not started an exam attempt.
              </p>
            ) : (
              <ul className="divide-y divide-white/15">
                {attempts.slice(0, 10).map((attempt) => (
                  <li
                    key={attempt.id}
                    className="flex flex-wrap justify-between gap-2 py-4"
                  >
                    <span>
                      <strong>{attempt.exam.title}</strong>
                      <span className="text-white/65">
                        {" "}
                        · {attempt.exam.course}
                      </span>
                    </span>
                    <span>
                      Attempt status:{" "}
                      {attempt.effective_state.replaceAll("_", " ")}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      {!loading && !error && isReviewer && (
        <section className="glass-panel space-y-4 p-5">
          <p className="text-white/75">
            Review data is available per assigned evidence item; there is no
            combined dashboard count.
          </p>
          <Link className={button} to="/app/evidence">
            Open evidence review
          </Link>
        </section>
      )}
    </div>
  );
}

function Summary({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: number;
  icon: typeof Activity;
}) {
  return (
    <div className="glass-panel flex items-center gap-4 p-5">
      <Icon aria-hidden className="h-6 w-6 shrink-0 text-white/70" />
      <div>
        <p className="text-sm text-white/70">{label}</p>
        <p className="text-2xl font-semibold text-white" aria-label={`${label}: ${value}`}>
          {value}
        </p>
      </div>
    </div>
  );
}
