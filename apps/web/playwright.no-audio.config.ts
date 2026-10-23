import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/no-audio",
  testMatch: "capture.fixture.ts",
  workers: 1,
  retries: 0,
  timeout: 30000,
  reporter: [
    ["list"],
    [
      "junit",
      {
        outputFile: "../../artifacts/test-results/no-audio-native-browser.xml",
      },
    ],
  ],
  outputDir: "../../artifacts/test-results/no-audio-native-browser",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:4184",
    headless: true,
    launchOptions: {
      args: [
        "--use-fake-device-for-media-stream",
        "--auto-select-tab-capture-source-by-title=NeuroProctor Automated Test Card",
        "--allow-http-screen-capture",
        "--enable-usermedia-screen-capturing",
      ],
    },
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 4184 --strictPort",
    url: "http://127.0.0.1:4184",
    reuseExistingServer: false,
  },
});
