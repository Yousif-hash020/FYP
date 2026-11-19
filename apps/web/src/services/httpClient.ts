import axios, { AxiosError, type AxiosInstance, type InternalAxiosRequestConfig } from "axios";

export type ApiErrorEnvelope = {
  code: string;
  message: string;
  request_id: string;
};

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

let inMemoryCsrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

export const httpClient: AxiosInstance = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10_000,
  withCredentials: true,
  headers: { Accept: "application/json" },
});

const STATE_CHANGING_METHODS = new Set(["post", "put", "patch", "delete"]);

httpClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const method = config.method?.toLowerCase();
  if (method && STATE_CHANGING_METHODS.has(method)) {
    if (inMemoryCsrfToken && !config.headers["X-CSRF-Token"]) {
      config.headers["X-CSRF-Token"] = inMemoryCsrfToken;
    }
  }
  return config;
});

export function apiErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorEnvelope> | undefined;
    return body?.message ?? "The service is temporarily unavailable.";
  }
  return "The service is temporarily unavailable.";
}
