import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import test from "node:test";
import {
  adaptPinnedMediaSdk,
  cookieMediaTransport,
} from "../build/media-sdk-plugin.mjs";

const sourcePath = fileURLToPath(
  new URL(
    "../node_modules/livekit-client/dist/livekit-client.esm.mjs",
    import.meta.url,
  ),
);
const code = readFileSync(sourcePath, "utf8");

test("exact pinned SDK omits both bearer query insertions without changing RTC protocol", () => {
  const plugin = cookieMediaTransport();
  const result = plugin.load(sourcePath + "?v=synthetic");
  assert.ok(result);
  assert.equal(
    result.code.includes("params.set('access_token', token);"),
    false,
  );
  assert.equal(result.code.split("authentication is server-side").length, 3);
  assert.ok(result.code.includes("createJoinRequestConnectionParams"));
  assert.ok(result.code.includes("RTCPeerConnection"));
});

test("SDK change fails closed; unrelated application modules are untouched", () => {
  const plugin = cookieMediaTransport();
  assert.throws(
    () => adaptPinnedMediaSdk(code + "\n"),
    /Pinned media SDK changed/,
  );
  assert.equal(plugin.load("/some-app/src/index.ts"), null);
});
