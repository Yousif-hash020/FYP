import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { env } from "node:process";

const testProxy = env.NP_TEST_API_PROXY;
if (testProxy && testProxy !== "http://127.0.0.1:8010") {
  throw new Error(
    "The test API proxy must be the fixed loopback fixture server",
  );
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [tailwindcss(), react()],
  server: {
    proxy: {
      "/api": testProxy ?? "http://127.0.0.1:8000",
    },
  },
});
