import { test, expect, type Browser, type Page } from "@playwright/test";
import { writeFile } from "node:fs/promises";
import type { Room } from "livekit-client";
import type { MediaGrant } from "../../src/services/mediaTransport";

type Student = {
  attemptId: string;
  deviceId: string;
  generation: number;
  session: string;
};
const students: Student[] = JSON.parse(process.env.NP_MEDIA_STUDENTS ?? "null");
const origin = "http://127.0.0.1:4175";
declare global {
  interface Window {
    npMonitorPublisher?: {
      room?: Room;
      grant?: MediaGrant;
      stream: MediaStream;
      screenTrack?: MediaStreamTrack;
      timer?: number;
      animation: number;
      stopping: boolean;
    };
  }
}

async function open(browser: Browser, session: string, urls: string[]) {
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
  page.on("websocket", (ws) => urls.push(ws.url()));
  await page.goto("/app/live-monitoring");
  await page.evaluate(async () => {
    const path = "/src/services/mediaTransport.ts";
    await import(path);
  });
  return page;
}

async function publish(page: Page, student: Student, color: string) {
  await page.evaluate(
    async ({ student, color }) => {
      const path = "/src/services/mediaTransport.ts";
      const sdk = (await import(
        path
      )) as typeof import("../../src/services/mediaTransport");
      const canvas = document.createElement("canvas");
      canvas.width = 320;
      canvas.height = 240;
      const ctx = canvas.getContext("2d")!;
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, 320, 240);
      const stream = canvas.captureStream(10);
      const active = (window.npMonitorPublisher = {
        stream,
        stopping: false,
        animation: window.setInterval(() => {
          ctx.fillStyle = color;
          ctx.fillRect(0, 0, 320, 240);
        }, 100),
      } as NonNullable<Window["npMonitorPublisher"]>);
      const rotate = async () => {
        if (active.stopping) return;
        await active.room?.disconnect(false);
        active.screenTrack?.stop();
        if (active.grant) await sdk.releaseMediaGrant(active.grant.id);
        const grant = await sdk.issueMediaGrant(student.attemptId, {
          command_id: crypto.randomUUID(),
          purpose: "student",
          device_id: student.deviceId,
          lease_generation: student.generation,
        });
        if (active.stopping) {
          await sdk.releaseMediaGrant(grant.id);
          return;
        }
        active.grant = grant;
        const room = await sdk.connectMedia(grant, false, true);
        active.room = room;
        if (active.stopping) {
          await room.disconnect(false);
          await sdk.releaseMediaGrant(grant.id);
          return;
        }
        await room.localParticipant.publishTrack(
          new sdk.LocalVideoTrack(stream.getVideoTracks()[0]),
          { source: sdk.Track.Source.Camera },
        );
        active.screenTrack = stream.getVideoTracks()[0].clone();
        await room.localParticipant.publishTrack(
          new sdk.LocalVideoTrack(active.screenTrack),
          { source: sdk.Track.Source.ScreenShare },
        );
        active.timer = window.setTimeout(() => {
          void rotate();
        }, 18000);
      };
      await rotate();
    },
    { student, color },
  );
}

async function cleanup(page: Page) {
  await page.evaluate(async () => {
    const active = window.npMonitorPublisher;
    if (!active) return;
    active.stopping = true;
    clearTimeout(active.timer);
    clearInterval(active.animation);
    active.stream.getTracks().forEach((track) => track.stop());
    active.screenTrack?.stop();
    await active.room?.disconnect();
    if (active.grant) {
      const path = "/src/services/mediaTransport.ts";
      const sdk = (await import(
        path
      )) as typeof import("../../src/services/mediaTransport");
      await sdk.releaseMediaGrant(active.grant.id);
    }
  });
}

test("assigned grid receives isolated camera/screen feeds and loses revoked access", async ({
  browser,
}) => {
  expect(students).toHaveLength(2);
  const urls: string[] = [];
  const publishers: Page[] = [];
  let viewer: Page | undefined, admin: Page | undefined;
  try {
    viewer = await open(browser, process.env.NP_MEDIA_STAFF_SESSION!, urls);
    await expect(
      viewer.getByRole("heading", { name: "Live Monitoring", exact: true }),
    ).toBeVisible();
    await viewer
      .getByLabel("Assigned exam")
      .selectOption(process.env.NP_MEDIA_EXAM_ID!);
    for (const student of students) {
      await expect(
        viewer.getByRole("region", {
          name: `Attempt ${student.attemptId}`,
          exact: true,
        }),
      ).toBeVisible();
    }
    for (let i = 0; i < students.length; i++) {
      const page = await open(browser, students[i].session, urls);
      publishers.push(page);
      await publish(page, students[i], i ? "blue" : "red");
    }
    for (const student of students) {
      await viewer
        .getByRole("region", {
          name: `Attempt ${student.attemptId}`,
          exact: true,
        })
        .getByRole("button", { name: "View live", exact: true })
        .click();
    }
    for (let i = 0; i < students.length; i++) {
      const tile = viewer.getByRole("region", {
        name: `Live attempt ${students[i].attemptId}`,
        exact: true,
      });
      await expect(
        tile.getByRole("status", { name: "Media connection" }),
      ).toHaveText("LIVE");
      const video = tile.locator("video");
      await expect
        .poll(
          () =>
            video.evaluate((element) => {
              const video = element as HTMLVideoElement;
              if (!video.videoWidth) return "waiting";
              const canvas = document.createElement("canvas");
              canvas.width = 2;
              canvas.height = 2;
              const ctx = canvas.getContext("2d")!;
              ctx.drawImage(video, 0, 0, 2, 2);
              const [r, , b] = ctx.getImageData(0, 0, 1, 1).data;
              return r > b + 80 ? "red" : b > r + 80 ? "blue" : "unknown";
            }),
          { timeout: 15000 },
        )
        .toBe(i ? "blue" : "red");
      await tile.getByRole("button", { name: "Screen", exact: true }).click();
      await expect(video).toHaveAttribute("aria-label", /Screen preview/);
      await expect
        .poll(() => video.evaluate((v) => (v as HTMLVideoElement).videoWidth))
        .toBeGreaterThan(0);
    }
    await viewer.getByLabel("Low bandwidth").uncheck();
    await expect(
      viewer.getByRole("status", { name: "Media connection" }),
    ).toHaveCount(2);
    admin = await open(browser, process.env.NP_MEDIA_ADMIN_SESSION!, urls);
    const revoked = await admin.evaluate(async (scope) => {
      const csrf = await fetch("/api/v1/auth/csrf").then((r) => r.json());
      return (
        await fetch(`/api/v1/authorization/assignments/${scope}`, {
          method: "DELETE",
          headers: { "X-CSRF-Token": csrf.csrf_token },
        })
      ).status;
    }, process.env.NP_MEDIA_SCOPE_ID!);
    expect(revoked).toBe(204);
    await expect
      .poll(
        () =>
          viewer!
            .getByRole("status", { name: "Media connection" })
            .allTextContents(),
        {
          timeout: 10000,
        },
      )
      .not.toContain("LIVE");
    for (const publisher of publishers)
      expect(
        await publisher.evaluate(() => window.npMonitorPublisher!.room!.state),
      ).toBe("connected");
    expect(
      urls.some((url) => /access_token=|cookie-authenticated|eyJ/.test(url)),
    ).toBe(false);
    await writeFile(
      "../../artifacts/test-results/monitoring-core.json",
      JSON.stringify(
        {
          status: "PASS",
          scope:
            "LOCAL_SYNTHETIC_TWO_STUDENT_ASSIGNED_MONITORING_UI_REAL_API_POSTGRESQL_SFU",
          camera_isolation: "PASS",
          screen_preview: "PASS",
          assigned_access_revocation: "PASS",
          low_bandwidth_control: "PASS_UI_OPERATION_NOT_THROUGHPUT_MEASUREMENT",
          production_capacity: "UNVERIFIED",
        },
        null,
        2,
      ) + "\n",
    );
  } finally {
    for (const page of publishers) {
      await cleanup(page).catch(() => {});
      await page.context().close();
    }
    await viewer?.context().close();
    await admin?.context().close();
  }
});
