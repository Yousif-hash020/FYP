import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import type { Attempt } from "../../src/services/attemptService";

declare global {
  interface Window {
    noAudioCapture: {
      constraints: { source: string; audio: unknown }[];
      streams: MediaStream[];
      published: string[];
      errors: string[];
    };
  }
}

async function setup(
  page: Page,
  context: BrowserContext,
  camera: "granted" | "denied",
) {
  await page.addInitScript(() => {
    const observation = {
      constraints: [] as { source: string; audio: unknown }[],
      streams: [] as MediaStream[],
      published: [] as string[],
      errors: [] as string[],
    };
    window.noAudioCapture = observation;
    const devices = navigator.mediaDevices;
    const user = devices.getUserMedia.bind(devices),
      display = devices.getDisplayMedia.bind(devices);
    devices.getUserMedia = async (constraints) => {
      observation.constraints.push({
        source: "camera",
        audio: constraints?.audio,
      });
      let stream: MediaStream;
      try { stream = await user(constraints); }
      catch (error) { observation.errors.push(String(error)); console.log("Native acquisition error", String(error)); throw error; }
      observation.streams.push(stream);
      return stream;
    };
    devices.getDisplayMedia = async (constraints) => {
      observation.constraints.push({
        source: "screen_share",
        audio: constraints?.audio,
      });
      const stream = await display(constraints);
      observation.streams.push(stream);
      return stream;
    };
  });
  // Only transport is stubbed. Chromium performs native acquisition/permission checks
  // using its explicit fake video devices and native screen test-card capture.
  await page.route("**/src/services/mediaTransport.ts*", (route) =>
    route.fulfill({
      contentType: "text/javascript",
      body: `export const Track = { Source: { Camera: "camera", ScreenShare: "screen_share" } };
      export const RoomEvent = { Reconnecting: "reconnecting", SignalReconnecting: "signalReconnecting", Disconnected: "disconnected" };
      export async function issueMediaGrant(attempt) { const id = crypto.randomUUID(); return { id, attempt_id: attempt, purpose: "student", status: "ISSUED", expires_at: new Date(Date.now()+30000).toISOString(), signaling_path: "/api/v1/media/grants/"+id+"/rtc", can_publish: true, can_subscribe: false, allowed_sources: ["camera", "screen_share"] }; }
      export async function releaseMediaGrant() {}
      export async function connectMedia() { return { localParticipant: { async publishTrack(track) { window.noAudioCapture.published.push(track.kind); }, async unpublishTrack() {} }, on() {}, off() {}, async disconnect() {} }; }`,
    }),
  );
  page.on("console", message => { if (message.text().includes("Native acquisition")) console.log(message.text()); });
  await page.goto("/tests/no-audio/capture.html");
  const client = await context.newCDPSession(page);
  const { targetInfo } = await client.send("Target.getTargetInfo");
  for (const [name, setting] of [
    ["camera", camera],
    ["microphone", "denied"],
  ] as const) {
    await client.send("Browser.setPermission", {
      permission: { name },
      setting,
      origin: "http://127.0.0.1:4184",
      browserContextId: targetInfo.browserContextId,
    });
  }
  await page.evaluate(async () => {
    const reactPath = "/node_modules/.vite/deps/react.js";
    const domPath = "/node_modules/.vite/deps/react-dom_client.js";
    const componentPath = "/src/components/StudentCapturePanel.tsx";
    const React = (await import(/* @vite-ignore */ reactPath))
      .default as typeof import("react");
    const { createRoot } = (await import(/* @vite-ignore */ domPath))
      .default as typeof import("react-dom/client");
    const { default: Panel } = (await import(
      /* @vite-ignore */ componentPath
    )) as typeof import("../../src/components/StudentCapturePanel");
    const now = Date.now();
    const attempt = {
      id: "11111111-1111-4111-8111-111111111111",
      effective_state: "ACTIVE",
      state: "ACTIVE",
      lease_generation: 1,
      current_policy_version: 1,
      acknowledgement_current: true,
      path: "standard",
      server_time: new Date(now).toISOString(),
      exam: {
        end_at: new Date(now + 3600000).toISOString(),
        policy: { camera_required: true, screen_required: true },
      },
    } as Attempt;
    createRoot(document.getElementById("fixture")!).render(
      React.createElement(Panel, {
        attempt,
        ownedLease: true,
        deviceId: "22222222-2222-4222-8222-222222222222",
      }),
    );
  });
  return page.getByRole("region", { name: "Student media capture" });
}

async function microphonePermission(page: Page) {
  return page.evaluate(
    async () =>
      (
        await navigator.permissions.query({
          name: "microphone" as PermissionName,
        })
      ).state,
  );
}

test("native Chromium camera and screen remain video-only with microphone denied", async ({
  page,
  context,
  browser,
}, info) => {
  const panel = await setup(page, context, "granted");
  await expect(
    panel.getByRole("button", { name: /microphone|mute/i }),
  ).toHaveCount(0);
  await expect(panel.getByLabel(/microphone/i)).toHaveCount(0);
  expect(await microphonePermission(page)).toBe("denied");
  await panel
    .getByRole("button", { name: "Start camera", exact: true })
    .click();
  await expect(panel).toContainText("Camera: PUBLISHING").catch(async error => {
    console.log("Native observation", await page.evaluate(() => ({ constraints: window.noAudioCapture.constraints, errors: window.noAudioCapture.errors })));
    throw error;
  });
  await expect
    .poll(() =>
      page
        .getByLabel("Local camera preview")
        .evaluate((v: HTMLVideoElement) => v.videoWidth),
    )
    .toBeGreaterThan(0);
  await panel
    .getByRole("button", { name: "Share screen", exact: true })
    .click();
  await expect(panel).toContainText("Screen: PUBLISHING", { timeout: 15000 });
  await expect
    .poll(() =>
      page
        .getByLabel("Local screen preview")
        .evaluate((v: HTMLVideoElement) => v.videoWidth),
    )
    .toBeGreaterThan(0);
  const observations = await page.evaluate(() => ({
    requests: window.noAudioCapture.constraints,
    kinds: window.noAudioCapture.streams.map((s) =>
      s.getTracks().map((t) => t.kind),
    ),
    published: window.noAudioCapture.published,
  }));
  expect(observations.requests).toEqual([
    { source: "camera", audio: false },
    { source: "screen_share", audio: false },
  ]);
  expect(observations.kinds).toEqual([["video"], ["video"]]);
  expect(observations.published).toEqual(["video", "video"]);
  expect(await microphonePermission(page)).toBe("denied");
  await page.screenshot({
    path: "../../artifacts/test-results/no-audio-capture-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 375, height: 812 });
  await expect
    .poll(() =>
      page.locator("body").evaluate((e) => e.scrollWidth <= e.clientWidth),
    )
    .toBe(true);
  await page.screenshot({
    path: "../../artifacts/test-results/no-audio-capture-mobile.png",
    fullPage: true,
  });
  await panel.getByRole("button", { name: "Stop camera", exact: true }).click();
  await expect(panel).toContainText("Screen: PUBLISHING");
  await panel
    .getByRole("button", { name: "Stop all capture", exact: true })
    .click();
  expect(
    await page.evaluate(() =>
      window.noAudioCapture.streams.every((s) =>
        s.getTracks().every((t) => t.readyState === "ended"),
      ),
    ),
  ).toBe(true);
  await info.attach("native-video-only-scope", {
    body: JSON.stringify({
      browser: browser.version(),
      scope:
        "NATIVE_CHROMIUM_FAKE_VIDEO_DEVICE_AND_NATIVE_SCREEN_CAPTURE_WITH_STUBBED_TRANSPORT",
      physicalHardware: "NOT_TESTED",
      observations,
    }),
    contentType: "application/json",
  });
});

test("native camera denial requests no microphone and publishes no media", async ({
  page,
  context,
}) => {
  const panel = await setup(page, context, "denied");
  await panel
    .getByRole("button", { name: "Start camera", exact: true })
    .click();
  await expect(panel).toContainText("Camera: DENIED").catch(async error => {
    console.log("Native observation", await page.evaluate(() => ({ constraints: window.noAudioCapture.constraints, errors: window.noAudioCapture.errors })));
    throw error;
  });
  expect(await microphonePermission(page)).toBe("denied");
  expect(await page.evaluate(() => window.noAudioCapture.constraints)).toEqual([
    { source: "camera", audio: false },
  ]);
  expect(await page.evaluate(() => window.noAudioCapture.published)).toEqual(
    [],
  );
  expect(await page.evaluate(() => window.noAudioCapture.streams)).toEqual([]);
});
