import { AxiosError, type AxiosResponse } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";

import { getCurrentSession, loginUrl, loginWithCredentials, signOut } from "./authService";
import { getCsrfToken, httpClient, setCsrfToken } from "./httpClient";

afterEach(() => {
  vi.restoreAllMocks();
  setCsrfToken(null);
});

describe("OIDC browser session adapter", () => {
  it("builds a same-origin login URL and rejects unsafe return targets", () => {
    expect(loginUrl("/app/dashboard?tab=one")).toBe(
      "/api/v1/auth/login?return_to=%2Fapp%2Fdashboard%3Ftab%3Done",
    );
    expect(loginUrl("https://evil.example/steal")).toBe(
      "/api/v1/auth/login?return_to=%2F",
    );
    expect(loginUrl("//evil.example/steal")).toBe(
      "/api/v1/auth/login?return_to=%2F",
    );
  });

  it("maps only server-authenticated identity claims", async () => {
    vi.spyOn(httpClient, "get").mockResolvedValueOnce({
      data: {
        user: {
          subject: "subject-1",
          display_name: "Synthetic Student",
          email: "student@example.invalid",
          authenticated_at: 100,
        },
        expires_at: 200,
      },
    });
    await expect(getCurrentSession()).resolves.toEqual({
      id: "subject-1",
      name: "Synthetic Student",
      email: "student@example.invalid",
      authenticatedAt: 100,
      expiresAt: 200,
    });
    expect(localStorage.length).toBe(0);
  });

  it("treats an expired or revoked server session as signed out", async () => {
    vi.spyOn(httpClient, "get").mockRejectedValueOnce(
      new AxiosError("expired", "ERR_BAD_REQUEST", undefined, undefined, {
        status: 401,
      } as AxiosResponse),
    );
    await expect(getCurrentSession()).resolves.toBeNull();
  });

  it("obtains a CSRF token before logout and clears it", async () => {
    setCsrfToken("initial-csrf");
    const get = vi
      .spyOn(httpClient, "get")
      .mockResolvedValueOnce({ data: { csrf_token: "csrf-value" } });
    const post = vi
      .spyOn(httpClient, "post")
      .mockResolvedValueOnce({ data: undefined });
    await signOut();
    expect(get).toHaveBeenCalledWith("/auth/csrf");
    expect(post).toHaveBeenCalledWith("/auth/logout", undefined, {
      headers: { "X-CSRF-Token": "csrf-value" },
    });
    expect(getCsrfToken()).toBeNull();
  });

  it("stores CSRF token on successful login and clears on logout", async () => {
    vi.spyOn(httpClient, "post").mockResolvedValueOnce({
      data: {
        status: "authenticated",
        user: {
          id: "admin-1",
          subject: "admin-1",
          email: "admin@example.com",
          display_name: "Admin User",
          role: "university_admin",
          institution_id: "inst-1",
          authenticated_at: 100,
        },
        expires_at: 200,
        csrf_token: "login-csrf-token-xyz",
      },
    });

    const user = await loginWithCredentials("admin@example.com", "Password#12345");
    expect(user.id).toBe("admin-1");
    expect(getCsrfToken()).toBe("login-csrf-token-xyz");
  });
});
