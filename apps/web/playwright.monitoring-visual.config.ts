import { defineConfig, devices } from "@playwright/test";
import monitoring from "./playwright.monitoring.config";

export default defineConfig({
  ...monitoring,
  testMatch: "visual.spec.ts",
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/monitoring-visual.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/monitoring-visual",
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    {
      name: "mobile",
      use: { ...devices["iPhone 13"], defaultBrowserType: "chromium" },
    },
  ],
});
