import { AxiosError } from "axios";

import { fetchCsrfToken, httpClient, setCsrfToken } from "./httpClient";
import type { components } from "./generated/api";

type SessionPayload = components["schemas"]["SessionResponse"];

export type SessionUser = {
  id: string;
  name: string;
  email: string;
  authenticatedAt: number;
  expiresAt: number;
  role?: string;
  institutionId?: string;
};

export type AdminLoginPayload = {
  status: string;
  user: {
    id: string;
    subject: string;
    email: string;
    display_name: string;
    role: string;
    institution_id: string;
    authenticated_at: number;
  };
  expires_at: number;
  csrf_token: string;
};

function safeReturnTo(returnTo: string): string {
  let decoded: string;
  try {
    decoded = decodeURIComponent(returnTo);
  } catch {
    return "/";
  }
  if (
    !decoded.startsWith("/") ||
    decoded.startsWith("//") ||
    decoded.includes("\\") ||
    /[\u0000-\u0020]/u.test(decoded)
  ) {
    return "/";
  }
  return returnTo;
}

export function loginUrl(returnTo = "/app/dashboard"): string {
  return `/api/v1/auth/login?return_to=${encodeURIComponent(safeReturnTo(returnTo))}`;
}

export function beginSignIn(returnTo = "/app/dashboard"): void {
  window.location.assign(loginUrl(returnTo));
}

export async function loginWithCredentials(
  email: string,
  password: string,
): Promise<SessionUser> {
  const response = await httpClient.post<AdminLoginPayload>("/auth/login", {
    email,
    password,
  });
  if (response.data?.csrf_token) {
    setCsrfToken(response.data.csrf_token);
  }
  return {
    id: response.data.user.subject,
    name: response.data.user.display_name,
    email: response.data.user.email,
    authenticatedAt: response.data.user.authenticated_at,
    expiresAt: response.data.expires_at,
    role: response.data.user.role,
    institutionId: response.data.user.institution_id,
  };
}

export async function getCurrentSession(): Promise<SessionUser | null> {
  try {
    const response = await httpClient.get<SessionPayload>("/auth/session");
    // Eagerly prefetch CSRF token for future state-changing requests
    fetchCsrfToken().catch(() => {});
    const userData = response.data.user as {
      subject: string;
      display_name: string;
      email?: string | null;
      authenticated_at: number;
      role?: string | null;
      institution_id?: string | null;
    };
    return {
      id: userData.subject,
      name: userData.display_name,
      email: userData.email ?? "",
      authenticatedAt: userData.authenticated_at,
      expiresAt: response.data.expires_at,
      role: userData.role ?? undefined,
      institutionId: userData.institution_id ?? undefined,
    };
  } catch (error) {
    if (error instanceof AxiosError && error.response?.status === 401)
      return null;
    throw error;
  }
}

export async function signOut(): Promise<void> {
  try {
    const csrf = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
    await httpClient.post("/auth/logout", undefined, {
      headers: { "X-CSRF-Token": csrf.data.csrf_token },
    });
  } catch {
    // Best-effort logout on server
  } finally {
    setCsrfToken(null);
    if (typeof localStorage !== "undefined") {
      localStorage.removeItem("np_session_user");
      localStorage.removeItem("token");
    }
    if (typeof sessionStorage !== "undefined") {
      sessionStorage.clear();
    }
  }
}
