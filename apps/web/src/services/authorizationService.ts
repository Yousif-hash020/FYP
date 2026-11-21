import { AxiosError } from "axios";
import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export const roles = [
  "student",
  "invigilator",
  "reviewer",
  "exam_admin",
  "university_admin",
] as const;
export type Role = components["schemas"]["Role"];
export type Assignment = components["schemas"]["Assignment"];
export type AuthorizationContext =
  components["schemas"]["AuthorizationContext"];
export type AccessState = {
  status:
    | "ready"
    | "not_provisioned"
    | "disabled"
    | "unavailable"
    | "unauthenticated";
  context: AuthorizationContext | null;
};

export async function getAuthorization(): Promise<AccessState> {
  try {
    const result = await httpClient.get<AuthorizationContext>(
      "/authorization/context",
    );
    return { status: "ready", context: result.data };
  } catch (error) {
    if (error instanceof AxiosError) {
      if (error.response?.status === 401)
        return { status: "unauthenticated", context: null };
      if (error.response?.data?.code === "PRINCIPAL_NOT_PROVISIONED")
        return { status: "not_provisioned", context: null };
      if (error.response?.data?.code === "PRINCIPAL_DISABLED")
        return { status: "disabled", context: null };
    }
    // No previously cached privileges survive a failed refresh.
    return { status: "unavailable", context: null };
  }
}

export function hasRole(
  context: AuthorizationContext | null,
  permitted: readonly Role[],
): boolean {
  if (!context || !context.assignments) return false;
  if (context.principal) {
    if (context.principal.status !== "active") return false;
    return context.assignments.some(
      (assignment) =>
        (assignment.institution_id === undefined ||
          assignment.institution_id === context.principal.institution_id) &&
        (assignment.principal_id === undefined ||
          assignment.principal_id === context.principal.id) &&
        permitted.includes(assignment.role),
    );
  }
  return context.assignments.some((assignment) => permitted.includes(assignment.role));
}

async function csrfHeaders(): Promise<{ "X-CSRF-Token": string }> {
  const result = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return { "X-CSRF-Token": result.data.csrf_token };
}

export async function grantRole(
  principalId: string,
  role: Role,
  institutionId: string,
): Promise<void> {
  await httpClient.post(
    "/authorization/assignments",
    {
      principal_id: principalId,
      role,
      scope_type: "institution",
      scope_id: institutionId,
    },
    { headers: await csrfHeaders() },
  );
}

export async function revokeRole(assignmentId: string): Promise<void> {
  await httpClient.delete(
    `/authorization/assignments/${encodeURIComponent(assignmentId)}`,
    { headers: await csrfHeaders() },
  );
}

export async function listAssignments(
  principalId: string,
): Promise<Assignment[]> {
  const result = await httpClient.get<{ items: Assignment[] }>(
    "/authorization/assignments",
    { params: { principal_id: principalId, limit: 100 } },
  );
  return result.data.items;
}
