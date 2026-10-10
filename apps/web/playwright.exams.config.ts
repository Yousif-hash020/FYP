import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/exams-integration",
  workers: 1,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/exams-playwright.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/exams-browser",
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
  projects: [
    { name: "exams-desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "exams-mobile", use: { ...devices["Pixel 7"] } },
  ],
});
