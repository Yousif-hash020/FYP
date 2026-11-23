import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import { listExams } from "../services/examService";
import { listGroupSessions } from "../services/groupSessionService";
import { acknowledgeAlert, listAlerts, subscribeToAlerts } from "../services/alertsService";
import AlertsCenter from "./AlertsCenter";

vi.mock("../services/examService", () => ({ listExams: vi.fn() }));
vi.mock("../services/groupSessionService", () => ({ listGroupSessions: vi.fn() }));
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

function renderPage(initialRoute = "/") {
  return render(
    <AuthContext.Provider value={{ authorization } as never}>
      <MemoryRouter initialEntries={[initialRoute]}>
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
    vi.mocked(listGroupSessions).mockResolvedValue([] as never);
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

const liveSession = {
  id: "session-live",
  exam_id: "assigned-exam",
  title: "Midterm Morning",
  session_code: "GS-LIVE01",
  status: "LIVE",
  scheduled_start: "2026-11-23T09:00:00Z",
} as never;

const completedSessionWithAlerts = {
  id: "session-comp-alerts",
  exam_id: "assigned-exam",
  title: "Database Systems",
  session_code: "GS-COMP01",
  status: "COMPLETED",
  scheduled_start: "2026-11-20T09:00:00Z",
} as never;

const completedSessionZeroAlerts = {
  id: "session-comp-zero",
  exam_id: "assigned-exam",
  title: "Postman Lifecycle Verification",
  session_code: "GS-5EBE92AB",
  status: "COMPLETED",
  scheduled_start: "2026-11-23T08:00:00Z",
} as never;

const alert2 = {
  ...alert,
  id: "alert-2",
  title: "Phone observed",
  message: "Mobile device in camera feed.",
};

describe("NP-ALERTS-04 alert persistence, scope contracts, and race prevention", () => {
  afterEach(cleanup);
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(listExams).mockResolvedValue({ items: [exam, foreignExam] } as never);
    vi.mocked(listGroupSessions).mockResolvedValue([liveSession, completedSessionZeroAlerts] as never);
    vi.mocked(listAlerts).mockResolvedValue([alert] as never);
    vi.mocked(subscribeToAlerts).mockReturnValue(vi.fn());
  });

  it("defaults to ALL EXAMINATIONS global scope when sessions exist and queries alerts without examId", async () => {
    renderPage();
    const examSelect = screen.getByRole("combobox", { name: "Assigned exam" });
    await waitFor(() => expect(examSelect).toBeEnabled());

    expect(within(examSelect).getByRole("option", { name: /ALL EXAMINATIONS/ })).toBeInTheDocument();
    expect(await screen.findByText("The attempt disconnected.")).toBeInTheDocument();
    expect(listAlerts).toHaveBeenCalledWith(expect.objectContaining({ limit: 200 }));
  });

  it("queries groupSessionId when a specific session is selected", async () => {
    renderPage();
    const examSelect = screen.getByRole("combobox", { name: "Assigned exam" });
    await waitFor(() => expect(examSelect).toBeEnabled());

    fireEvent.change(examSelect, { target: { value: "session-live" } });
    await waitFor(() => {
      expect(listAlerts).toHaveBeenCalledWith(
        "assigned-exam",
        expect.objectContaining({ groupSessionId: "session-live" }),
      );
    });
  });

  it("does not let an out-of-order stale response overwrite newly selected session data", async () => {
    let resolveFirstQuery: (val: any) => void = () => {};
    const firstPromise = new Promise((resolve) => {
      resolveFirstQuery = resolve;
    });

    vi.mocked(listAlerts)
      .mockImplementationOnce(() => firstPromise as never)
      .mockResolvedValueOnce([alert2] as never);

    renderPage();
    const examSelect = screen.getByRole("combobox", { name: "Assigned exam" });
    await waitFor(() => expect(examSelect).toBeEnabled());

    fireEvent.change(examSelect, { target: { value: "session-live" } });
    expect(await screen.findByText("Mobile device in camera feed.")).toBeInTheDocument();

    resolveFirstQuery([alert]);

    await new Promise((r) => setTimeout(r, 20));

    expect(screen.getByText("Mobile device in camera feed.")).toBeInTheDocument();
  });

  it("displays historical mode for COMPLETED sessions without opening live SSE subscription", async () => {
    vi.mocked(listGroupSessions).mockResolvedValue([completedSessionWithAlerts] as never);
    vi.mocked(listAlerts).mockResolvedValue([alert] as never);

    renderPage("/alerts?session=session-comp-alerts");
    expect(await screen.findByText("Completed Examination — Historical Alerts Mode", { exact: false })).toBeInTheDocument();
    expect(await screen.findByText("Completed Examination — Historical Alerts")).toBeInTheDocument();
    expect(subscribeToAlerts).not.toHaveBeenCalled();
  });

  it("displays completed session archived empty state when completed session has 0 alerts", async () => {
    vi.mocked(listGroupSessions).mockResolvedValue([completedSessionZeroAlerts] as never);
    vi.mocked(listAlerts).mockResolvedValue([] as never);

    renderPage("/alerts?session=session-comp-zero");
    expect(await screen.findByText("No archived incidents recorded for this completed session.")).toBeInTheDocument();
    expect(subscribeToAlerts).not.toHaveBeenCalled();
  });

  it("retains previously loaded alerts when a refresh network request fails", async () => {
    vi.mocked(listAlerts).mockResolvedValueOnce([alert] as never);
    renderPage();
    expect(await screen.findByText("The attempt disconnected.")).toBeInTheDocument();

    vi.mocked(listAlerts).mockRejectedValueOnce(new Error("Network gateway timeout"));
    fireEvent.click(screen.getByRole("button", { name: "Refresh alerts" }));

    expect(await screen.findByText(/Showing previously loaded alerts\. Refresh failed:/)).toBeInTheDocument();
    expect(screen.getByText("The attempt disconnected.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("clears old-scope alerts when switching to a new session", async () => {
    vi.mocked(listGroupSessions).mockResolvedValue([liveSession, completedSessionZeroAlerts] as never);
    vi.mocked(listAlerts)
      .mockResolvedValueOnce([alert] as never)
      .mockResolvedValueOnce([] as never);

    renderPage();
    expect(await screen.findByText("The attempt disconnected.")).toBeInTheDocument();

    const examSelect = screen.getByRole("combobox", { name: "Assigned exam" });
    fireEvent.change(examSelect, { target: { value: "session-comp-zero" } });

    expect(await screen.findByText("No archived incidents recorded for this completed session.")).toBeInTheDocument();
    expect(screen.queryByText("The attempt disconnected.")).not.toBeInTheDocument();
  });
});
