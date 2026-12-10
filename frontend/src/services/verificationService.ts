import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type VerificationView = components["schemas"]["VerificationView"];
export type VerificationCommand = components["schemas"]["VerificationCommand"];
export type VerificationDisclosure =
  components["schemas"]["VerificationDisclosure"];
export type VerificationSettings =
  components["schemas"]["VerificationSettings"];

const path = (id: string) => `/verification/attempts/${encodeURIComponent(id)}`;

export async function readVerification(id: string): Promise<VerificationView> {
  return (await httpClient.get<VerificationView>(path(id))).data;
}

export async function verificationCommand(
  id: string,
  body: VerificationCommand,
): Promise<VerificationView> {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return (
    await httpClient.post<VerificationView>(`${path(id)}/commands`, body, {
      headers: { "X-CSRF-Token": data.csrf_token },
    })
  ).data;
}
