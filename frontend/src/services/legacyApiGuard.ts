import axios from "axios";

export const legacyApiExplicitlyEnabled =
  import.meta.env.VITE_ENABLE_LEGACY_API === "true";

if (!legacyApiExplicitlyEnabled) {
  axios.interceptors.request.use((config) => {
    const error = new Error(
      "LEGACY_API_DISABLED: this preserved screen is not connected to a trusted Sprint 01 API.",
    );
    error.name = "LegacyApiDisabledError";
    return Promise.reject(error);
  });
}
