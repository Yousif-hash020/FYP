import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/evidence-integration",
  timeout: 150000,
  workers: 1,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:4175",
    headless: true,
    launchOptions: { args: ["--disable-gpu"] },
  },
  reporter: [
    ["list"],
    [
      "junit",
      { outputFile: "../../artifacts/test-results/evidence-browser.xml" },
    ],
  ],
  outputDir: "../../artifacts/test-results/evidence-browser",
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 4175 --strictPort",
    url: "http://127.0.0.1:4175",
    reuseExistingServer: false,
    timeout: 60000,
    env: {
      NP_TEST_API_PROXY: "http://127.0.0.1:8010",
      NP_TEST_EVIDENCE_PROXY: "http://127.0.0.1:8011",
    },
  },
});
