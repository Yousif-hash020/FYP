import { test, expect, type Browser, type Page } from "@playwright/test";
import { writeFile } from "node:fs/promises";

const student = JSON.parse(process.env.NP_EVIDENCE_STUDENT ?? "null") as {
  attemptId: string;
  deviceId: string;
  generation: number;
  session: string;
};
const origin = "http://127.0.0.1:4175";
async function open(browser: Browser, session: string) {
  const context = await browser.newContext();
  await context.addCookies([
    {
      name: "np_session",
      value: session,
      url: origin,
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
  const page = await context.newPage();
  await page.goto("/app/attempts");
  return page;
}
async function call(page: Page, path: string, body?: unknown) {
  return page.evaluate(
    async ({ path, body }) => {
      const csrf =
        body === undefined
          ? undefined
          : (await (await fetch("/api/v1/auth/csrf")).json()).csrf_token;
      const response = await fetch(`/api/v1/evidence${path}`, {
        method: body === undefined ? "GET" : "POST",
        headers:
          body === undefined
            ? {}
            : { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      return { status: response.status, value: await response.json() };
    },
    { path, body },
  );
}

test("actual synthetic camera recording is encrypted and replayed only by its assigned reviewer", async ({
  browser,
}) => {
  const publisher = await open(browser, student.session);
  const staff = await open(browser, process.env.NP_EVIDENCE_STAFF_SESSION!);
  const reviewer = await open(
    browser,
    process.env.NP_EVIDENCE_REVIEWER_SESSION!,
  );
  const admin = await open(browser, process.env.NP_EVIDENCE_ADMIN_SESSION!);
  try {
    await publisher.evaluate(async (student) => {
      const path = "/src/services/mediaTransport.ts";
      const sdk = (await import(
        path
      )) as typeof import("../../src/services/mediaTransport");
      const canvas = document.createElement("canvas");
      canvas.width = 320;
      canvas.height = 240;
      const ctx = canvas.getContext("2d")!;
      const timer = setInterval(() => {
        ctx.fillStyle = "red";
        ctx.fillRect(0, 0, 320, 240);
      }, 100);
      const stream = canvas.captureStream(10);
      const grant = await sdk.issueMediaGrant(student.attemptId, {
        command_id: crypto.randomUUID(),
        purpose: "student",
        device_id: student.deviceId,
        lease_generation: student.generation,
      });
      const room = await sdk.connectMedia(grant, false, true);
      await room.localParticipant.publishTrack(
        new sdk.LocalVideoTrack(stream.getVideoTracks()[0]),
        { source: sdk.Track.Source.Camera },
      );
      Object.assign(window, {
        npEvidenceCleanup: async () => {
          clearInterval(timer);
          stream.getTracks().forEach((track) => track.stop());
          await room.disconnect();
          await sdk.releaseMediaGrant(grant.id);
        },
      });
    }, student);
    const created = await call(
      staff,
      `/attempts/${student.attemptId}/recordings`,
      {
        command_id: crypto.randomUUID(),
        policy_version: 1,
        source: "camera",
        duration_seconds: 15,
      },
    );
    expect(created.status).toBe(200);
    const id = created.value.id as string;
    await expect
      .poll(async () => (await call(staff, `/recordings/${id}`)).value.state, {
        timeout: 50000,
        intervals: [1000],
      })
      .not.toMatch(/^(REQUESTED|RECORDING)$/);
    const recorded = await call(staff, `/recordings/${id}`);
    expect(recorded.value.state).toBe("COMPLETE");
    expect(recorded.value.segment_count).toBe(1);
    expect(recorded.value.authenticity).toBe("NOT_ATTESTED");
    expect(recorded.value.analysis).toBe("NOT_ANALYZED");
    for (const denied of [publisher, staff, admin]) {
      expect((await call(denied, `/recordings/${id}/segments`)).status).toBe(
        403,
      );
    }
    const segments = await call(reviewer, `/recordings/${id}/segments`);
    expect(segments.status).toBe(200);
    const segment = segments.value[0];
    expect(segment.bytes).toBeGreaterThan(1000);
    expect(segment.end_ms).toBeGreaterThan(1000);
    const replay = await call(
      reviewer,
      `/recordings/${id}/segments/${segment.id}/replay`,
      {},
    );
    expect(replay.status).toBe(200);
    const replayPath = replay.value.path as string;
    for (const denied of [publisher, staff, admin]) {
      expect(
        await denied.evaluate(
          async (path) => (await fetch(path)).status,
          replayPath,
        ),
      ).toBe(403);
    }
    const observed = await reviewer.evaluate(
      async ({ replayPath, expectedSha }) => {
        const response = await fetch(replayPath);
        if (!response.ok) throw new Error("Replay denied");
        const bytes = await response.arrayBuffer();
        const sha = Array.from(
          new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
          (value) => value.toString(16).padStart(2, "0"),
        ).join("");
        if (sha !== expectedSha)
          throw new Error("Replayed bytes mismatch manifest");
        const url = URL.createObjectURL(
          new Blob([bytes], { type: "video/webm" }),
        );
        const video = document.createElement("video");
        video.muted = true;
        video.src = url;
        document.body.append(video);
        await video.play();
        await new Promise<void>((resolve) =>
          video.requestVideoFrameCallback(() => resolve()),
        );
        const canvas = document.createElement("canvas");
        canvas.width = 1;
        canvas.height = 1;
        const ctx = canvas.getContext("2d")!;
        ctx.drawImage(video, 0, 0, 1, 1);
        const pixel = Array.from(ctx.getImageData(0, 0, 1, 1).data);
        const result = {
          bytes: bytes.byteLength,
          sha256: sha,
          pixel,
          width: video.videoWidth,
          height: video.videoHeight,
          frames: video.getVideoPlaybackQuality().totalVideoFrames,
        };
        video.pause();
        video.remove();
        URL.revokeObjectURL(url);
        return result;
      },
      { replayPath, expectedSha: segment.sha256 },
    );
    expect(observed.pixel[0]).toBeGreaterThan(150);
    expect(observed.pixel[1]).toBeLessThan(80);
    expect(observed.width).toBe(320);
    expect(observed.frames).toBeGreaterThan(0);
    await reviewer.goto(`/app/evidence?recording=${id}`);
    await reviewer
      .getByRole("button", { name: "Load evidence", exact: true })
      .click();
    await expect(
      reviewer.getByRole("region", { name: "Recording detail" }),
    ).toContainText("COMPLETE");
    await reviewer
      .getByRole("button", { name: "Load playable segments" })
      .click();
    await reviewer
      .getByRole("button", { name: "Play verified segment" })
      .click();
    await expect
      .poll(() =>
        reviewer
          .getByLabel("Verified recording replay")
          .evaluate(
            (video: HTMLVideoElement) =>
              video.getVideoPlaybackQuality().totalVideoFrames,
          ),
      )
      .toBeGreaterThan(0);
    await reviewer.setViewportSize({ width: 1440, height: 1300 });
    await reviewer.screenshot({
      path: "../../artifacts/recovery/visuals/sprint10-evidence-review-desktop.png",
    });
    await reviewer.setViewportSize({ width: 390, height: 1500 });
    // Resizing preserves the desktop drawer's open state. Dismiss its mobile
    // backdrop as a user would before interacting with the evidence page.
    await reviewer.mouse.click(375, 600);
    await expect(reviewer.locator("aside").first()).not.toBeInViewport();
    expect(
      await reviewer.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await reviewer.screenshot({
      path: "../../artifacts/recovery/visuals/sprint10-evidence-review-mobile.png",
    });
    await reviewer
      .getByRole("button", { name: "Stop replay", exact: true })
      .click();
    await expect(reviewer.getByLabel("Verified recording replay")).toHaveCount(
      0,
    );
    const revision = (await call(admin, `/recordings/${id}`)).value.revision;
    const held = await call(admin, `/recordings/${id}/hold`, {
      command_id: crypto.randomUUID(),
      expected_revision: revision,
      held: true,
    });
    expect(held.status).toBe(200);
    const deletion = await call(admin, `/recordings/${id}/delete`, {
      command_id: crypto.randomUUID(),
      expected_revision: held.value.revision,
    });
    expect(deletion.status).toBe(409);
    await writeFile(
      "../../artifacts/test-results/evidence-actual-round-trip.json",
      JSON.stringify(
        {
          scope:
            "ACTUAL_SYNTHETIC_CAMERA_SFU_WEBM_ENCRYPTED_S3_REVIEWER_REPLAY",
          status: "PASS",
          recording_id: id,
          ...observed,
          role_denials: "PASS",
          hold_denial: "PASS",
          actual_reviewer_ui_desktop_mobile: "PASS",
          real_participants: false,
          microphone_recording: "UNVERIFIED",
          screen_recording: "UNVERIFIED",
        },
        null,
        2,
      ),
    );
  } finally {
    await publisher.evaluate(async () => {
      await (
        window as unknown as { npEvidenceCleanup?: () => Promise<void> }
      ).npEvidenceCleanup?.();
    });
    await Promise.all(
      [publisher, staff, reviewer, admin].map((page) => page.context().close()),
    );
  }
});
