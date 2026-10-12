import {
  expect,
  test,
  type BrowserContext,
  type Page,
  type WebSocketRoute,
} from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execute = promisify(execFile);

type Fixture = { session: string; attemptId: string; examId: string };
const fixtures: Record<string, Fixture> = JSON.parse(
  process.env.NP_NATIVE_FIXTURES ?? "null",
);
const origin = "http://127.0.0.1:4175";
declare global {
  interface Window {
    npNativeCapture: {
      streams: MediaStream[];
      requests: string[];
      errors: string[];
      connectionErrors: string[];
      peers: RTCPeerConnection[];
    };
  }
}
let completed: string[] = [];
let lastMutationAt = 0;
let lastActorSession = "";
let httpErrors: { status: number; code: string; path: string }[] = [];
let nativePermissionUi: { status: string; scope: string; label: string }[] = [];
const grantState = new WeakMap<
  Page,
  { active: Set<string>; released: Set<string> }
>();
async function check(id: string, action: () => Promise<void>) {
  await test.step(id, action);
  completed.push(id);
}
test.beforeEach(() => {
  completed = [];
  httpErrors = [];
  nativePermissionUi = [];
});
test.afterEach(async ({ page, browser }, info) => {
  const directory = path.resolve(
    "../../artifacts/test-results/capture-native-auto-cases",
  );
  await mkdir(directory, { recursive: true });
  const metadata = page.isClosed()
    ? null
    : await page
        .evaluate(() => {
          const state = window.npNativeCapture;
          return state
            ? {
                requests: state.requests,
                errors: state.errors,
                connectionErrors: state.connectionErrors,
                peers: state.peers.map((peer) => ({
                  connectionState: peer.connectionState,
                  iceConnectionState: peer.iceConnectionState,
                  signalingState: peer.signalingState,
                })),
                tracks: state.streams
                  .flatMap((s) => s.getTracks())
                  .map((t) => ({
                    kind: t.kind,
                    readyState: t.readyState,
                    enabled: t.enabled,
                  })),
              }
            : null;
        })
        .catch(() => null);
  await writeFile(
    path.join(directory, info.title.replace(/[^a-z0-9-]/gi, "_") + ".json"),
    JSON.stringify(
      {
        status: info.status,
        runId: process.env.NP_NATIVE_RUN_ID,
        sourceCommit: process.env.NP_NATIVE_SOURCE_COMMIT,
        expectedStatus: info.expectedStatus,
        completedCases: completed,
        browserVersion: browser.version(),
        scope:
          "AUTOMATED_CHROMIUM_NATIVE_APIS_CONTROLLED_DEVICES_REAL_API_POSTGRESQL_SFU",
        physicalHardwareAndOsIndicators: "NOT_ATTESTED_BY_AUTOMATION",
        screenshotsVideoTrace: "OFF",
        metadata,
        httpErrors,
        nativePermissionUi,
      },
      null,
      2,
    ) + "\n",
  );
});

async function setup(page: Page, context: BrowserContext, name: string) {
  const fixture = fixtures[name];
  const state = { active: new Set<string>(), released: new Set<string>() };
  grantState.set(page, state);
  page.on("console", (message) => {
    for (const category of [
      "could not establish pc connection",
      "could not establish PC connection",
      "could not establish signal connection",
      "signal connection timed out while waiting for the first message",
      "Signal connection aborted",
      "failed to publish track, insufficient permissions",
    ]) {
      if (message.text().includes(category))
        console.log("Native SDK category: " + category);
    }
  });
  if (lastActorSession === fixture.session && lastMutationAt) {
    const wait = Math.max(0, 61000 - (Date.now() - lastMutationAt));
    if (wait) {
      console.log(
        `Pacing ${name} for the unchanged API mutation budget: ${Math.ceil(wait / 1000)}s`,
      );
      await new Promise((resolve) => setTimeout(resolve, wait));
    }
  }
  page.on("request", (request) => {
    if (["POST", "PUT", "PATCH", "DELETE"].includes(request.method())) {
      lastMutationAt = Date.now();
      lastActorSession = fixture.session;
    }
  });
  page.on("response", async (response) => {
    const pathname = new URL(response.url()).pathname;
    if (
      response.ok() &&
      response.request().method() === "POST" &&
      pathname.endsWith("/grants")
    ) {
      const grant = await response.json().catch(() => null);
      if (grant?.status === "ISSUED" && !state.released.has(grant.id))
        state.active.add(grant.id);
    }
    if (
      response.ok() &&
      response.request().method() === "DELETE" &&
      /\/media\/grants\/[0-9a-f-]+$/.test(pathname)
    ) {
      const id = pathname.split("/").at(-1)!;
      state.released.add(id);
      state.active.delete(id);
    }
    if (response.status() >= 400 && response.url().includes("/api/")) {
      const body = await response.json().catch(() => ({}));
      const detail = {
        status: response.status(),
        code: String(body.code ?? "UNKNOWN"),
        path: new URL(response.url()).pathname.replace(
          /[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/gi,
          "{id}",
        ),
      };
      httpErrors.push(detail);
      console.log("Native API error: " + JSON.stringify(detail));
    }
  });
  page.on("requestfailed", (request) => {
    if (request.url().includes("/api/")) {
      console.log(
        "Native request failed: " +
          JSON.stringify({
            method: request.method(),
            path: new URL(request.url()).pathname.replace(
              /[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/gi,
              "{id}",
            ),
            failure: request.failure()?.errorText,
          }),
      );
    }
  });
  await context.addCookies([
    {
      name: "np_session",
      value: fixture.session,
      url: origin,
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
  await context.addInitScript(() => {
    const state = {
      streams: [] as MediaStream[],
      requests: [] as string[],
      errors: [] as string[],
      connectionErrors: [] as string[],
      peers: [] as RTCPeerConnection[],
    };
    window.npNativeCapture = state;
    window.RTCPeerConnection = new Proxy(window.RTCPeerConnection, {
      construct(target, args, newTarget) {
        const peer = Reflect.construct(
          target,
          args,
          newTarget,
        ) as RTCPeerConnection;
        state.peers.push(peer);
        return peer;
      },
    });
    const devices = navigator.mediaDevices;
    // Observation only: delegate unchanged constraints to Chromium's actual APIs.
    // No fabricated streams, results, tracks, permission errors or device lists.
    const gum = devices.getUserMedia.bind(devices);
    const display = devices.getDisplayMedia.bind(devices);
    async function observe(
      source: string,
      acquire: () => Promise<MediaStream>,
    ) {
      state.requests.push(source);
      try {
        const stream = await acquire();
        state.streams.push(stream);
        return stream;
      } catch (error) {
        state.errors.push((error as DOMException).name);
        throw error;
      }
    }
    devices.getUserMedia = (constraints) =>
      observe(constraints?.video ? "camera" : "microphone", () =>
        gum(constraints),
      );
    devices.getDisplayMedia = (constraints) =>
      observe("screen", () => display(constraints));
  });
  await page.goto("/app/attempts");
  const title = `NeuroProctor QA ${process.env.NP_NATIVE_RUN_ID} ${name}`;
  await page.evaluate((value) => {
    document.title = value;
  }, title);
  await page.evaluate(async () => {
    const modulePath = "/src/services/mediaTransport.ts";
    await import(/* @vite-ignore */ modulePath);
    const source = await fetch(modulePath).then((response) => response.text());
    const clientPath = source.match(
      /from\s+["']([^"']*livekit-client[^"']*)["']/,
    )?.[1];
    if (!clientPath)
      throw new Error("Pinned SDK observation module is unavailable");
    const sdk = await import(/* @vite-ignore */ clientPath);
    const connect = sdk.Room.prototype.connect;
    sdk.Room.prototype.connect = async function (
      this: unknown,
      ...args: unknown[]
    ) {
      try {
        return await connect.apply(this, args);
      } catch (error) {
        const message = error instanceof Error ? error.message : "";
        const category =
          [
            "could not establish pc connection",
            "could not establish PC connection",
            "could not establish signal connection",
            "signal connection timed out while waiting for the first message",
            "Signal connection aborted",
          ].find((value) => message.includes(value)) ??
          "OTHER_CONNECTION_ERROR";
        window.npNativeCapture.connectionErrors.push(category);
        console.log("Native connection category: " + category);
        throw error;
      }
    };
  });
  if (name === "deadline") {
    const status = await page.evaluate(
      async () =>
        (await fetch("/api/__test/native-deadline", { method: "POST" })).status,
    );
    expect(status).toBe(200);
  }
  await page.getByRole("button").filter({ hasText: fixture.attemptId }).click();
  async function command(label: string, action: string) {
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          r.request().method() === "POST" &&
          r.url().endsWith(`/student-actions/${action}`),
      ),
      page.getByRole("button", { name: label, exact: true }).click(),
    ]);
    expect(response.ok(), `${action}: ${response.status()}`).toBe(true);
    const workflow = await response.json();
    console.log(
      "Native workflow: " +
        JSON.stringify({
          action,
          state: workflow.state,
          effectiveState: workflow.effective_state,
          acknowledgementCurrent: workflow.acknowledgement_current,
          path: workflow.path,
        }),
    );
  }
  await command("Begin check-in", "check_in");
  await page.getByRole("checkbox").check();
  await command("Acknowledge policy", "acknowledge");
  await command("Mark workflow ready", "ready");
  await command("Start attempt", "start");
  const panel = page.getByRole("region", { name: "Student media capture" });
  await expect(
    panel.getByRole("button", { name: "Start camera", exact: true }),
  ).toBeEnabled();
  expect(await page.evaluate(() => window.npNativeCapture.requests)).toEqual(
    [],
  );
  const client = await context.newCDPSession(page);
  const { targetInfo } = await client.send("Target.getTargetInfo");
  return {
    panel,
    nativeAllow: async () => {
      expect(
        process.platform,
        "Native prompt adapter is scoped to Windows",
      ).toBe("win32");
      const { stdout } = await execute(
        path.join(
          process.env.SystemRoot ?? "C:\\Windows",
          "System32/WindowsPowerShell/v1.0/powershell.exe",
        ),
        [
          "-NoProfile",
          "-ExecutionPolicy",
          "Bypass",
          "-File",
          path.resolve(
            "tests/capture-native-integration/native-permission-ui.ps1",
          ),
          "-ExpectedWindowTitle",
          title,
        ],
        { timeout: 25000, windowsHide: true },
      );
      const outcome = JSON.parse(stdout.trim());
      expect(outcome.status).toBe("INVOKED_NATIVE_ALLOW");
      expect(outcome.scope).toBe("EXACT_DISPOSABLE_CHROMIUM_WINDOW");
      nativePermissionUi.push(outcome);
      console.log("Native permission UI: " + JSON.stringify(outcome));
    },
    permission: (
      name: "camera" | "microphone",
      setting: "granted" | "denied" | "prompt",
    ) =>
      client.send("Browser.setPermission", {
        permission: { name },
        setting,
        origin,
        browserContextId: targetInfo.browserContextId,
      }),
    command,
  };
}
async function allEnded(page: Page) {
  await expect
    .poll(() =>
      page.evaluate(() =>
        window.npNativeCapture.streams.every((s) =>
          s.getTracks().every((t) => t.readyState === "ended"),
        ),
      ),
    )
    .toBe(true);
}
async function start(page: Page, label: "camera" | "microphone") {
  await page
    .getByRole("button", { name: `Start ${label}`, exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Student media capture" }),
  ).toContainText(
    `${label === "camera" ? "Camera" : "Microphone"}: PUBLISHING`,
    { timeout: 30000 },
  );
}
async function stop(
  page: Page,
  label: "camera" | "microphone",
  pendingPermission = false,
) {
  const panel = page.getByRole("region", { name: "Student media capture" });
  const content = await panel.innerText();
  const remaining = ["Camera", "Microphone", "Screen"].filter(
    (source) =>
      source.toLowerCase() !== label &&
      ["PUBLISHING", "MUTED", "PREVIEW"].some((status) =>
        content.includes(`${source}: ${status}`),
      ),
  );
  const button = page.getByRole("button", {
    name: `Stop ${label}`,
    exact: true,
  });
  // Invoke the actual Stop handler without clicking outside Chromium's native
  // permission bubble, which can dismiss the request before the late-grant check.
  if (pendingPermission) await button.dispatchEvent("click");
  else await button.click();
  if (remaining.length === 0) {
    await expect
      .poll(() => grantState.get(page)!.active.size, { timeout: 15000 })
      .toBe(0);
  }
}
async function staleDevice(page: Page, label: string, value: string) {
  const selector = page.getByLabel(label, { exact: true });
  // A stale/disconnected selection is an exact device ID with no native device.
  await selector.evaluate(
    (e: HTMLSelectElement, id) =>
      e.add(new Option("Disconnected fixture device", id)),
    value,
  );
  await selector.selectOption(value);
}

test("deadline", async ({ page, context }) => {
  const { panel, permission } = await setup(page, context, "deadline");
  await permission("camera", "granted");
  await start(page, "camera");
  await check("L05", async () => {
    await expect(panel).toContainText("Connection: STOPPED", {
      timeout: 140000,
    });
    await allEnded(page);
    await expect(
      panel.getByRole("button", { name: "Start camera", exact: true }),
    ).toBeDisabled();
  });
});

test("permissions", async ({ page, context }) => {
  const { panel, permission, nativeAllow } = await setup(
    page,
    context,
    "permissions",
  );
  await check("C03", async () => {
    await page
      .getByRole("button", { name: "Start camera", exact: true })
      .click();
    await expect(panel).toContainText("Camera: REQUESTING");
    await stop(page, "camera", true);
    await nativeAllow();
    await expect
      .poll(() => page.evaluate(() => window.npNativeCapture.streams.length))
      .toBe(1);
    await allEnded(page);
    await expect(panel).toContainText("Camera: OFF");
  });
  await check("C01", async () => {
    await permission("camera", "granted");
    await start(page, "camera");
    await expect
      .poll(() =>
        page
          .getByLabel("Local camera preview")
          .evaluate((e: HTMLVideoElement) => e.videoWidth),
      )
      .toBeGreaterThan(0);
  });
  await check("M02", async () => {
    await page
      .getByRole("button", { name: "Start microphone", exact: true })
      .click();
    await expect(panel).toContainText("Microphone: REQUESTING");
    await stop(page, "microphone", true);
    const before = await page.evaluate(
      () => window.npNativeCapture.streams.length,
    );
    await nativeAllow();
    await expect
      .poll(() => page.evaluate(() => window.npNativeCapture.streams.length))
      .toBe(before + 1);
    expect(
      await page.evaluate(() =>
        window.npNativeCapture.streams
          .at(-1)!
          .getTracks()
          .every((t) => t.readyState === "ended"),
      ),
    ).toBe(true);
    await permission("microphone", "denied");
    await page
      .getByRole("button", { name: "Start microphone", exact: true })
      .click();
    await expect(panel).toContainText("Microphone: DENIED");
    await expect(panel).toContainText("Camera: PUBLISHING");
  });
  await check("M01", async () => {
    await permission("microphone", "granted");
    await start(page, "microphone");
    await expect(
      page.getByLabel("Local microphone level", { exact: true }),
    ).toBeVisible();
    await stop(page, "microphone");
  });
  await check("C05", async () => {
    await page
      .getByRole("button", { name: "Refresh device list", exact: true })
      .click();
    const values = await page
      .getByLabel("Camera device", { exact: true })
      .locator("option")
      .evaluateAll((es) =>
        es.map((e) => (e as HTMLOptionElement).value).filter(Boolean),
      );
    expect(values.length).toBeGreaterThanOrEqual(2);
    await stop(page, "camera");
    for (const device of values.slice(0, 2)) {
      await page
        .getByLabel("Camera device", { exact: true })
        .selectOption(device);
      await start(page, "camera");
      expect(
        await page.evaluate(
          () =>
            window.npNativeCapture.streams
              .at(-1)!
              .getVideoTracks()[0]
              .getSettings().deviceId,
        ),
      ).toBe(device);
      await stop(page, "camera");
      await allEnded(page);
    }
  });
  await check("C06", async () => {
    await staleDevice(page, "Camera device", "np-disconnected-camera");
    await page
      .getByRole("button", { name: "Start camera", exact: true })
      .click();
    await expect(panel).toContainText("Camera: UNAVAILABLE");
    await allEnded(page);
    await page.getByLabel("Camera device", { exact: true }).selectOption("");
  });
  await check("C04", async () => {
    await start(page, "camera");
    await permission("camera", "denied");
    await stop(page, "camera");
    await allEnded(page);
    await page
      .getByRole("button", { name: "Start camera", exact: true })
      .click();
    await expect(panel).toContainText("Camera: DENIED");
    await permission("camera", "granted");
    await start(page, "camera");
  });
  await check("M04", async () => {
    await start(page, "microphone");
    const values = await page
      .getByLabel("Microphone device", { exact: true })
      .locator("option")
      .evaluateAll((es) =>
        es
          .map((e) => (e as HTMLOptionElement).value)
          .filter((v) => v && v !== "default"),
      );
    expect(values.length).toBeGreaterThanOrEqual(2);
    await stop(page, "microphone");
    for (const device of values.slice(0, 2)) {
      await page
        .getByLabel("Microphone device", { exact: true })
        .selectOption(device);
      await start(page, "microphone");
      expect(
        await page.evaluate(
          () =>
            window.npNativeCapture.streams
              .at(-1)!
              .getAudioTracks()[0]
              .getSettings().deviceId,
        ),
      ).toBe(device);
      await stop(page, "microphone");
    }
    await staleDevice(page, "Microphone device", "np-disconnected-microphone");
    await page
      .getByRole("button", { name: "Start microphone", exact: true })
      .click();
    await expect(panel).toContainText("Microphone: UNAVAILABLE");
    await page
      .getByLabel("Microphone device", { exact: true })
      .selectOption("");
    await start(page, "microphone");
    await permission("microphone", "denied");
    await stop(page, "microphone");
    await page
      .getByRole("button", { name: "Start microphone", exact: true })
      .click();
    await expect(panel).toContainText("Microphone: DENIED");
    await expect(panel).toContainText("Camera: PUBLISHING");
  });
  await check("C02", async () => {
    await stop(page, "camera");
    const before = await page.evaluate(
      () => window.npNativeCapture.streams.length,
    );
    await permission("camera", "denied");
    await page
      .getByRole("button", { name: "Start camera", exact: true })
      .click();
    await expect(panel).toContainText("Camera: DENIED");
    expect(
      await page.evaluate(() => window.npNativeCapture.streams.length),
    ).toBe(before);
    await allEnded(page);
    await permission("camera", "granted");
  });
  await panel
    .getByRole("button", { name: "Stop all capture", exact: true })
    .click();
  await allEnded(page);
});

test("screen", async ({ page, context }) => {
  const { panel, permission } = await setup(page, context, "screen");
  await permission("camera", "granted");
  await permission("microphone", "granted");
  await start(page, "camera");
  await start(page, "microphone");
  const card = await context.newPage();
  await card.setContent(
    "<title>NeuroProctor Automated Test Card</title><h1>Synthetic test card only</h1>",
  );
  await page.bringToFront();
  await check("S02", async () => {
    await panel
      .getByRole("button", { name: "Share screen", exact: true })
      .click();
    await expect(panel).toContainText("Screen: PUBLISHING", { timeout: 30000 });
    expect(
      await page.evaluate(
        () => window.npNativeCapture.streams.at(-1)!.getAudioTracks().length,
      ),
    ).toBe(0);
    expect(
      await page.evaluate(
        () =>
          window.npNativeCapture.streams
            .at(-1)!
            .getVideoTracks()[0]
            .getSettings().displaySurface,
      ),
    ).toBe("browser");
  });
  await check("S03", async () => {
    // Closing only the captured synthetic tab causes Chromium's native ended
    // event. No programmatic track.stop/event fabrication; UI Stop sharing is
    // separately covered by the user's earlier recorded S03 observation.
    await card.close();
    await expect(panel).toContainText("Screen: OFF");
    await expect(panel).toContainText("Camera: PUBLISHING");
    await expect(panel).toContainText("Microphone: PUBLISHING");
    expect(
      await page.evaluate(
        () =>
          window.npNativeCapture.requests.filter((x) => x === "screen").length,
      ),
    ).toBe(1);
  });
  await check("L01", async () => {
    await stop(page, "camera");
    await expect(panel).toContainText("Microphone: PUBLISHING");
    await panel
      .getByRole("button", { name: "Stop all capture", exact: true })
      .click();
    await expect(panel).toContainText("Connection: STOPPED");
    await allEnded(page);
  });
});

test.describe("native picker rejection", () => {
  test("screen-cancel", async ({ page, context }) => {
    const { panel, permission } = await setup(page, context, "screen-cancel");
    await permission("camera", "granted");
    await start(page, "camera");
    await check("S01", async () => {
      const before = await page.evaluate(
        () => window.npNativeCapture.streams.length,
      );
      await panel
        .getByRole("button", { name: "Share screen", exact: true })
        .click();
      await expect(panel).toContainText("Screen: DENIED");
      await expect(panel).toContainText("Camera: PUBLISHING");
      expect(
        await page.evaluate(() => window.npNativeCapture.streams.length),
      ).toBe(before);
      expect(
        await page.evaluate(() => window.npNativeCapture.errors),
      ).toContain("NotAllowedError");
    });
    await panel
      .getByRole("button", { name: "Stop all capture", exact: true })
      .click();
    await allEnded(page);
  });
});

test("recovery", async ({ page, context }) => {
  const { panel, permission } = await setup(page, context, "recovery");
  await permission("camera", "granted");
  await permission("microphone", "granted");
  const grants = new Set<string>();
  let suppressedGrant: string | undefined;
  let suppressedCommand: string | undefined;
  let sameCommandRetry = false;
  await page.route(
    (url) => /\/api\/v1\/media\/attempts\/[^/]+\/grants$/.test(url.pathname),
    async (route) => {
      if (route.request().method() !== "POST") return route.continue();
      const body = route.request().postDataJSON();
      if (!suppressedGrant) {
        // Commit the actual server request, then lose only its response. No
        // invented grant or API payload is returned to the application.
        const response = await route.fetch({ timeout: 10000, maxRetries: 0 });
        expect(response.ok()).toBe(true);
        const issued = await response.json();
        suppressedGrant = issued.id;
        suppressedCommand = body.command_id;
        return route.abort("connectionreset");
      }
      if (body.command_id === suppressedCommand) sameCommandRetry = true;
      await route.continue();
    },
  );
  let signal: WebSocketRoute | undefined;
  let fail = false;
  let faults = 0;
  page.on("response", async (r) => {
    if (
      r.request().method() === "POST" &&
      r.url().endsWith("/grants") &&
      r.ok()
    )
      grants.add((await r.json()).id);
  });
  await page.routeWebSocket(
    (url) => /^\/api\/v1\/media\/grants\/[^/]+\/rtc$/.test(url.pathname),
    (socket) => {
      socket.connectToServer();
      signal = socket;
      if (fail) {
        faults++;
        void socket.close({
          code: 1013,
          reason: "Controlled sustained transport failure",
        });
      }
    },
  );
  await start(page, "camera");
  expect(sameCommandRetry).toBe(true);
  expect(grants.has(suppressedGrant!)).toBe(true);
  await start(page, "microphone");
  await check("M03", async () => {
    await page
      .getByRole("button", { name: "Mute microphone", exact: true })
      .click();
    await expect(panel).toContainText("Microphone: MUTED");
    expect(
      await page.evaluate(
        () =>
          window.npNativeCapture.streams
            .find((s) => s.getAudioTracks().length)!
            .getAudioTracks()[0].enabled,
      ),
    ).toBe(false);
  });
  await check("L04", async () => {
    const before = grants.size;
    await expect
      .poll(() => grants.size, { timeout: 30000 })
      .toBeGreaterThan(before);
    await expect(panel).toContainText("Connection: LIVE");
    await expect(panel).toContainText("Microphone: MUTED");
    expect(await page.evaluate(() => window.npNativeCapture.requests)).toEqual([
      "camera",
      "microphone",
    ]);
    expect(
      await page.evaluate(
        () =>
          window.npNativeCapture.streams
            .find((s) => s.getAudioTracks().length)!
            .getAudioTracks()[0].enabled,
      ),
    ).toBe(false);
    await page
      .getByRole("button", { name: "Unmute microphone", exact: true })
      .click();
  });
  await check("L03", async () => {
    const before = grants.size;
    expect(signal).toBeDefined();
    await signal!.close({
      code: 1013,
      reason: "Controlled temporary transport failure",
    });
    await expect
      .poll(() => grants.size, { timeout: 15000 })
      .toBeGreaterThan(before);
    await expect(panel).toContainText("Connection: LIVE", { timeout: 15000 });
    expect(await page.evaluate(() => window.npNativeCapture.requests)).toEqual([
      "camera",
      "microphone",
    ]);
    fail = true;
    const beforeSustained = grants.size;
    await signal!.close({
      code: 1013,
      reason: "Controlled sustained transport failure",
    });
    await expect(panel).toContainText("Connection: STOPPED", {
      timeout: 45000,
    });
    await allEnded(page);
    expect(faults).toBeGreaterThan(0);
    // The controller bounds issued grants. The SDK may attempt another socket
    // on the same grant; count server grants rather than those lower-level calls.
    expect(grants.size - beforeSustained).toBeGreaterThan(0);
    expect(grants.size - beforeSustained).toBeLessThanOrEqual(3);
    expect(await page.evaluate(() => window.npNativeCapture.requests)).toEqual([
      "camera",
      "microphone",
    ]);
  });
});

test("navigation", async ({ page, context }) => {
  const { permission } = await setup(page, context, "navigation");
  await permission("camera", "granted");
  await permission("microphone", "granted");
  await start(page, "camera");
  await start(page, "microphone");
  await check("L02", async () => {
    await page.getByRole("link", { name: "Dashboard", exact: true }).click();
    await allEnded(page);
    await page.getByRole("link", { name: "Attempts", exact: true }).click();
    await page
      .getByRole("button")
      .filter({ hasText: fixtures.navigation.attemptId })
      .click();
    const panel = page.getByRole("region", { name: "Student media capture" });
    await expect(panel).toContainText("Camera: OFF");
    await expect(panel).toContainText("Microphone: OFF");
    expect(await page.evaluate(() => window.npNativeCapture.requests)).toEqual([
      "camera",
      "microphone",
    ]);
  });
});

test("submit", async ({ page, context }) => {
  const { panel, permission, command } = await setup(page, context, "submit");
  let validGrantBody: Record<string, unknown> | undefined;
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/grants"))
      validGrantBody = request.postDataJSON() as Record<string, unknown>;
  });
  await permission("camera", "granted");
  await permission("microphone", "granted");
  await start(page, "camera");
  await start(page, "microphone");
  await check("L06-submit", async () => {
    await command("Submit attempt", "submit");
    await allEnded(page);
    await expect(
      panel.getByRole("button", { name: "Start camera", exact: true }),
    ).toBeDisabled();
    expect(validGrantBody).toBeDefined();
    const status = await page.evaluate(
      async ({ id, body }) => {
        const { csrf_token } = await fetch("/api/v1/auth/csrf").then((r) =>
          r.json(),
        );
        return (
          await fetch(`/api/v1/media/attempts/${id}/grants`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": csrf_token,
            },
            body: JSON.stringify({ ...body, command_id: crypto.randomUUID() }),
          })
        ).status;
      },
      { id: fixtures.submit.attemptId, body: validGrantBody! },
    );
    expect(status).toBe(409);
  });
});

test("logout", async ({ page, context }) => {
  const { permission } = await setup(page, context, "logout");
  await permission("camera", "granted");
  await permission("microphone", "granted");
  await start(page, "camera");
  await start(page, "microphone");
  await check("L06-logout", async () => {
    await page.getByRole("button", { name: "Logout", exact: true }).click();
    await expect(page).toHaveURL(/\/login$/);
    await allEnded(page);
    expect(
      (await context.cookies(origin)).some((c) => c.name === "np_session"),
    ).toBe(false);
  });
});
