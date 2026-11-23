import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import { listExams } from "../services/examService";
import { getExamSummary } from "../services/reportService";
import Reports from "./Reports";

vi.mock("../services/examService", () => ({ listExams: vi.fn() }));
vi.mock("../services/reportService", () => ({
  getExamSummary: vi.fn(),
  getReportsDashboardStats: vi.fn().mockResolvedValue({
    total_sessions: 0,
    scheduled_sessions: 0,
    live_sessions: 0,
    completed_sessions: 0,
    canceled_sessions: 0,
    pending_acceptance_sessions: 0,
    total_candidates: 0,
    generated_at: new Date().toISOString(),
  }),
  getSessionSmartReport: vi.fn().mockResolvedValue(null),
}));

const exam = { id: "exam-1", title: "Biology final", course: "BIO 201" } as never;
const report = {
  exam_id: "exam-1",
  exam_title: "Biology final",
  time_window_start: "2026-11-12T10:00:00Z",
  time_window_end: "2026-11-12T12:00:00Z",
  total_enrolled: 20,
  total_attempts: 17,
  active_attempts: 2,
  completed_attempts: 15,
  ai_flags_count: 4,
  verified_anomalies_count: 1,
  dismissed_flags_count: 2,
  pending_review_count: 1,
  appeals_count: 0,
  upheld_appeals_count: 0,
  overturned_appeals_count: 0,
  distinction_notice: "AI observations are not findings of misconduct without human review.",
  generated_at: "2026-11-12T13:00:00Z",
};

function renderPage(role: "university_admin" | "reviewer") {
  const authorization = {
    principal: { id: "person-1", institution_id: "institution-1", status: "active" },
    assignments: [{ id: "assignment-1", principal_id: "person-1", institution_id: "institution-1", role, scope_type: "institution", scope_id: "institution-1" }],
  };
  return render(<AuthContext.Provider value={{ authorization } as never}><MemoryRouter><Reports /></MemoryRouter></AuthContext.Provider>);
}

describe("reports", () => {
  afterEach(cleanup);
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(listExams).mockResolvedValue({ items: [exam] } as never);
    vi.mocked(getExamSummary).mockResolvedValue(report as never);
  });

  it("loads a server report and distinguishes AI flags from human-verified outcomes", async () => {
    renderPage("university_admin");
    const select = screen.getByRole("combobox", { name: "Examination" });
    await waitFor(() => expect(select).toBeEnabled());
    fireEvent.change(select, { target: { value: "exam-1" } });
    expect(await screen.findByRole("heading", { name: "Biology final" })).toBeInTheDocument();
    expect(screen.getByText("AI flags for review")).toBeInTheDocument();
    expect(screen.getByText("Human-verified anomalies")).toBeInTheDocument();
    expect(screen.getByText(/not findings of misconduct without human review/)).toBeInTheDocument();
    expect(getExamSummary).toHaveBeenCalledWith("exam-1");
  });

  it("directs reviewers to their assigned evidence without requesting an institution report", () => {
    renderPage("reviewer");
    expect(screen.getByRole("link", { name: "Open evidence review" })).toHaveAttribute("href", "/app/evidence");
    expect(listExams).not.toHaveBeenCalled();
    expect(getExamSummary).not.toHaveBeenCalled();
  });

  it("keeps retry available for report failures", async () => {
    vi.mocked(getExamSummary).mockRejectedValueOnce({ response: { data: { message: "Report temporarily unavailable." } } });
    renderPage("university_admin");
    const select = screen.getByRole("combobox", { name: "Examination" });
    await waitFor(() => expect(select).toBeEnabled());
    fireEvent.change(select, { target: { value: "exam-1" } });
    expect(await screen.findByRole("alert")).toHaveTextContent("The service is temporarily unavailable.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(screen.getByText("AI flags for review")).toBeInTheDocument());
  });

  it("renders 'Schedule: Not recorded' when historical exam schedule timestamps are unavailable", async () => {
    vi.mocked(getExamSummary).mockResolvedValueOnce({
      ...report,
      time_window_start: null,
      time_window_end: null,
    } as never);
    renderPage("university_admin");
    const select = screen.getByRole("combobox", { name: "Examination" });
    await waitFor(() => expect(select).toBeEnabled());
    fireEvent.change(select, { target: { value: "exam-1" } });
    expect(await screen.findByRole("heading", { name: "Biology final" })).toBeInTheDocument();
    expect(screen.getByText("Schedule: Not recorded")).toBeInTheDocument();
  });
});
