import { defineConfig, devices } from "@playwright/test";

export const nativeDeviceArgs = [
  "--disable-gpu",
  "--force-renderer-accessibility",
  "--use-fake-device-for-media-stream=device-count=2",
  "--auto-select-tab-capture-source-by-title=NeuroProctor Automated Test Card",
];

export default defineConfig({
  testDir: "./tests/capture-native-integration",
  workers: 1,
  timeout: 180000,
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/capture-native-auto.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/capture-native-auto-browser",
  projects: [
    { name: "native-media", grepInvert: /screen-cancel/ },
    {
      name: "native-picker-reject",
      grep: /screen-cancel/,
      use: {
        launchOptions: {
          args: [
            "--disable-gpu",
            "--use-fake-device-for-media-stream=device-count=2",
            "--auto-reject-capture",
          ],
        },
      },
    },
  ],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:4175",
    // The installed Windows headless shell rejects both allowed and denied
    // getUserMedia calls with NotSupportedError; headed Chromium supports them.
    // Permission choices still use CDP, with no manual interaction required.
    headless: false,
    launchOptions: {
      args: nativeDeviceArgs,
    },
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
