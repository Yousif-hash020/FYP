import axios, { AxiosError, type AxiosInstance, type InternalAxiosRequestConfig } from "axios";

export type ApiErrorEnvelope = {
  code: string;
  message: string;
  request_id: string;
};

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

let inMemoryCsrfToken: string | null = null;
let csrfFetchPromise: Promise<string | null> | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

let csrfClient: AxiosInstance | null = null;

function getCsrfClient(): AxiosInstance {
  if (!csrfClient) {
    csrfClient = axios.create({
      baseURL: apiBaseUrl,
      timeout: 5_000,
      withCredentials: true,
      headers: { Accept: "application/json" },
    });
  }
  return csrfClient;
}

export async function fetchCsrfToken(force = false): Promise<string | null> {
  if (inMemoryCsrfToken && !force) {
    return inMemoryCsrfToken;
  }
  if (!csrfFetchPromise || force) {
    csrfFetchPromise = getCsrfClient()
      .get<{ csrf_token: string }>("/auth/csrf")
      .then((res) => {
        inMemoryCsrfToken = res.data?.csrf_token ?? null;
        return inMemoryCsrfToken;
      })
      .catch(() => {
        return null;
      })
      .finally(() => {
        csrfFetchPromise = null;
      });
  }
  return csrfFetchPromise;
}

export const httpClient: AxiosInstance = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10_000,
  withCredentials: true,
  headers: { Accept: "application/json" },
});

const STATE_CHANGING_METHODS = new Set(["post", "put", "patch", "delete"]);

httpClient.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  const method = config.method?.toLowerCase();
  if (method && STATE_CHANGING_METHODS.has(method)) {
    if (!inMemoryCsrfToken && !config.headers["X-CSRF-Token"]) {
      await fetchCsrfToken();
    }
    if (inMemoryCsrfToken && !config.headers["X-CSRF-Token"]) {
      config.headers["X-CSRF-Token"] = inMemoryCsrfToken;
      if (typeof config.headers?.set === "function") {
        config.headers.set("X-CSRF-Token", inMemoryCsrfToken);
      }
    }
  }
  return config;
});

httpClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiErrorEnvelope>) => {
    const originalRequest = error.config as (InternalAxiosRequestConfig & { _csrfRetry?: boolean }) | undefined;
    if (
      originalRequest &&
      error.response?.status === 403 &&
      !originalRequest._csrfRetry
    ) {
      const code = error.response.data?.code;
      if (code === "CSRF_REQUIRED" || code === "CSRF_INVALID") {
        originalRequest._csrfRetry = true;
        const freshToken = await fetchCsrfToken(true);
        if (freshToken) {
          originalRequest.headers["X-CSRF-Token"] = freshToken;
          if (typeof originalRequest.headers?.set === "function") {
            originalRequest.headers.set("X-CSRF-Token", freshToken);
          }
          return httpClient(originalRequest);
        }
      }
    }
    return Promise.reject(error);
  }
);

export function apiErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const body = error.response?.data as Partial<ApiErrorEnvelope> | undefined;
    return body?.message ?? "The service is temporarily unavailable.";
  }
  return "The service is temporarily unavailable.";
}
