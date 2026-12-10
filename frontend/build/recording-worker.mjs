import { build } from "vite";
import { resolve } from "node:path";
import { cookieMediaTransport } from "./media-sdk-plugin.mjs";

await build({
  configFile: false,
  plugins: [cookieMediaTransport()],
  build: {
    outDir: "dist-recording",
    emptyOutDir: true,
    lib: {
      entry: resolve("src/evidence-worker/recording.ts"),
      formats: ["es"],
      fileName: () => "recording.js",
    },
  },
});
