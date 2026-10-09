import { apiErrorMessage, httpClient } from "./httpClient";

export type UserRole =
  "student" | "invigilator" | "reviewer" | "exam_admin" | "university_admin";

export type SessionUser = {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  synthetic?: boolean;
};

export type AuthResult =
  { success: true; user: SessionUser } | { success: false; message: string };

const demoMode =
  import.meta.env.VITE_RUNTIME_MODE === "demo" || import.meta.env.DEV;

function syntheticUser(
  email: string,
  name = "Synthetic Demo Operator",
): SessionUser {
  return {
    id: "synthetic-demo-user",
    name,
    email,
    role: "invigilator",
    synthetic: true,
  };
}

export async function getCurrentSession(): Promise<SessionUser | null> {
  if (demoMode) return null;
  try {
    const response = await httpClient.get<{ user: SessionUser }>(
      "/auth/session",
    );
    return response.data.user;
  } catch {
    return null;
  }
}

export async function signIn(
  email: string,
  _password: string,
): Promise<AuthResult> {
  if (demoMode) return { success: true, user: syntheticUser(email) };
  try {
    const response = await httpClient.post<{ user: SessionUser }>(
      "/auth/login",
      { email },
    );
    return { success: true, user: response.data.user };
  } catch (error) {
    return { success: false, message: apiErrorMessage(error) };
  }
}

export async function registerDemo(
  name: string,
  email: string,
): Promise<AuthResult> {
  if (demoMode) return { success: true, user: syntheticUser(email, name) };
  return { success: false, message: "Self-registration is not enabled." };
}

export async function signOut(): Promise<void> {
  if (!demoMode) await httpClient.post("/auth/logout");
}

export async function updateCurrentProfile(
  name: string,
  email: string,
): Promise<AuthResult> {
  if (demoMode) return { success: true, user: syntheticUser(email, name) };
  try {
    const response = await httpClient.put<{ user: SessionUser }>(
      "/auth/profile",
      { name, email },
    );
    return { success: true, user: response.data.user };
  } catch (error) {
    return { success: false, message: apiErrorMessage(error) };
  }
}
