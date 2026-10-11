import { expect, test, type WebSocketRoute } from "@playwright/test";
import path from "node:path";
import { mkdir, writeFile } from "node:fs/promises";
import type { Room } from "livekit-client";
type Fixture = { session: string; attemptId: string };
declare global {
  interface Window {
    npSyntheticCapture: {
      streams: MediaStream[];
      intervals: number[];
      audio: AudioContext[];
      requests: string[];
    };
    npCaptureViewer?: {
      room: Room;
      grantId: string;
      video: HTMLVideoElement;
      sources: string[];
    };
  }
}
const students: Fixture[] = JSON.parse(process.env.NP_MEDIA_STUDENTS ?? "null");
const manual = process.env.NP_CAPTURE_MANUAL === "true";

test("student capture against real API/SFU: native observations or synthetic automation", async ({
  page,
  context,
}, info) => {
  const fixture = students[info.project.name.includes("mobile") ? 1 : 0];
  await context.addCookies([
    {
      name: "np_session",
      value: fixture.session,
      url: "http://127.0.0.1:4175",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
  if (!manual)
    await context.addInitScript(() => {
      const fixtures = {
        streams: [] as MediaStream[],
        intervals: [] as number[],
        audio: [] as AudioContext[],
        requests: [] as string[],
      };
      window.npSyntheticCapture = fixtures;
      function video(source: string) {
        fixtures.requests.push(source);
        const canvas = document.createElement("canvas");
        canvas.width = 320;
        canvas.height = 240;
        const ctx = canvas.getContext("2d")!;
        let frame = 0;
        const draw = () => {
          ctx.fillStyle = source === "screen" ? "#171717" : "#333333";
          ctx.fillRect(0, 0, 320, 240);
          ctx.fillStyle = "white";
          ctx.fillRect((frame++ * 5) % 290, 25, 30, 30);
        };
        draw();
        fixtures.intervals.push(window.setInterval(draw, 100));
        const stream = canvas.captureStream(10);
        fixtures.streams.push(stream);
        return stream;
      }
      navigator.mediaDevices.getUserMedia = async (constraints) => {
        if (constraints?.video) return video("camera");
        fixtures.requests.push("microphone");
        const audio = new AudioContext();
        const destination = audio.createMediaStreamDestination();
        const oscillator = audio.createOscillator();
        const gain = audio.createGain();
        gain.gain.value = 0;
        oscillator.connect(gain);
        gain.connect(destination);
        oscillator.start();
        fixtures.audio.push(audio);
        fixtures.streams.push(destination.stream);
        return destination.stream;
      };
      navigator.mediaDevices.getDisplayMedia = async () => video("screen");
      navigator.mediaDevices.enumerateDevices = async () => [];
    });
  const grantIds = new Set<string>();
  const urls: string[] = [];
  let firstSignal: WebSocketRoute | undefined;
  if (!manual)
    await page.routeWebSocket(
      (url) => /^\/api\/v1\/media\/grants\/[^/]+\/rtc$/.test(url.pathname),
      (socket) => {
        // Pass frames to/from the actual cookie gateway/SFU. Inject only one
        // connection loss; never fabricate signaling replies or permissions.
        urls.push(socket.url());
        firstSignal ??= socket;
        socket.connectToServer();
      },
    );
  page.on("websocket", (socket) => urls.push(socket.url()));
  page.on("response", async (response) => {
    if (
      response.request().method() === "POST" &&
      response.url().endsWith("/grants") &&
      response.ok()
    )
      grantIds.add((await response.json()).id);
  });
  await page.goto("/app/attempts");
  async function action(label: string, action: string) {
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          r.request().method() === "POST" &&
          r.url().endsWith(`/student-actions/${action}`),
      ),
      page.getByRole("button", { name: label, exact: true }).click(),
    ]);
    expect(response.ok(), `${action} returned ${response.status()}`).toBe(true);
  }
  await page
    .getByRole("button", { name: "Join / resume", exact: true })
    .click();
  await action("Begin check-in", "check_in");
  await page.getByRole("checkbox").check();
  await action("Acknowledge policy", "acknowledge");
  await action("Mark workflow ready", "ready");
  await action("Start attempt", "start");
  console.log(
    "Capture fixture: real attempt started; checking explicit controls.",
  );
  const panel = page.getByRole("region", { name: "Student media capture" });
  await expect(
    panel.getByRole("button", { name: "Start camera", exact: true }),
  ).toBeEnabled();
  if (manual) {
    console.log(
      `Native observation browser version: ${context.browser()?.version()}`,
    );
    console.log(
      "Human native permission session ready. No capture mocks. Follow capture-permissions runbook; Resume when finished. Completion does not accept the human matrix.",
    );
    await page.pause();
    const stop = panel.getByRole("button", {
      name: "Stop all capture",
      exact: true,
    });
    // Navigation/logout cases already unmount the capture controller. Do not
    // wait for a panel that the person intentionally removed during the matrix.
    if (!page.isClosed() && (await stop.isVisible())) {
      await stop.click();
      await expect(panel).toContainText("Connection: STOPPED");
    }
    return;
  }
  expect(await page.evaluate(() => window.npSyntheticCapture.requests)).toEqual(
    [],
  );
  await panel
    .getByRole("button", { name: "Start camera", exact: true })
    .click();
  await expect(panel).toContainText("Camera: PUBLISHING", { timeout: 30000 });
  console.log("Capture fixture: camera published.");
  await panel
    .getByRole("button", { name: "Start microphone", exact: true })
    .click();
  await expect(panel).toContainText("Microphone: PUBLISHING", {
    timeout: 12000,
  });
  await panel
    .getByRole("button", { name: "Mute microphone", exact: true })
    .click();
  await expect(panel).toContainText("Microphone: MUTED");
  await panel
    .getByRole("button", { name: "Share screen", exact: true })
    .click();
  await expect(panel).toContainText("Screen: PUBLISHING", { timeout: 12000 });
  console.log("Capture fixture: all requested sources published.");
  expect(firstSignal).toBeDefined();
  const beforeRecovery = grantIds.size;
  await firstSignal!.close({
    code: 1013,
    reason: "Synthetic signaling interruption",
  });
  await expect
    .poll(() => grantIds.size, { timeout: 12000 })
    .toBeGreaterThan(beforeRecovery);
  await expect(panel).toContainText("Connection: LIVE", { timeout: 12000 });
  await expect(panel).toContainText("Microphone: MUTED");
  console.log(
    "Capture fixture: temporary signaling loss recovered with a fresh grant.",
  );
  expect(
    await page.evaluate(() =>
      window.npSyntheticCapture.streams.every((stream) =>
        stream.getTracks().every((track) => track.readyState === "live"),
      ),
    ),
  ).toBe(true);
  const beforeRenewal = grantIds.size;
  const viewerContext = await context.browser()!.newContext();
  await viewerContext.addCookies([
    {
      name: "np_session",
      value: process.env.NP_MEDIA_STAFF_SESSION!,
      url: "http://127.0.0.1:4175",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
  const viewer = await viewerContext.newPage();
  await viewer.goto("http://127.0.0.1:4175/app/attempts");
  await viewer.evaluate(async (attemptId) => {
    const path = "/src/services/mediaTransport.ts";
    const sdk = (await import(
      path
    )) as typeof import("../../src/services/mediaTransport");
    const grant = await sdk.issueMediaGrant(attemptId, {
      command_id: crypto.randomUUID(),
      purpose: "invigilator",
    });
    const room = await sdk.connectMedia(grant);
    const video = document.createElement("video");
    video.autoplay = true;
    video.muted = true;
    video.style.cssText =
      "position:fixed;top:0;left:0;width:320px;height:240px;z-index:9999";
    document.body.appendChild(video);
    const sources: string[] = [];
    const receive = (track: import("livekit-client").RemoteTrack) => {
      sources.push(track.source);
      if (track.source === sdk.Track.Source.Camera) track.attach(video);
    };
    room.on(sdk.RoomEvent.TrackSubscribed, receive);
    for (const participant of room.remoteParticipants.values())
      for (const publication of participant.trackPublications.values())
        if (publication.track) receive(publication.track);
    window.npCaptureViewer = { room, video, grantId: grant.id, sources };
  }, fixture.attemptId);
  await expect
    .poll(() =>
      viewer.evaluate(
        () =>
          window.npCaptureViewer!.video.getVideoPlaybackQuality()
            .totalVideoFrames,
      ),
    )
    .toBeGreaterThan(0);
  await expect
    .poll(() => viewer.evaluate(() => window.npCaptureViewer!.sources))
    .toEqual(expect.arrayContaining(["camera", "microphone", "screen_share"]));
  const remoteMicrophoneMuted = () =>
    viewer.evaluate(
      () =>
        Array.from(window.npCaptureViewer!.room.remoteParticipants.values())
          .flatMap((participant) =>
            Array.from(participant.audioTrackPublications.values()),
          )
          .find((publication) => publication.source === "microphone")?.isMuted,
    );
  await expect.poll(remoteMicrophoneMuted).toBe(true);
  await expect
    .poll(() =>
      page
        .getByLabel("Local camera preview")
        .evaluate((element: HTMLVideoElement) => element.videoWidth),
    )
    .toBeGreaterThan(0);
  await expect
    .poll(() => grantIds.size, { timeout: 28000 })
    .toBeGreaterThan(beforeRenewal);
  await expect(panel).toContainText("Connection: LIVE");
  await expect(panel).toContainText("Microphone: MUTED");
  await expect.poll(remoteMicrophoneMuted).toBe(true);
  expect(
    await page.evaluate(
      () => window.npSyntheticCapture.streams[1].getAudioTracks()[0].enabled,
    ),
  ).toBe(false);
  expect(await page.evaluate(() => window.npSyntheticCapture.requests)).toEqual(
    ["camera", "microphone", "screen"],
  );
  expect(
    await page.locator("main").evaluate((e) => e.scrollWidth <= e.clientWidth),
  ).toBe(true);
  await panel.getByRole("heading").scrollIntoViewIfNeeded();
  await page.screenshot({
    animations: "disabled",
    path: path.resolve(
      `../../docs/visual-current/sprint-08-capture-${info.project.name.includes("mobile") ? "mobile" : "desktop"}.png`,
    ),
  });
  await panel
    .getByRole("button", { name: "Unmute microphone", exact: true })
    .scrollIntoViewIfNeeded();
  // Scrolling glass/backdrop layers can leave text pending in the compositor.
  // Observe the actual control styles and allow two paint frames before the
  // synthetic figure; this never runs in the human native-session branch.
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  const microphoneControls = await panel
    .getByRole("button")
    .evaluateAll((buttons) =>
      buttons
        .filter((button) => button.textContent?.includes("microphone"))
        .map((button) => {
          const style = getComputedStyle(button);
          return {
            label: button.textContent?.trim(),
            color: style.color,
            opacity: style.opacity,
            visibility: style.visibility,
            display: style.display,
          };
        }),
    );
  const diagnosticDirectory = path.resolve("../../artifacts/recovery");
  await mkdir(diagnosticDirectory, { recursive: true });
  await writeFile(
    path.join(
      diagnosticDirectory,
      `sprint08-microphone-render-${info.project.name}.json`,
    ),
    JSON.stringify(
      { scope: "SYNTHETIC_UI_RENDER_DIAGNOSTIC", microphoneControls },
      null,
      2,
    ) + "\n",
  );
  await page.screenshot({
    animations: "disabled",
    path: path.resolve(
      `../../docs/visual-current/sprint-08-capture-${info.project.name.includes("mobile") ? "mobile" : "desktop"}-microphone.png`,
    ),
  });
  await page.evaluate(() => {
    const screen = window.npSyntheticCapture.streams[2].getVideoTracks()[0];
    screen.stop();
    screen.dispatchEvent(new Event("ended"));
  });
  await expect(panel).toContainText("Screen: OFF");
  await expect(panel).toContainText("Camera: PUBLISHING");
  await panel
    .getByRole("button", { name: "Stop all capture", exact: true })
    .click();
  await expect(panel).toContainText("Connection: STOPPED");
  expect(
    await page.evaluate(() =>
      window.npSyntheticCapture.streams.every((s) =>
        s.getTracks().every((t) => t.readyState === "ended"),
      ),
    ),
  ).toBe(true);
  expect(
    urls.some((url) => /access_token=|cookie-authenticated|eyJ/.test(url)),
  ).toBe(false);
  expect(
    urls.some((url) => /\/api\/v1\/media\/grants\/[^/]+\/rtc/.test(url)),
  ).toBe(true);
  await panel
    .getByRole("button", { name: "Start camera", exact: true })
    .click();
  await expect(panel).toContainText("Camera: PUBLISHING");
  await page
    .getByRole("button", { name: "Submit attempt", exact: true })
    .click();
  await expect(panel).toContainText("Connection: STOPPED");
  expect(
    await page.evaluate(() =>
      window.npSyntheticCapture.streams.every((s) =>
        s.getTracks().every((t) => t.readyState === "ended"),
      ),
    ),
  ).toBe(true);
  await page.evaluate(async () => {
    window.npSyntheticCapture.intervals.forEach(clearInterval);
    await Promise.all(window.npSyntheticCapture.audio.map((a) => a.close()));
  });
  await expect
    .poll(() => viewer.evaluate(() => window.npCaptureViewer!.room.state), {
      timeout: 8000,
    })
    .toBe("disconnected");
  const terminalRelease = await viewer.evaluate(async () => {
    const { csrf_token } = await fetch("/api/v1/auth/csrf").then((r) =>
      r.json(),
    );
    return (
      await fetch(`/api/v1/media/grants/${window.npCaptureViewer!.grantId}`, {
        method: "DELETE",
        headers: { "X-CSRF-Token": csrf_token },
      })
    ).status;
  });
  expect(terminalRelease).toBe(409); // Terminal attempt no longer authorizes a media command.
  await viewerContext.close();
});
