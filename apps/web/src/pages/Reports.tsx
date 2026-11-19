import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { FileText, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import type { AuthorizationContext } from "../services/authorizationService";
import { getExamSummary, type ExamSummaryReport } from "../services/reportService";
import { apiErrorMessage } from "../services/httpClient";

const button = "inline-flex min-h-11 items-center gap-2 border border-white/25 px-4 py-2 text-sm hover:bg-white/10";

export default function Reports() {
  const auth = useContext(AuthContext);
  const authorization = auth.authorization as AuthorizationContext | null;
  const roles = useMemo(
    () => new Set(authorization?.assignments.map((assignment) => assignment.role) ?? []),
    [authorization],
  );
  const canListExams = roles.has("university_admin") || roles.has("exam_admin");
  const [exams, setExams] = useState<Exam[]>([]);
  const [examId, setExamId] = useState("");
  const [report, setReport] = useState<ExamSummaryReport | null>(null);
  const [loadingExams, setLoadingExams] = useState(false);
  const [loadingReport, setLoadingReport] = useState(false);
  const [error, setError] = useState("");
  const reportGeneration = useRef(0);
  const [reportRetry, setReportRetry] = useState(0);

  const refreshExams = useCallback(async () => {
    setLoadingExams(true);
    setError("");
    try {
      const page = await listExams(0);
      setExams(page.items);
      if (examId && !page.items.some((exam) => exam.id === examId)) {
        setExamId("");
        setReport(null);
      }
    } catch (cause) {
      setExams([]);
      setError(apiErrorMessage(cause));
    } finally {
      setLoadingExams(false);
    }
  }, [examId]);

  useEffect(() => {
    if (canListExams) void refreshExams();
  }, [canListExams, refreshExams]);

  useEffect(() => {
    if (!examId) {
      setReport(null);
      setLoadingReport(false);
      return;
    }
    const currentGeneration = ++reportGeneration.current;
    setLoadingReport(true);
    setError("");
    void getExamSummary(examId)
      .then((result) => {
        if (currentGeneration === reportGeneration.current) setReport(result);
      })
      .catch((cause: unknown) => {
        if (currentGeneration === reportGeneration.current) {
          setReport(null);
          setError(apiErrorMessage(cause));
        }
      })
      .finally(() => {
        if (currentGeneration === reportGeneration.current) setLoadingReport(false);
      });
    return () => {
      reportGeneration.current += 1;
    };
  }, [examId, reportRetry]);

  if (roles.has("reviewer") && !canListExams) {
    return (
      <section className="mx-auto max-w-3xl space-y-4 glass-panel p-6">
        <h1 className="text-2xl font-semibold">Reports</h1>
        <p className="text-white/75">Your review access is scoped to assigned evidence. Open an assigned item to view its activity timeline; institution-wide exam summaries are available to exam administrators.</p>
        <Link className={button} to="/app/evidence">Open evidence review</Link>
      </section>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <FileText aria-hidden className="mt-1 h-7 w-7 text-white/70" />
          <div>
            <h1 className="text-2xl font-bold uppercase tracking-widest">Exam reports</h1>
            <p className="mt-2 text-sm text-white/70">Server-generated summary of enrollment, attempts, alerts, reviews and appeals.</p>
          </div>
        </div>
        <button className={button} onClick={() => void refreshExams()} disabled={loadingExams}>
          <RefreshCw aria-hidden className="h-4 w-4" /> Refresh exams
        </button>
      </header>

      <section className="glass-panel space-y-3 p-5">
        <label htmlFor="report-exam" className="block text-sm font-medium">Examination</label>
        <select id="report-exam" className="min-h-11 w-full border border-white/25 bg-black px-3" value={examId} disabled={loadingExams || exams.length === 0} onChange={(event) => setExamId(event.target.value)}>
          <option value="">{loadingExams ? "Loading exams…" : "Select an examination"}</option>
          {exams.map((exam) => <option key={exam.id} value={exam.id}>{exam.title} — {exam.course}</option>)}
        </select>
        {exams.length === 0 && !loadingExams && !error && <p role="status" className="text-sm text-white/70">No exams are available to report on in your current assignment.</p>}
      </section>

      {error && <div role="alert" className="glass-panel space-y-3 border border-red-300/40 p-4 text-red-100"><p>{error}</p><button className={button} onClick={() => examId ? setReportRetry((value) => value + 1) : void refreshExams()}>Try again</button></div>}
      {loadingReport && <p role="status" className="text-white/70">Loading report…</p>}
      {report && !loadingReport && (
        <section className="glass-panel space-y-5 p-5" aria-label="Exam summary report">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div><h2 className="text-xl font-semibold">{report.exam_title}</h2><p className="mt-1 text-sm text-white/65">Report generated {new Date(report.generated_at).toLocaleString()}</p></div>
            <p className="text-sm text-white/65">{new Date(report.time_window_start).toLocaleDateString()} – {new Date(report.time_window_end).toLocaleDateString()}</p>
          </div>
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Metric label="Enrolled" value={report.total_enrolled} />
            <Metric label="Attempts" value={report.total_attempts} />
            <Metric label="Active attempts" value={report.active_attempts} />
            <Metric label="Completed attempts" value={report.completed_attempts} />
            <Metric label="AI flags for review" value={report.ai_flags_count} />
            <Metric label="Pending human review" value={report.pending_review_count} />
            <Metric label="Human-verified anomalies" value={report.verified_anomalies_count} />
            <Metric label="Dismissed flags" value={report.dismissed_flags_count} />
            <Metric label="Appeals" value={report.appeals_count} />
            <Metric label="Upheld appeals" value={report.upheld_appeals_count} />
            <Metric label="Overturned appeals" value={report.overturned_appeals_count} />
          </dl>
          <p className="border-l-2 border-amber-300/60 pl-3 text-sm text-amber-100">{report.distinction_notice}</p>
        </section>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return <div className="border border-white/15 p-4"><dt className="text-sm text-white/70">{label}</dt><dd className="mt-2 text-2xl font-semibold">{value}</dd></div>;
}
