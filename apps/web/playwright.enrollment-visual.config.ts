import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/enrollment",
  testMatch: "visual.fixture.ts",
  workers: 1,
  retries: 0,
  timeout: 60000,
  reporter: [
    ["list"],
    [
      "junit",
      {
        outputFile:
          "../../artifacts/test-results/sprint12-enrollment-visual.xml",
      },
    ],
  ],
  outputDir: "../../artifacts/test-results/enrollment-visual",
  use: {
    baseURL: "http://127.0.0.1:4182",
    launchOptions: { args: ["--disable-gpu"] },
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    {
      name: "mobile",
      use: { ...devices["iPhone 13"], defaultBrowserType: "chromium" },
    },
  ],
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 4182 --strictPort",
    url: "http://127.0.0.1:4182",
    reuseExistingServer: false,
    timeout: 60000,
  },
});
