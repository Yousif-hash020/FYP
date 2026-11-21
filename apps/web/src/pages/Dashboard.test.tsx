import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import { eligibleExams, listAttempts } from "../services/attemptService";
import { listExams } from "../services/examService";
import Dashboard from "./Dashboard";

vi.mock("../services/attemptService", () => ({
  eligibleExams: vi.fn(),
  listAttempts: vi.fn(),
}));
vi.mock("../services/examService", () => ({ listExams: vi.fn() }));

const exam = {
  id: "exam-1",
  title: "Biology final",
  course: "BIO 201",
  start_at: "2026-11-12T10:00:00Z",
  end_at: "2026-11-12T12:00:00Z",
  status: "published",
} as never;
const attempt = {
  id: "attempt-1",
  effective_state: "ACTIVE",
  exam,
} as never;

function renderDashboard(role: "student" | "invigilator" | "reviewer") {
  const authorization = {
    principal: { id: "person-1", institution_id: "institution-1", status: "active" },
    assignments: [{
      id: "assignment-1",
      principal_id: "person-1",
      institution_id: "institution-1",
      role,
      scope_type: role === "invigilator" ? "exam" : "institution",
      scope_id: role === "invigilator" ? "exam-1" : "institution-1",
    }],
  };
  return render(
    <AuthContext.Provider value={{ authorization } as never}>
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe("role-specific server-backed dashboard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(eligibleExams).mockResolvedValue({ items: [exam] } as never);
    vi.mocked(listAttempts).mockResolvedValue({ items: [attempt] } as never);
    vi.mocked(listExams).mockResolvedValue({ items: [exam] } as never);
  });

  it("shows a student's real eligible exams and own attempt states", async () => {
    renderDashboard("student");
    expect(await screen.findAllByText("Biology final", { selector: "strong" })).toHaveLength(2);
    expect(screen.getByText("Attempt status: ACTIVE")).toBeInTheDocument();
    expect(screen.queryByText(/System Active|99\.9/)).not.toBeInTheDocument();
    expect(eligibleExams).toHaveBeenCalledOnce();
    expect(listAttempts).toHaveBeenCalledWith();
    expect(listExams).not.toHaveBeenCalled();
  });

  it("shows only scoped exam data and authorized staff actions", async () => {
    renderDashboard("invigilator");
    expect(await screen.findByRole("heading", { name: "My Examination Duties" })).toBeInTheDocument();
    expect(screen.getByText("Exam status: published")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open live monitoring" })).toHaveAttribute("href", "/app/live-monitoring");
    expect(listExams).toHaveBeenCalledWith(0);
    expect(listAttempts).not.toHaveBeenCalled();
  });

  it("does not invent reviewer totals when no aggregate service is exposed", async () => {
    renderDashboard("reviewer");
    expect(await screen.findByRole("heading", { name: "Human review" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open evidence review" })).toHaveAttribute("href", "/app/evidence");
    expect(listExams).not.toHaveBeenCalled();
    expect(listAttempts).not.toHaveBeenCalled();
  });

  it("shows a recoverable service error and retries without stale counts", async () => {
    vi.mocked(listAttempts)
      .mockRejectedValueOnce({ response: { data: { message: "Attempts are temporarily unavailable." } } })
      .mockResolvedValueOnce({ items: [] } as never);
    renderDashboard("student");
    expect(await screen.findByRole("alert")).toHaveTextContent("The service is temporarily unavailable.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
    expect(await screen.findByText("You have not started an exam attempt.")).toBeInTheDocument();
  });
});
