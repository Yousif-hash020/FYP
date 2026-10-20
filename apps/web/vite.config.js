import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { env } from "node:process";
import { cookieMediaTransport } from "./build/media-sdk-plugin.mjs";

const testProxy = env.NP_TEST_API_PROXY;
const evidenceProxy = env.NP_TEST_EVIDENCE_PROXY;
if (evidenceProxy && evidenceProxy !== "http://127.0.0.1:8011") {
  throw new Error("Evidence test proxy must be the fixed loopback worker");
}
if (testProxy && testProxy !== "http://127.0.0.1:8010") {
  throw new Error(
    "The test API proxy must be the fixed loopback fixture server",
  );
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [cookieMediaTransport(), tailwindcss(), react()],
  optimizeDeps: { exclude: ["livekit-client"] },
  server: {
    proxy: {
      "/media/evidence": { target: evidenceProxy ?? "http://127.0.0.1:8030" },
      "/api": { target: testProxy ?? "http://127.0.0.1:8000", ws: true },
    },
  },
});
