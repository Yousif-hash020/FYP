import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import * as service from "../services/attemptService";
import type { Attempt } from "../services/attemptService";
import AttemptManagement from "./AttemptManagement";

vi.mock("../services/attemptService", () => ({
  attemptHistory: vi.fn(),
  eligibleExams: vi.fn(),
  joinAttempt: vi.fn(),
  listAttempts: vi.fn(),
  readAttempt: vi.fn(),
  staffCommand: vi.fn(),
  studentCommand: vi.fn(),
}));
vi.mock("../components/StudentCapturePanel", () => ({
  default: ({ attempt }: { attempt: Attempt }) => (
    <output aria-label="capture eligibility state">
      {attempt.effective_state}
    </output>
  ),
}));
afterEach(cleanup);

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

it("keeps the accepted ACTIVE state when an older list refresh resumes during Start", async () => {
  const ready = {
    id: "11111111-1111-4111-8111-111111111111",
    student_id: "student",
    state: "READY",
    effective_state: "READY",
    revision: 4,
    lease_generation: 1,
    acknowledgement_current: true,
    acknowledged_policy_version: 1,
    current_policy_version: 1,
    path: "standard",
    server_time: new Date().toISOString(),
    exam: {
      title: "Synthetic exam",
      course: "Synthetic course",
      start_at: new Date().toISOString(),
      end_at: new Date(Date.now() + 3600000).toISOString(),
      policy: {
        coverage_notice: "Synthetic only",
        camera_required: true,
        microphone_required: true,
        screen_required: true,
        allowed_tools: [],
      },
    },
  } as unknown as Attempt;
  const page = { items: [ready], offset: 0, limit: 20 } as Awaited<
    ReturnType<typeof service.listAttempts>
  >;
  const delayedList = deferred<typeof page>();
  const delayedStart = deferred<Attempt>();
  vi.mocked(service.eligibleExams).mockResolvedValue({
    items: [],
    offset: 0,
    limit: 20,
  });
  vi.mocked(service.listAttempts).mockResolvedValue(page);
  vi.mocked(service.readAttempt).mockResolvedValue(ready);
  vi.mocked(service.attemptHistory).mockResolvedValue({
    items: [],
    offset: 0,
    limit: 20,
  });
  vi.mocked(service.studentCommand).mockReturnValue(delayedStart.promise);
  render(
    <AuthContext.Provider
      value={{
        authorization: {
          principal: { id: "student" },
          assignments: [{ role: "student" }],
        },
      }}
    >
      <AttemptManagement />
    </AuthContext.Provider>,
  );
  fireEvent.click(
    await screen.findByRole(
      "button",
      { name: new RegExp(ready.id) },
      { timeout: 5000 },
    ),
  );
  await screen.findByRole(
    "button",
    { name: "Start attempt" },
    { timeout: 5000 },
  );
  vi.mocked(service.listAttempts).mockReturnValueOnce(delayedList.promise);
  fireEvent.click(screen.getByRole("button", { name: "Refresh attempts" }));
  await waitFor(() => expect(service.listAttempts).toHaveBeenCalledTimes(2), {
    timeout: 5000,
  });
  fireEvent.click(screen.getByRole("button", { name: "Start attempt" }));
  await waitFor(() => expect(service.studentCommand).toHaveBeenCalledOnce(), {
    timeout: 5000,
  });
  await act(async () => {
    delayedList.resolve(page);
    await Promise.resolve();
  });
  await act(async () => {
    delayedStart.resolve({
      ...ready,
      revision: 5,
      state: "ACTIVE",
      effective_state: "ACTIVE",
    });
  });
  expect(screen.getByLabelText("capture eligibility state").textContent).toBe(
    "ACTIVE",
  );
}, 20000);
