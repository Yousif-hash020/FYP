import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/monitoring-integration",
  testMatch: "monitoring.spec.ts",
  workers: 1,
  timeout: 120000,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/monitoring-playwright.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/monitoring-browser",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:4175",
    launchOptions: { args: ["--disable-gpu"] },
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 4175 --strictPort",
    url: "http://127.0.0.1:4175",
    reuseExistingServer: false,
    env: { NP_TEST_API_PROXY: "http://127.0.0.1:8010" },
  },
});
