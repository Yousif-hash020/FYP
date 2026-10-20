import { afterEach, expect, it, vi } from "vitest";
import { httpClient } from "../../src/services/httpClient";
import {
  chooseEnrollment,
  deleteEnrollmentReference,
  listEnrollmentAssistance,
  requestEnrollmentAssistance,
} from "../../src/services/enrollmentService";

afterEach(() => vi.restoreAllMocks());

it("uses cookie adapter reads, fresh CSRF for each command, exact notice metadata and encoded reference identifiers", async () => {
  const get = vi
    .spyOn(httpClient, "get")
    .mockResolvedValue({ data: { csrf_token: "csrf-one" } });
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: {} });
  const command = {
    command_id: "00000000-0000-4000-8000-000000000001",
    expected_revision: 2,
  };
  const choice = {
    ...command,
    choice: "BIOMETRIC" as const,
    policy_version: 3,
    notice_version: 4,
    notice_sha256: "a".repeat(64),
  };
  await chooseEnrollment(choice);
  get.mockResolvedValueOnce({ data: { csrf_token: "csrf-two" } });
  await requestEnrollmentAssistance(command);
  await deleteEnrollmentReference("reference/id", command);
  expect(get.mock.calls.filter(([path]) => path === "/auth/csrf")).toHaveLength(
    3,
  );
  expect(post).toHaveBeenNthCalledWith(1, "/enrollment/choices", choice, {
    headers: { "X-CSRF-Token": "csrf-one" },
  });
  expect(post).toHaveBeenNthCalledWith(2, "/enrollment/assistance", command, {
    headers: { "X-CSRF-Token": "csrf-two" },
  });
  expect(post).toHaveBeenNthCalledWith(
    3,
    "/enrollment/references/reference%2Fid/delete",
    command,
    { headers: { "X-CSRF-Token": "csrf-one" } },
  );
  await listEnrollmentAssistance(20);
  expect(get).toHaveBeenCalledWith("/enrollment/assistance", {
    params: { offset: 20, limit: 20 },
  });
  get.mockRejectedValueOnce(new Error("Session expired"));
  await expect(requestEnrollmentAssistance(command)).rejects.toThrow(
    "Session expired",
  );
  expect(post).toHaveBeenCalledTimes(3);
});
