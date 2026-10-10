import { afterEach, expect, it, vi } from "vitest";
import { httpClient } from "./httpClient";
import {
  attemptHistory,
  eligibleExams,
  joinAttempt,
  listAttempts,
  readAttempt,
  staffCommand,
  studentCommand,
} from "./attemptService";

afterEach(() => vi.restoreAllMocks());
it("uses capped scoped reads and safely encoded IDs", async () => {
  const get = vi
    .spyOn(httpClient, "get")
    .mockResolvedValue({ data: { items: [] } });
  await eligibleExams(20);
  await listAttempts("opaque-exam", 40);
  await readAttempt("opaque/id");
  await attemptHistory("opaque/id", 20);
  expect(get).toHaveBeenCalledWith("/attempts/eligible-exams", {
    params: { offset: 20, limit: 20 },
  });
  expect(get).toHaveBeenCalledWith("/attempts", {
    params: { exam_id: "opaque-exam", offset: 40, limit: 20 },
  });
  expect(get).toHaveBeenCalledWith("/attempts/opaque%2Fid");
  expect(get).toHaveBeenCalledWith("/attempts/opaque%2Fid/history", {
    params: { offset: 20, limit: 20 },
  });
});
it("joins self only with CSRF and no browser owner/role/state authority", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic-csrf" },
  });
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: {} });
  await joinAttempt("opaque/id");
  expect(post).toHaveBeenCalledWith(
    "/attempts/exams/opaque%2Fid/join",
    {},
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
});
it("keeps exact idempotency and lease command across retries", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic-csrf" },
  });
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: {} });
  const body = {
    command_id: "synthetic-command",
    expected_revision: 3,
    device_id: "synthetic-device",
    lease_generation: 2,
  };
  await studentCommand("opaque/id", "start", body);
  await studentCommand("opaque/id", "start", body);
  expect(post).toHaveBeenNthCalledWith(
    1,
    "/attempts/opaque%2Fid/student-actions/start",
    body,
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
  expect(post.mock.calls[0]).toEqual(post.mock.calls[1]);
});
it("staff approval uses separate audited endpoint without student device authority", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic-csrf" },
  });
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: {} });
  const body = { command_id: "synthetic-command", expected_revision: 3 };
  await staffCommand("opaque/id", "approve_alternative", body);
  expect(post).toHaveBeenCalledWith(
    "/attempts/opaque%2Fid/staff-actions/approve_alternative",
    body,
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
});
it("denies mutations if CSRF or backend fails", async () => {
  vi.spyOn(httpClient, "get").mockRejectedValue(new Error("expired session"));
  const post = vi.spyOn(httpClient, "post");
  await expect(joinAttempt("opaque")).rejects.toThrow("expired session");
  expect(post).not.toHaveBeenCalled();
});
