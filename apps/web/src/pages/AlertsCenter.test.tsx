import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import { listExams } from "../services/examService";
import { acknowledgeAlert, listAlerts, subscribeToAlerts } from "../services/alertsService";
import AlertsCenter from "./AlertsCenter";

vi.mock("../services/examService", () => ({ listExams: vi.fn() }));
vi.mock("../services/alertsService", () => ({
  acknowledgeAlert: vi.fn(),
  listAlerts: vi.fn(),
  subscribeToAlerts: vi.fn(() => vi.fn()),
}));

const exam = {
  id: "assigned-exam",
  title: "Biology final",
  course: "BIO 201",
} as never;
const foreignExam = {
  id: "other-exam",
  title: "Other institution exam",
  course: "CSE 101",
} as never;
const alert = {
  id: "alert-1",
  institution_id: "institution-1",
  exam_id: "assigned-exam",
  attempt_id: "attempt-1",
  student_id: "student-1",
  severity: "HIGH",
  alert_type: "CONTINUITY_GAP",
  title: "Connection lost",
  message: "The attempt disconnected.",
  status: "UNACKNOWLEDGED",
  requires_action: true,
  created_at: "2026-11-11T08:30:00Z",
} as const;
const authorization = {
  principal: { id: "proctor-1", institution_id: "institution-1", status: "active" },
  assignments: [
    {
      id: "assignment-1",
      principal_id: "proctor-1",
      institution_id: "institution-1",
      role: "invigilator",
      scope_type: "exam",
      scope_id: "assigned-exam",
    },
  ],
} as never;

function renderPage() {
  return render(
    <AuthContext.Provider value={{ authorization } as never}>
      <MemoryRouter>
        <AlertsCenter />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe("assigned invigilator alerts", () => {
  afterEach(cleanup);
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(listExams).mockResolvedValue({ items: [exam, foreignExam] } as never);
    vi.mocked(listAlerts).mockResolvedValue([alert] as never);
    vi.mocked(acknowledgeAlert).mockImplementation(async (_id, dismiss = false) => ({
      ...alert,
      status: dismiss ? "DISMISSED" : "ACKNOWLEDGED",
    }) as never);
    vi.mocked(subscribeToAlerts).mockReturnValue(vi.fn());
  });

  it("loads only assigned exams, shows the real API alert, and applies the saved acknowledgement", async () => {
    renderPage();
    const examSelect = screen.getByRole("combobox", { name: "Assigned exam" });
    await waitFor(() => expect(examSelect).toBeEnabled());
    expect(within(examSelect).getByRole("option", { name: /Biology final/ })).toBeInTheDocument();
    expect(within(examSelect).queryByRole("option", { name: /Other institution/ })).not.toBeInTheDocument();

    fireEvent.change(examSelect, { target: { value: "assigned-exam" } });
    expect(await screen.findByText("The attempt disconnected.")).toBeInTheDocument();
    expect(listAlerts).toHaveBeenCalledWith("assigned-exam", expect.objectContaining({ limit: 200 }));

    fireEvent.click(screen.getByRole("button", { name: "Acknowledge" }));
    expect(await screen.findByText("Acknowledged", { selector: "span" })).toBeInTheDocument();
    expect(acknowledgeAlert).toHaveBeenCalledWith("alert-1", false);
  });

  it("keeps retry available after the alert service fails", async () => {
    vi.mocked(listAlerts)
      .mockRejectedValueOnce({ response: { data: { message: "Alerts are temporarily unavailable." } } })
      .mockResolvedValueOnce([]);
    renderPage();
    const examSelect = screen.getByRole("combobox", { name: "Assigned exam" });
    await waitFor(() => expect(examSelect).toBeEnabled());
    fireEvent.change(examSelect, { target: { value: "assigned-exam" } });
    expect(await screen.findByRole("alert")).toHaveTextContent("The service is temporarily unavailable.");

    fireEvent.click(screen.getByRole("button", { name: "Refresh alerts" }));
    expect(await screen.findByText("No saved alerts for this exam.")).toBeInTheDocument();
    expect(listAlerts).toHaveBeenCalledTimes(2);
  });
});
