import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    clearMocks: true,
    maxWorkers: 2,
    exclude: [
      ...configDefaults.exclude,
      "tests/e2e/**",
      "tests/integration/**",
      "tests/directory-integration/**",
      "tests/exams-integration/**",
      "tests/attempts-integration/**",
      "tests/media-integration/**",
      "tests/capture-integration/**",
      "tests/capture-native-integration/**",
      "tests/monitoring-integration/**",
      "tests/evidence-integration/**",
      // Native node:test build contract is mandatory via test:media-sdk, not Vitest.
      "tests/media-sdk-plugin.test.mjs",
    ],
  },
});
