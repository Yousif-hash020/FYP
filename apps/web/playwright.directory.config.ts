import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/directory-integration",
  workers: 1,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/directory-playwright.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/directory-browser",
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
    { name: "directory-desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "directory-mobile", use: { ...devices["Pixel 7"] } },
  ],
});
