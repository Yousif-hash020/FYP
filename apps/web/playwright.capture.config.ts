import { defineConfig, devices } from "@playwright/test";
const manual = process.env.NP_CAPTURE_MANUAL === "true";
export default defineConfig({
  testDir: "./tests/capture-integration",
  workers: 1,
  timeout: manual ? 1800000 : 65000,
  reporter: [
    ["list"],
    [
      "junit",
      {
        outputFile: manual
          ? "../../artifacts/test-results/capture-native-session.xml"
          : "../../artifacts/test-results/capture-playwright.xml",
      },
    ],
  ],
  outputDir: manual
    ? "../../artifacts/test-results/capture-native-browser"
    : "../../artifacts/test-results/capture-browser",
  use: {
    baseURL: "http://127.0.0.1:4175",
    trace: "off",
    screenshot: "off",
    video: "off",
    headless: !manual,
  },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 4175 --strictPort",
    url: "http://127.0.0.1:4175",
    reuseExistingServer: false,
    env: { NP_TEST_API_PROXY: "http://127.0.0.1:8010" },
  },
  projects: manual
    ? [
        {
          name: "capture-desktop-manual",
          use: { ...devices["Desktop Chrome"] },
        },
      ]
    : [
        { name: "capture-desktop", use: { ...devices["Desktop Chrome"] } },
        { name: "capture-mobile", use: { ...devices["Pixel 7"] } },
      ],
});
