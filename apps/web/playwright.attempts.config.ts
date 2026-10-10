import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/attempts-integration",
  workers: 1,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/attempts-playwright.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/attempts-browser",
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
    { name: "attempts-desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "attempts-mobile", use: { ...devices["Pixel 7"] } },
  ],
});
