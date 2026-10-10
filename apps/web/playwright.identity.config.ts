import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/integration",
  workers: 1,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/identity-playwright.xml" },
    ],
  ],
  use: { baseURL: "http://localhost:5173", trace: "off" },
  projects: [
    { name: "identity-desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "identity-mobile", use: { ...devices["Pixel 7"] } },
  ],
});
