import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const SDK_SUFFIX = "/livekit-client/dist/livekit-client.esm.mjs";
const SDK_SHA256 =
  "13dba7e174d59892a6cd8f0647fc132fe56da4e065c60d7bd7aaa3ce15009d54";
const TOKEN_INSERTION = "params.set('access_token', token);";

export function adaptPinnedMediaSdk(code) {
  const hash = createHash("sha256").update(code).digest("hex");
  if (hash !== SDK_SHA256 || code.split(TOKEN_INSERTION).length !== 3) {
    throw new Error("Pinned media SDK changed: review transport before build");
  }
  // Load the verified original before Vite normalizes/transforms dependencies.
  // No browser SFU token is supplied; all RTC/protocol code remains upstream.
  return {
    code: code.replaceAll(
      TOKEN_INSERTION,
      "/* authentication is server-side at the same-origin gateway */",
    ),
    map: null,
  };
}

export function cookieMediaTransport() {
  return {
    name: "neuroproctor-cookie-media-transport",
    enforce: "pre",
    load(id) {
      const clean = id.split("?")[0].replaceAll("\\", "/");
      if (!clean.endsWith(SDK_SUFFIX)) return null;
      return adaptPinnedMediaSdk(readFileSync(clean, "utf8"));
    },
  };
}
