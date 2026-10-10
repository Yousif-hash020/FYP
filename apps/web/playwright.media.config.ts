import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/media-integration",
  workers: 1,
  timeout: 90000,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/media-playwright.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/media-browser",
  use: {
    baseURL: "http://127.0.0.1:4175",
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
  projects: [{ name: "media-desktop", use: { ...devices["Desktop Chrome"] } }],
});
