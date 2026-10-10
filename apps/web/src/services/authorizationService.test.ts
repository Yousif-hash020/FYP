import { AxiosError, type AxiosResponse } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  getAuthorization,
  grantRole,
  hasRole,
  revokeRole,
  type AuthorizationContext,
} from "./authorizationService";
import { httpClient } from "./httpClient";

afterEach(() => vi.restoreAllMocks());

const context: AuthorizationContext = {
  schema_version: "1.0",
  principal: {
    id: "principal-a",
    institution_id: "tenant-a",
    status: "active",
  },
  assignments: [
    {
      id: "assignment-a",
      principal_id: "principal-a",
      institution_id: "tenant-a",
      role: "student",
      scope_type: "institution",
      scope_id: "tenant-a",
    },
  ],
};

describe("institutional authorization adapter", () => {
  it("checks trusted current role, institution, owner and active status", () => {
    expect(hasRole(context, ["student"])).toBe(true);
    expect(hasRole(context, ["university_admin"])).toBe(false);
    expect(hasRole(null, ["student"])).toBe(false);
    expect(hasRole({ ...context, assignments: [] }, ["student"])).toBe(false);
    expect(
      hasRole(
        { ...context, principal: { ...context.principal, status: "disabled" } },
        ["student"],
      ),
    ).toBe(false);
    expect(
      hasRole(
        {
          ...context,
          assignments: [
            { ...context.assignments[0], institution_id: "tenant-b" },
          ],
        },
        ["student"],
      ),
    ).toBe(false);
    expect(
      hasRole(
        {
          ...context,
          assignments: [
            { ...context.assignments[0], principal_id: "principal-b" },
          ],
        },
        ["student"],
      ),
    ).toBe(false);
  });

  it.each([
    [403, "PRINCIPAL_NOT_PROVISIONED", "not_provisioned"],
    [403, "PRINCIPAL_DISABLED", "disabled"],
    [401, "IDENTITY_DEACTIVATED", "unauthenticated"],
    [503, "AUTHORIZATION_UNAVAILABLE", "unavailable"],
  ])("clears all context on %s/%s", async (status, code, expected) => {
    vi.spyOn(httpClient, "get").mockRejectedValueOnce(
      new AxiosError("denied", "ERR_BAD_REQUEST", undefined, undefined, {
        status,
        data: { code },
      } as AxiosResponse),
    );
    await expect(getAuthorization()).resolves.toEqual({
      status: expected,
      context: null,
    });
    expect(localStorage.length).toBe(0);
  });

  it("fails closed on network errors", async () => {
    vi.spyOn(httpClient, "get").mockRejectedValueOnce(new Error("offline"));
    await expect(getAuthorization()).resolves.toEqual({
      status: "unavailable",
      context: null,
    });
  });

  it("uses CSRF for role grants without sending an authoritative institution field", async () => {
    vi.spyOn(httpClient, "get").mockResolvedValueOnce({
      data: { csrf_token: "synthetic-csrf" },
    });
    const post = vi.spyOn(httpClient, "post").mockResolvedValueOnce({});
    await grantRole("principal-b", "student", "tenant-a");
    expect(post).toHaveBeenCalledWith(
      "/authorization/assignments",
      {
        principal_id: "principal-b",
        role: "student",
        scope_type: "institution",
        scope_id: "tenant-a",
      },
      { headers: { "X-CSRF-Token": "synthetic-csrf" } },
    );
  });

  it("uses CSRF and encoded opaque assignment identifiers for revocation", async () => {
    vi.spyOn(httpClient, "get").mockResolvedValueOnce({
      data: { csrf_token: "synthetic-csrf" },
    });
    const remove = vi.spyOn(httpClient, "delete").mockResolvedValueOnce({});
    await revokeRole("opaque/id");
    expect(remove).toHaveBeenCalledWith(
      "/authorization/assignments/opaque%2Fid",
      { headers: { "X-CSRF-Token": "synthetic-csrf" } },
    );
  });
});
