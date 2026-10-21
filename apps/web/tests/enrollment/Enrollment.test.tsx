import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { AxiosError } from "axios";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AuthContext } from "../../src/context/AuthContext";
import Enrollment from "../../src/pages/Enrollment";
import type { AuthorizationContext } from "../../src/services/authorizationService";
import * as service from "../../src/services/enrollmentService";
import type {
  EnrollmentPolicy,
  EnrollmentView,
} from "../../src/services/enrollmentService";

vi.mock("../../src/services/enrollmentService", () => ({
  chooseEnrollment: vi.fn(),
  createEnrollmentPolicy: vi.fn(),
  decideEnrollmentAssistance: vi.fn(),
  deleteEnrollmentReference: vi.fn(),
  listEnrollmentAssistance: vi.fn(),
  readEnrollment: vi.fn(),
  readEnrollmentPolicy: vi.fn(),
  requestEnrollmentAssistance: vi.fn(),
  withdrawEnrollment: vi.fn(),
}));
beforeEach(() => vi.resetAllMocks());
afterEach(cleanup);

const policy: EnrollmentPolicy = {
  version: 2,
  notice_version: 3,
  notice_text:
    "An identity reference is optional. Request an in-person alternative. References are retained for seven days.",
  notice_sha256: "a".repeat(64),
  enabled: true,
  approved_until: "2099-01-01T00:00:00Z",
  choice_valid_seconds: 86400,
  reference_valid_seconds: 604800,
  processing_basis_recorded: true,
  approval_status: "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION",
};
const view: EnrollmentView = {
  student_id: "student",
  revision: 4,
  policy,
  choice: null,
  choice_expires_at: null,
  withdrawn_at: null,
  assistance_state: "NONE",
  assistance_reason: null,
  eligibility: {
    biometric_capture_eligible: false,
    assisted_alternative_available: true,
    quality: "NOT_ANALYZED",
    reason: "MODEL_NOT_CONFIGURED",
  },
  references: [],
  capture_available: false,
};
function authorization(
  role: "student" | "university_admin",
  scope = "institution",
): AuthorizationContext {
  return {
    schema_version: "1.0",
    principal: { id: role, institution_id: "institution", status: "active" },
    assignments: [
      {
        id: "assignment",
        principal_id: role,
        institution_id: "institution",
        role,
        scope_type: scope === "institution" ? "institution" : "exam",
        scope_id: scope,
      },
    ],
  };
}
function page(
  role: "student" | "university_admin" = "student",
  scope?: string,
) {
  return render(
    <AuthContext.Provider value={{ authorization: authorization(role, scope) }}>
      <Enrollment />
    </AuthContext.Provider>,
  );
}
function apiFailure(status: number) {
  return new AxiosError("Request failed", undefined, undefined, undefined, {
    status,
    data: {
      code: status === 401 ? "SESSION_EXPIRED" : "ENROLLMENT_REVISION_CONFLICT",
      message: status === 401 ? "Your session expired." : "Revision changed.",
    },
    statusText: "",
    headers: {},
    config: { headers: {} },
  } as never);
}

it("binds the acknowledged notice, refreshes the saved choice, and explicitly withdraws with removal confirmation", async () => {
  const reference = {
    id: "synthetic-active-reference",
    version: 1,
    policy_version: policy.version,
    model_revision: "00000000-0000-4000-8000-000000000001",
    expires_at: "2099-01-01T00:00:00Z",
    state: "ACTIVE" as const,
  };
  const chosen: EnrollmentView = {
    ...view,
    revision: 5,
    choice: "BIOMETRIC",
    choice_expires_at: "2099-01-01T00:00:00Z",
    references: [reference],
  };
  const withdrawn: EnrollmentView = {
    ...chosen,
    revision: 6,
    choice: null,
    withdrawn_at: "2026-10-20T12:00:00Z",
    references: (["REVOKED", "EXPIRED", "DELETED"] as const).map(
      (state, index) => ({
        ...reference,
        id: `synthetic-reference-${state.toLowerCase()}`,
        version: index + 1,
        state,
      }),
    ),
  };
  vi.mocked(service.readEnrollment)
    .mockResolvedValueOnce(view)
    .mockResolvedValueOnce(chosen)
    .mockResolvedValue(withdrawn);
  vi.mocked(service.chooseEnrollment).mockResolvedValue(chosen);
  vi.mocked(service.withdrawEnrollment).mockResolvedValue(withdrawn);
  page();
  expect(await screen.findByText(policy.notice_text)).toBeVisible();
  const biometric = screen.getByRole("button", {
    name: "Record biometric choice",
  });
  expect(biometric).toBeDisabled();
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(biometric);
  await waitFor(() =>
    expect(service.chooseEnrollment).toHaveBeenCalledWith({
      command_id: expect.any(String),
      expected_revision: 4,
      choice: "BIOMETRIC",
      policy_version: 2,
      notice_version: 3,
      notice_sha256: policy.notice_sha256,
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Biometric option selected" }),
  ).toBeVisible();
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(
    screen.getByRole("button", { name: "Delete reference" }),
  ).toBeVisible();
  fireEvent.click(
    screen.getByRole("button", { name: "Withdraw current choice" }),
  );
  expect(service.withdrawEnrollment).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Confirm withdrawal" }));
  await waitFor(() =>
    expect(service.withdrawEnrollment).toHaveBeenCalledWith({
      command_id: expect.any(String),
      expected_revision: 5,
    }),
  );
  expect(
    await screen.findByRole("heading", { name: "Choice withdrawn" }),
  ).toBeVisible();
  expect(screen.getByText(/Reference removal confirmed/)).toHaveTextContent(
    "encrypted payloads have been removed. Historical status metadata remains below.",
  );
  expect(screen.getAllByText(/Encrypted payload removed/)).toHaveLength(3);
  for (const state of ["revoked", "expired", "deleted"]) {
    expect(screen.getByText(state, { exact: true })).toBeVisible();
  }
  expect(
    screen.queryByRole("button", {
      name: /Delete reference|Reference deleted/,
    }),
  ).not.toBeInTheDocument();
  expect(screen.queryByText(/not yet confirmed/)).not.toBeInTheDocument();
  expect(service.deleteEnrollmentReference).not.toHaveBeenCalled();
  expect(
    screen.queryByRole("button", { name: /capture|camera/i }),
  ).not.toBeInTheDocument();
});

it("keeps decline and assistance independent when no enrollment notice exists", async () => {
  const noPolicy = { ...view, policy: null };
  const declined: EnrollmentView = {
    ...noPolicy,
    revision: 5,
    choice: "DECLINED",
  };
  const requested: EnrollmentView = {
    ...declined,
    revision: 6,
    assistance_state: "REQUESTED",
  };
  vi.mocked(service.readEnrollment)
    .mockResolvedValueOnce(noPolicy)
    .mockResolvedValueOnce(declined)
    .mockResolvedValue(requested);
  vi.mocked(service.chooseEnrollment).mockResolvedValue(declined);
  vi.mocked(service.requestEnrollmentAssistance).mockResolvedValue(requested);
  page();
  await screen.findByText(/No current enrollment notice is available/);
  expect(
    screen.getByRole("button", { name: "Record biometric choice" }),
  ).toBeDisabled();
  expect(
    screen.getByRole("button", { name: "Choose assisted alternative" }),
  ).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "Decline biometrics" }));
  await screen.findByRole("heading", { name: "Biometric option declined" });
  expect(service.chooseEnrollment).toHaveBeenCalledWith({
    command_id: expect.any(String),
    expected_revision: 4,
    choice: "DECLINED",
  });
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Request assistance" }),
    ).toBeEnabled(),
  );
  fireEvent.click(screen.getByRole("button", { name: "Request assistance" }));
  await waitFor(() =>
    expect(service.requestEnrollmentAssistance).toHaveBeenCalledWith({
      command_id: expect.any(String),
      expected_revision: 5,
    }),
  );
  expect(
    await screen.findByRole("button", { name: "Assistance request pending" }),
  ).toBeDisabled();
});

it("requires notice review after conflict and clears private state when the session fails", async () => {
  vi.mocked(service.readEnrollment)
    .mockResolvedValueOnce(view)
    .mockResolvedValue({ ...view, revision: 8 });
  vi.mocked(service.chooseEnrollment).mockRejectedValueOnce(apiFailure(409));
  page();
  await screen.findByText(policy.notice_text);
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(
    screen.getByRole("button", { name: "Record biometric choice" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    /Review the refreshed notice/,
  );
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(
    screen.getByRole("button", { name: "Record biometric choice" }),
  ).toBeDisabled();
  vi.mocked(service.requestEnrollmentAssistance).mockRejectedValueOnce(
    apiFailure(401),
  );
  fireEvent.click(screen.getByRole("button", { name: "Request assistance" }));
  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Your session expired.",
    ),
  );
  expect(screen.queryByText(policy.notice_text)).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Decline biometrics" }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByText(/Your choice has been recorded/),
  ).not.toBeInTheDocument();
});

it("requires institution-scoped admin access and records policy and explicit assistance decisions without student controls", async () => {
  const denied = page("university_admin", "some-exam");
  expect(screen.getByRole("alert")).toHaveTextContent(/current access/);
  expect(service.readEnrollmentPolicy).not.toHaveBeenCalled();
  denied.unmount();
  vi.mocked(service.readEnrollmentPolicy).mockResolvedValue(null);
  vi.mocked(service.listEnrollmentAssistance).mockResolvedValue({
    items: [
      {
        student_id: "student",
        revision: 7,
        state: "REQUESTED",
        requested_at: "2026-10-20T12:00:00Z",
      },
    ],
    offset: 0,
    limit: 20,
  });
  vi.mocked(service.createEnrollmentPolicy).mockResolvedValue(policy);
  vi.mocked(service.decideEnrollmentAssistance).mockResolvedValue(view);
  page("university_admin");
  const text = await screen.findByRole("textbox", { name: /Notice text/ });
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  fireEvent.change(text, { target: { value: policy.notice_text } });
  fireEvent.submit(
    screen
      .getByRole("button", { name: "Record policy revision" })
      .closest("form")!,
  );
  await waitFor(() =>
    expect(service.createEnrollmentPolicy).toHaveBeenCalledWith({
      command_id: expect.any(String),
      expected_version: 0,
      notice_text: policy.notice_text,
      enabled: false,
      processing_basis_approval_sha256: null,
      approved_until: null,
      choice_valid_seconds: 86400,
      reference_valid_seconds: 604800,
    }),
  );
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Approve assistance" }),
    ).toBeEnabled(),
  );
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "IN_PERSON_CHECK" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Approve assistance" }));
  await waitFor(() =>
    expect(service.decideEnrollmentAssistance).toHaveBeenCalledWith("student", {
      command_id: expect.any(String),
      expected_revision: 7,
      decision: "APPROVED",
      reason: "IN_PERSON_CHECK",
    }),
  );
  expect(
    screen.queryByRole("button", { name: "Record biometric choice" }),
  ).not.toBeInTheDocument();
  expect(service.readEnrollment).not.toHaveBeenCalled();
});
