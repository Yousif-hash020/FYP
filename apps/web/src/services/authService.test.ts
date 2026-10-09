import { describe, expect, it } from "vitest";

import { getCurrentSession, signIn } from "./authService";

describe("Sprint 01 auth boundary", () => {
  it("does not restore a bearer token from browser storage", async () => {
    localStorage.setItem("token", "must-not-be-used");
    await expect(getCurrentSession()).resolves.toBeNull();
    expect(localStorage.getItem("token")).toBe("must-not-be-used");
  });

  it("labels local development identities as synthetic", async () => {
    const result = await signIn("demo@example.invalid", "not-a-real-password");
    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.user.synthetic).toBe(true);
      expect(result.user.id).toBe("synthetic-demo-user");
    }
  });
});
