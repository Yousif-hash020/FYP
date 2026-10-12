import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { Radio } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import LiveViewerTile from "../components/LiveViewerTile";
import { listExams, type Exam } from "../services/examService";
import { listAttempts, type Attempt } from "../services/attemptService";
import type { AuthorizationContext } from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";

const button =
  "glass-button border border-white/20 px-4 py-2 text-sm disabled:opacity-40";
const input = "bg-black border border-white/20 p-3 text-white w-full";

export default function LiveMonitoring() {
  const auth = useContext(AuthContext);
  const context = auth.authorization as AuthorizationContext | null;
  const assignments =
    context?.assignments.filter(
      (a) => a.role === "invigilator" && a.scope_type === "exam",
    ) ?? [];
  const assignedIds = new Set(assignments.map((a) => a.scope_id));
  const [exams, setExams] = useState<Exam[]>([]);
  const [examId, setExamId] = useState("");
  const [examOffset, setExamOffset] = useState(0);
  const [moreExams, setMoreExams] = useState(false);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState(0);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [query, setQuery] = useState("");
  const [state, setState] = useState("all");
  const [selected, setSelected] = useState<string[]>([]);
  const [listenId, setListenId] = useState<string | null>(null);
  const [lowBandwidth, setLowBandwidth] = useState(true);
  const [visible, setVisible] = useState(!document.hidden);
  const [error, setError] = useState("");
  const generation = useRef(0);
  const busy = useRef(false);
  const assignedKey = [...assignedIds].sort().join(",");

  const refresh = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    const stamp = ++generation.current;
    try {
      const result = await listExams(examOffset);
      const allowed = new Set(assignedKey.split(",").filter(Boolean));
      const rows = result.items.filter((exam) => allowed.has(exam.id));
      const records =
        examId && allowed.has(examId)
          ? await listAttempts(examId, offset)
          : { items: [] };
      if (stamp !== generation.current) return;
      setExams(rows);
      setMoreExams(result.items.length === 20);
      setAttempts(records.items);
      setError("");
    } catch (err) {
      if (stamp !== generation.current) return;
      setError(apiErrorMessage(err));
      // Stale UI data never keeps streams alive after the authority read fails.
      setSelected([]);
      setListenId(null);
      setAttempts([]);
    } finally {
      busy.current = false;
    }
  }, [examId, examOffset, offset, assignedKey]);

  useEffect(() => {
    generation.current += 1;
    busy.current = false;
    setAttempts([]);
    setSelected([]);
    setListenId(null);
    if (!visible) return;
    void refresh();
    const timer = setInterval(() => {
      void refresh();
    }, 10000);
    return () => {
      generation.current += 1;
      clearInterval(timer);
    };
  }, [refresh, visible]);
  useEffect(() => {
    const changed = () => setVisible(!document.hidden);
    document.addEventListener("visibilitychange", changed);
    return () => document.removeEventListener("visibilitychange", changed);
  }, []);
  const filtered = attempts.filter(
    (attempt) =>
      (state === "all" || attempt.effective_state === state) &&
      `${attempt.student_id} ${attempt.id} ${attempt.exam.title} ${attempt.exam.course}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const current = filtered.slice(page * 4, page * 4 + 4);
  const eligible = (attempt: Attempt) =>
    attempt.effective_state === "ACTIVE" && attempt.acknowledgement_current;
  const close = (id: string) => {
    setSelected((ids) => ids.filter((item) => item !== id));
    setListenId((current) => (current === id ? null : current));
  };
  const resetView = () => {
    setPage(0);
    setSelected([]);
    setListenId(null);
  };

  return (
    <div className="space-y-6">
      <header className="flex items-center gap-4">
        <Radio aria-hidden className="h-8 w-8" />
        <div>
          <h1 className="text-3xl uppercase tracking-widest font-bold">
            Live Monitoring
          </h1>
          <p className="text-white/65 mt-2">
            Assigned examination sessions · Live media · No AI analysis or
            recording
          </p>
        </div>
      </header>
      <div className="glass-panel p-5 grid gap-4 md:grid-cols-2">
        <label className="space-y-2">
          Assigned exam
          <select
            aria-label="Assigned exam"
            className={input}
            value={assignedIds.has(examId) ? examId : ""}
            onChange={(e) => {
              setExamId(e.target.value);
              setOffset(0);
              resetView();
            }}
          >
            <option value="">Select an exam</option>
            {exams.map((exam) => (
              <option key={exam.id} value={exam.id}>
                {exam.title} — {exam.course}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-2">
          Search student or session
          <input
            className={input}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              resetView();
            }}
          />
        </label>
        <label className="space-y-2">
          Attempt state
          <select
            className={input}
            value={state}
            onChange={(e) => {
              setState(e.target.value);
              resetView();
            }}
          >
            <option value="all">All states</option>
            {[
              "ACTIVE",
              "DISCONNECTED",
              "INTERRUPTED",
              "READY",
              "SUBMITTED",
              "ENDED",
            ].map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <div className="flex flex-wrap gap-4 items-center">
          <label className="flex items-center gap-3">
            <input
              type="checkbox"
              checked={lowBandwidth}
              onChange={(e) => setLowBandwidth(e.target.checked)}
            />
            Low bandwidth
          </label>
          <button
            className={button}
            onClick={() => {
              void refresh();
            }}
          >
            Refresh sessions
          </button>
        </div>
        <div className="flex gap-3 md:col-span-2">
          <button
            className={button}
            disabled={examOffset === 0}
            onClick={() => {
              setExamOffset((n) => Math.max(0, n - 20));
            }}
          >
            Previous exams
          </button>
          <button
            className={button}
            disabled={!moreExams}
            onClick={() => {
              setExamOffset((n) => n + 20);
              setExamId("");
              resetView();
            }}
          >
            Next exams
          </button>
        </div>
      </div>
      {error && (
        <p role="alert" className="p-4 border border-red-400 text-red-200">
          {error}
        </p>
      )}
      {!visible && (
        <p role="status">Viewers are stopped while this page is hidden.</p>
      )}
      {!examId && (
        <p className="text-white/70">
          Select an assigned exam to see its attempts.
        </p>
      )}
      {examId && current.length === 0 && (
        <p className="text-white/70">
          No attempts match the current selection.
        </p>
      )}
      <div className="grid gap-5 xl:grid-cols-2">
        {current.map((attempt) => {
          const viewing =
            visible &&
            assignedIds.has(examId) &&
            eligible(attempt) &&
            selected.includes(attempt.id);
          return viewing ? (
            <LiveViewerTile
              key={attempt.id}
              attempt={attempt}
              lowBandwidth={lowBandwidth}
              listening={listenId === attempt.id}
              onListen={() =>
                setListenId((id) => (id === attempt.id ? null : attempt.id))
              }
              onClose={() => close(attempt.id)}
            />
          ) : (
            <section
              key={attempt.id}
              className="glass-panel p-5 space-y-3"
              aria-label={`Attempt ${attempt.id}`}
            >
              <h2 className="text-lg">
                Student {attempt.student_id.slice(0, 8)}
              </h2>
              <p className="font-mono text-sm break-all">
                Attempt {attempt.id}
              </p>
              <p>
                {attempt.exam.title} · {attempt.effective_state}
              </p>
              <p className="text-white/60 text-sm">
                Media availability is shown after joining the authorized viewer.
              </p>
              <button
                className={button}
                disabled={
                  !visible || !eligible(attempt) || !assignedIds.has(examId)
                }
                onClick={() =>
                  setSelected((ids) =>
                    [...new Set([...ids, attempt.id])].slice(-4),
                  )
                }
              >
                View live
              </button>
            </section>
          );
        })}
      </div>
      {examId && (
        <nav aria-label="Attempt pages" className="flex flex-wrap gap-3">
          <button
            className={button}
            disabled={page === 0 && offset === 0}
            onClick={() => {
              resetView();
              if (page > 0) setPage(page - 1);
              else {
                setOffset(Math.max(0, offset - 20));
                setPage(4);
              }
            }}
          >
            Previous attempts
          </button>
          <span className="py-2">At most four live viewers per page</span>
          <button
            className={button}
            disabled={(page + 1) * 4 >= filtered.length && attempts.length < 20}
            onClick={() => {
              resetView();
              if ((page + 1) * 4 < filtered.length) setPage(page + 1);
              else setOffset(offset + 20);
            }}
          >
            Next attempts
          </button>
        </nav>
      )}
    </div>
  );
}
