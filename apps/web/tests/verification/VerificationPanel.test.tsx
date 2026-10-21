import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { AxiosError } from "axios";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthContext } from "../../src/context/AuthContext";
import VerificationPanel from "../../src/components/VerificationPanel";
import type { Attempt } from "../../src/services/attemptService";
import * as service from "../../src/services/verificationService";
import type { VerificationView } from "../../src/services/verificationService";

vi.mock("../../src/services/verificationService", () => ({
  readVerification: vi.fn(),
  verificationCommand: vi.fn(),
}));
beforeEach(() => vi.resetAllMocks());
afterEach(cleanup);

const attempt = {
  id: "attempt-one",
  institution_id: "institution",
  student_id: "student",
  revision: 90,
  lease_generation: 7,
  current_policy_version: 3,
  acknowledgement_current: true,
  path: "standard",
  effective_state: "READY",
  state: "READY",
  exam: { end_at: "2099-01-01T00:00:00Z", policy: {} },
} as Attempt;
const metadata: VerificationView = {
  attempt_id: attempt.id,
  revision: 4,
  choice: null,
  choice_policy_version: null,
  withdrawn_at: null,
  policy: {
    version: 3,
    notice_text:
      "Synthetic verification notice. A supervised non-biometric alternative is available.",
    notice_sha256: "a".repeat(64),
    enabled: true,
    approved_until: "2099-01-01T00:00:00Z",
    processing_basis_recorded: true,
    purpose: "continuous_face_verification",
    approval_status: "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION",
  },
  reason: "CHOICE_REQUIRED",
  dispatch_count: 0,
  recent_checks: [],
  status: "NOT_ANALYZED",
  capture_available: false,
  assisted_alternative_available: true,
  automatic_action: "NONE",
};
function contents(value = attempt, lease = true) {
  return (
    <AuthContext.Provider
      value={{
        authorization: {
          principal: {
            id: "student",
            institution_id: "institution",
            status: "active",
          },
          assignments: [
            {
              principal_id: "student",
              institution_id: "institution",
              role: "student",
            },
          ],
        },
      }}
    >
      <VerificationPanel
        attempt={value}
        deviceId="existing-device"
        ownedLease={lease}
      />
    </AuthContext.Provider>
  );
}
function failure(status: number, code: string) {
  return new AxiosError("Request failed", undefined, undefined, undefined, {
    status,
    data: {
      code,
      message: status === 401 ? "Your session expired." : "Changed notice.",
    },
    statusText: "",
    headers: {},
    config: { headers: {} },
  } as never);
}

it("binds the unchecked notice to a separate schedule revision and checks only with the existing held lease", async () => {
  const chosen: VerificationView = {
    ...metadata,
    revision: 5,
    choice: "BIOMETRIC",
    choice_policy_version: 3,
    reason: "NOT_CHECKED",
  };
  const missing: VerificationView = {
    ...chosen,
    revision: 6,
    reason: "MODEL_NOT_CONFIGURED",
    dispatch_count: 1,
    recent_checks: [
      {
        id: "check",
        kind: "PRE_EXAM",
        reason: "MODEL_NOT_CONFIGURED",
        created_at: "2026-10-21T12:00:00Z",
        status: "NOT_ANALYZED",
      },
    ],
  };
  vi.mocked(service.readVerification)
    .mockResolvedValueOnce(metadata)
    .mockResolvedValueOnce(chosen)
    .mockResolvedValue(missing);
  vi.mocked(service.verificationCommand)
    .mockResolvedValueOnce(chosen)
    .mockResolvedValue(missing);
  const page = render(contents());
  await screen.findByText(metadata.policy!.notice_text);
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(
    screen.getByRole("button", { name: "Choose biometric verification" }),
  ).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(
    screen.getByRole("button", { name: "Choose biometric verification" }),
  );
  await waitFor(() =>
    expect(service.verificationCommand).toHaveBeenCalledWith(attempt.id, {
      command_id: expect.any(String),
      expected_revision: 4,
      action: "CHOOSE_BIOMETRIC",
      policy_version: 3,
      notice_sha256: "a".repeat(64),
    }),
  );
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Check availability" }),
    ).toBeEnabled(),
  );
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  fireEvent.click(screen.getByRole("button", { name: "Check availability" }));
  await waitFor(() =>
    expect(service.verificationCommand).toHaveBeenLastCalledWith(attempt.id, {
      command_id: expect.any(String),
      expected_revision: 5,
      action: "CHECK",
      device_id: "existing-device",
      lease_generation: 7,
    }),
  );
  expect(
    (await screen.findAllByText(/No accepted verification model is configured/))
      .length,
  ).toBeGreaterThan(0);
  expect(screen.getByRole("heading", { name: "NOT_ANALYZED" })).toBeVisible();
  expect(
    screen.queryByRole("button", { name: /capture|camera|match/i }),
  ).not.toBeInTheDocument();
  page.rerender(contents(attempt, false));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Check availability" }),
    ).toBeDisabled(),
  );
  expect(service.verificationCommand).toHaveBeenCalledTimes(2);
});

it("records assisted preference without a notice or lease and preserves explicit withdrawal after closure", async () => {
  const closed = {
    ...attempt,
    effective_state: "ENDED",
    state: "ENDED",
  } as Attempt;
  const noPolicy: VerificationView = {
    ...metadata,
    policy: null,
    reason: "POLICY_DISABLED",
  };
  const assisted: VerificationView = {
    ...noPolicy,
    revision: 5,
    choice: "ASSISTED",
    reason: "ASSISTED_OR_DECLINED",
  };
  const withdrawn: VerificationView = {
    ...assisted,
    revision: 6,
    choice: "DECLINED",
    withdrawn_at: "2026-10-21T12:00:00Z",
  };
  vi.mocked(service.readVerification)
    .mockResolvedValueOnce(noPolicy)
    .mockResolvedValueOnce(assisted)
    .mockResolvedValue(withdrawn);
  vi.mocked(service.verificationCommand)
    .mockResolvedValueOnce(assisted)
    .mockResolvedValue(withdrawn);
  render(contents(closed, false));
  await screen.findByText(/No verification notice is available/);
  expect(
    screen.getByRole("button", { name: "Decline verification" }),
  ).toBeEnabled();
  fireEvent.click(
    screen.getByRole("button", { name: "Choose assisted alternative" }),
  );
  await waitFor(() =>
    expect(service.verificationCommand).toHaveBeenCalledWith(attempt.id, {
      command_id: expect.any(String),
      expected_revision: 4,
      action: "CHOOSE_ASSISTED",
    }),
  );
  await screen.findByText("Assisted alternative selected");
  expect(
    screen.getByRole("button", { name: "Check availability" }),
  ).toBeDisabled();
  fireEvent.click(
    screen.getByRole("button", { name: "Withdraw verification choice" }),
  );
  expect(service.verificationCommand).toHaveBeenCalledTimes(1);
  fireEvent.click(
    screen.getByRole("button", { name: "Confirm verification withdrawal" }),
  );
  await waitFor(() =>
    expect(service.verificationCommand).toHaveBeenLastCalledWith(attempt.id, {
      command_id: expect.any(String),
      expected_revision: 5,
      action: "WITHDRAW",
    }),
  );
  await screen.findByText("Verification choice withdrawn");
  expect(
    screen.getByRole("link", { name: /Enrollment, reference removal/ }),
  ).toHaveAttribute("href", "/app/enrollment");
  expect(
    screen.getByText(/Choice and check-status metadata remains/),
  ).toBeVisible();
});

it("preserves an uncertain command, requires renewed notice review, and discards stale reads and private state", async () => {
  const declined: VerificationView = {
    ...metadata,
    revision: 5,
    choice: "DECLINED",
    reason: "ASSISTED_OR_DECLINED",
  };
  vi.mocked(service.readVerification)
    .mockResolvedValueOnce(metadata)
    .mockResolvedValue(declined);
  vi.mocked(service.verificationCommand)
    .mockRejectedValueOnce(new AxiosError("Network unavailable"))
    .mockResolvedValueOnce(declined);
  const page = render(contents());
  await screen.findByText(metadata.policy!.notice_text);
  fireEvent.click(screen.getByRole("button", { name: "Decline verification" }));
  await screen.findByRole("button", { name: "Retry last request" });
  expect(
    screen.queryByText(metadata.policy!.notice_text),
  ).not.toBeInTheDocument();
  const original = vi.mocked(service.verificationCommand).mock.calls[0][1];
  fireEvent.click(screen.getByRole("button", { name: "Retry last request" }));
  await screen.findByText("Biometric verification declined");
  expect(service.verificationCommand).toHaveBeenLastCalledWith(
    attempt.id,
    original,
  );
  const revised = {
    ...declined,
    revision: 8,
    policy: {
      ...metadata.policy!,
      notice_text:
        "Revised synthetic notice. The assisted alternative remains available.",
      notice_sha256: "b".repeat(64),
    },
  };
  vi.mocked(service.verificationCommand).mockRejectedValueOnce(
    failure(409, "VERIFICATION_NOTICE_CHANGED"),
  );
  vi.mocked(service.readVerification).mockResolvedValueOnce(revised);
  fireEvent.click(
    screen.getByRole("button", { name: "Choose assisted alternative" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    /Review the refreshed notice/,
  );
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  let resolveOld!: (value: VerificationView) => void;
  vi.mocked(service.readVerification).mockReturnValueOnce(
    new Promise((resolve) => {
      resolveOld = resolve;
    }),
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Refresh verification metadata" }),
  );
  const other = { ...attempt, id: "attempt-two" };
  const otherView = {
    ...metadata,
    attempt_id: other.id,
    policy: {
      ...metadata.policy!,
      notice_text:
        "Other attempt notice. An assisted alternative is available.",
    },
  };
  vi.mocked(service.readVerification).mockResolvedValueOnce(otherView);
  page.rerender(contents(other));
  await screen.findByText(otherView.policy.notice_text);
  await act(async () => {
    resolveOld(revised);
  });
  expect(
    screen.queryByText(revised.policy.notice_text),
  ).not.toBeInTheDocument();
  vi.mocked(service.verificationCommand).mockRejectedValueOnce(
    failure(401, "SESSION_EXPIRED"),
  );
  fireEvent.click(screen.getByRole("button", { name: "Decline verification" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Your session expired.",
  );
  expect(
    screen.queryByText(otherView.policy.notice_text),
  ).not.toBeInTheDocument();
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "NOT_ANALYZED" })).toBeVisible();
});
