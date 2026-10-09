import axios, { AxiosError, type AxiosInstance } from "axios";

export type ApiErrorEnvelope = {
  code: string;
  message: string;
  request_id: string;
};

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export const httpClient: AxiosInstance = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10_000,
  withCredentials: true,
  headers: { Accept: "application/json" },
});

export function apiErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorEnvelope> | undefined;
    return body?.message ?? "The service is temporarily unavailable.";
  }
  return "The service is temporarily unavailable.";
}
