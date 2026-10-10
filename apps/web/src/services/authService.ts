import { AxiosError } from "axios";

import { httpClient } from "./httpClient";

type SessionPayload = {
  user: {
    subject: string;
    display_name: string;
    email: string | null;
    authenticated_at: number;
  };
  expires_at: number;
};

export type SessionUser = {
  id: string;
  name: string;
  email: string;
  authenticatedAt: number;
  expiresAt: number;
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

export async function getCurrentSession(): Promise<SessionUser | null> {
  try {
    const response = await httpClient.get<SessionPayload>("/auth/session");
    return {
      id: response.data.user.subject,
      name: response.data.user.display_name,
      email: response.data.user.email ?? "",
      authenticatedAt: response.data.user.authenticated_at,
      expiresAt: response.data.expires_at,
    };
  } catch (error) {
    if (error instanceof AxiosError && error.response?.status === 401)
      return null;
    throw error;
  }
}

export async function signOut(): Promise<void> {
  const csrf = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  await httpClient.post("/auth/logout", undefined, {
    headers: { "X-CSRF-Token": csrf.data.csrf_token },
  });
}
