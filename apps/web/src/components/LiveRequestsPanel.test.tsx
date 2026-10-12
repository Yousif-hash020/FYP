import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Attempt } from "../services/attemptService";
import {
  acknowledgeLiveRequest,
  listLiveRequests,
  sendLiveRequest,
  type LiveRequest,
} from "../services/liveRequestService";
import LiveRequestsPanel from "./LiveRequestsPanel";

vi.mock("../services/liveRequestService", () => ({
  listLiveRequests: vi.fn(),
  sendLiveRequest: vi.fn(),
  acknowledgeLiveRequest: vi.fn(),
}));
afterEach(cleanup);
beforeEach(() => vi.clearAllMocks());
const attempt = {
  id: "attempt",
  effective_state: "ACTIVE",
  acknowledgement_current: true,
  exam: { policy: { live_requests_allowed: true } },
} as unknown as Attempt;
const notice: LiveRequest = {
  id: "notice",
  attempt_id: "attempt",
  kind: "reverification",
  message: "Please request supervised review",
  policy_version: 1,
  created_at: new Date().toISOString(),
  expires_at: new Date(Date.now() + 60000).toISOString(),
  acknowledged_at: null,
  identity_verification: "NOT_PERFORMED",
};

it("sends a policy-enabled request and keeps the same command after a lost response", async () => {
  vi.mocked(listLiveRequests).mockResolvedValue({
    items: [],
    offset: 0,
    limit: 20,
  });
  vi.mocked(sendLiveRequest)
    .mockRejectedValueOnce(new Error("Lost response"))
    .mockResolvedValue(notice);
  const view = render(<LiveRequestsPanel attempt={attempt} staff />);
  fireEvent.change(screen.getByLabelText("Message or reason"), {
    target: { value: notice.message },
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Request re-verification" }),
  );
  await screen.findByRole("alert", {}, { timeout: 5000 });
  await waitFor(
    () =>
      expect(
        screen.getByRole("button", { name: "Request re-verification" }),
      ).toBeEnabled(),
    { timeout: 5000 },
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Request re-verification" }),
  );
  await screen.findByText(notice.message, {}, { timeout: 5000 });
  const calls = vi.mocked(sendLiveRequest).mock.calls;
  expect(calls).toHaveLength(2);
  expect(calls[1][1].command_id).toBe(calls[0][1].command_id);
  expect(calls[1][1].kind).toBe("reverification");
  expect(
    screen.getByText(/Acknowledging receipt does not verify identity/),
  ).toBeVisible();
  view.rerender(
    <LiveRequestsPanel
      attempt={{
        ...attempt,
        exam: {
          ...attempt.exam,
          policy: { ...attempt.exam.policy, live_requests_allowed: false },
        },
      }}
      staff
    />,
  );
  expect(
    screen.queryByRole("button", { name: "Request re-verification" }),
  ).toBeNull();
}, 20000);

it("lets the owner acknowledge receipt without showing staff send controls or verifying identity", async () => {
  vi.mocked(listLiveRequests).mockResolvedValue({
    items: [notice],
    offset: 0,
    limit: 20,
  });
  vi.mocked(acknowledgeLiveRequest).mockResolvedValue({
    ...notice,
    acknowledged_at: new Date().toISOString(),
  });
  render(<LiveRequestsPanel attempt={attempt} staff={false} />);
  const button = await screen.findByRole(
    "button",
    { name: "Acknowledge receipt" },
    { timeout: 5000 },
  );
  expect(screen.queryByRole("button", { name: "Send message" })).toBeNull();
  fireEvent.click(button);
  await screen.findByText(/Receipt acknowledged/, {}, { timeout: 5000 });
  expect(acknowledgeLiveRequest).toHaveBeenCalledWith(attempt.id, notice.id);
  expect(
    screen.getByRole("button", { name: "Acknowledge receipt" }),
  ).toBeDisabled();
  expect(screen.getByText(/does not verify identity/)).toBeVisible();
}, 20000);
