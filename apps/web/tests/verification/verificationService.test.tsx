import { afterEach, expect, it, vi } from "vitest";
import { httpClient } from "../../src/services/httpClient";
import {
  readVerification,
  verificationCommand,
} from "../../src/services/verificationService";

afterEach(() => vi.restoreAllMocks());
it("uses encoded cookie reads and fresh CSRF for unchanged retry bodies without inventing authority fields", async () => {
  const get = vi
    .spyOn(httpClient, "get")
    .mockResolvedValue({ data: { csrf_token: "first-csrf" } });
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: {} });
  await readVerification("attempt/id");
  const body = {
    command_id: "synthetic-command",
    expected_revision: 5,
    action: "CHECK" as const,
    device_id: "existing-device",
    lease_generation: 2,
  };
  await verificationCommand("attempt/id", body);
  get.mockResolvedValueOnce({ data: { csrf_token: "fresh-csrf" } });
  await verificationCommand("attempt/id", body);
  expect(get).toHaveBeenCalledWith("/verification/attempts/attempt%2Fid");
  expect(post).toHaveBeenNthCalledWith(
    1,
    "/verification/attempts/attempt%2Fid/commands",
    body,
    { headers: { "X-CSRF-Token": "first-csrf" } },
  );
  expect(post).toHaveBeenNthCalledWith(
    2,
    "/verification/attempts/attempt%2Fid/commands",
    body,
    { headers: { "X-CSRF-Token": "fresh-csrf" } },
  );
  expect(get.mock.calls.filter(([path]) => path === "/auth/csrf")).toHaveLength(
    2,
  );
  get.mockRejectedValueOnce(new Error("Session expired"));
  await expect(verificationCommand("attempt/id", body)).rejects.toThrow(
    "Session expired",
  );
  expect(post).toHaveBeenCalledTimes(2);
});
