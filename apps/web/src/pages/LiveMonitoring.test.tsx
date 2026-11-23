import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
  waitFor,
} from "@testing-library/react";
import { useEffect } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import { listExams, type Exam } from "../services/examService";
import { listAttempts, type Attempt } from "../services/attemptService";
import LiveMonitoring from "./LiveMonitoring";

const disposed = vi.hoisted(() => vi.fn());
vi.mock("../services/examService", () => ({ listExams: vi.fn() }));
vi.mock("../services/attemptService", () => ({ listAttempts: vi.fn() }));
vi.mock("../components/LiveViewerTile", () => ({
  default: ({ attempt }: { attempt: Attempt }) => {
    useEffect(
      () => () => {
        disposed(attempt.id);
      },
      [attempt.id],
    );
    return <output aria-label="Active private viewer">{attempt.id}</output>;
  },
}));
afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
});

const exam = {
  id: "70de4180-d598-4f7c-8fd3-f647c04a561f",
  title: "Synthetic assigned exam",
  course: "Synthetic course",
} as Exam;
const attempts = Array.from({ length: 8 }, (_, i) => ({
  id: `attempt-${i}`,
  student_id: `student-${i}`,
  exam_id: exam.id,
  exam,
  effective_state: "ACTIVE",
  acknowledgement_current: true,
})) as Attempt[];

it("limits the grid to four viewers and releases them when advancing pages", async () => {
  vi.mocked(listExams).mockResolvedValue({
    items: [exam],
    offset: 0,
    limit: 20,
  });
  vi.mocked(listAttempts).mockResolvedValue({
    items: attempts,
    offset: 0,
    limit: 20,
  });
  render(
    <MemoryRouter>
      <AuthContext.Provider
        value={{
          authorization: {
            assignments: [
              { role: "invigilator", scope_type: "exam", scope_id: exam.id },
            ],
          },
        }}
      >
        <LiveMonitoring />
      </AuthContext.Provider>
    </MemoryRouter>,
  );
  await screen.findByRole(
    "option",
    { name: /Synthetic assigned exam/ },
    { timeout: 5000 },
  );
  fireEvent.change(screen.getByLabelText("Assigned exam"), {
    target: { value: exam.id },
  });
  await screen.findAllByRole(
    "button",
    { name: "View live" },
    { timeout: 5000 },
  );
  expect(screen.getAllByRole("button", { name: "View live" })).toHaveLength(4);
  for (let i = 0; i < 4; i++) {
    fireEvent.click(
      within(
        screen.getByRole("region", { name: `Attempt attempt-${i}` }),
      ).getByRole("button", { name: "View live" }),
    );
  }
  expect(screen.getAllByLabelText("Active private viewer")).toHaveLength(4);
  fireEvent.click(screen.getByRole("button", { name: "Next attempts" }));
  await waitFor(() => expect(disposed).toHaveBeenCalledTimes(4), {
    timeout: 5000,
  });
  expect(screen.queryByLabelText("Active private viewer")).toBeNull();
  expect(
    screen.getByRole("region", { name: "Attempt attempt-4" }),
  ).toBeVisible();
}, 20000);

it("does not list or open attempts for an exam outside the current assignment", async () => {
  vi.mocked(listExams).mockResolvedValue({
    items: [exam],
    offset: 0,
    limit: 20,
  });
  render(
    <MemoryRouter>
      <AuthContext.Provider value={{ authorization: { assignments: [] } }}>
        <LiveMonitoring />
      </AuthContext.Provider>
    </MemoryRouter>,
  );
  await waitFor(() => expect(listExams).toHaveBeenCalled(), { timeout: 5000 });
  expect(
    screen.queryByRole("option", { name: /Synthetic assigned exam/ }),
  ).toBeNull();
  expect(listAttempts).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "View live" })).toBeNull();
}, 20000);
