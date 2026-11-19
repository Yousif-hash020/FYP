import { test, expect, type Browser, type Page } from "@playwright/test";
import { writeFile } from "node:fs/promises";
import type { Room } from "livekit-client";
import type { MediaGrant } from "../../src/services/mediaTransport";

declare global {
  interface Window {
    npMedia?: {
      room: Room;
      video?: HTMLVideoElement;
      stream?: MediaStream;
      animation?: number;
      grant: MediaGrant;
      connectMs: number;
    };
    npPeers: RTCPeerConnection[];
    npDenyTurn: boolean;
  }
}

type StudentFixture = {
  attemptId: string;
  deviceId: string;
  generation: number;
  session: string;
};
const students: StudentFixture[] = JSON.parse(
  process.env.NP_MEDIA_STUDENTS ?? "null",
);
const origin = "http://127.0.0.1:4175";

async function open(
  browser: Browser,
  session: string,
  urls: string[],
): Promise<Page> {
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
  await context.addInitScript(() => {
    window.npPeers = [];
    window.npDenyTurn = false;
    const RealPeer = window.RTCPeerConnection;
    window.RTCPeerConnection = class extends RealPeer {
      constructor(configuration?: RTCConfiguration) {
        super(
          window.npDenyTurn
            ? { ...configuration, iceServers: [] }
            : configuration,
        );
        window.npPeers.push(this);
      }
      setConfiguration(configuration: RTCConfiguration) {
        super.setConfiguration(
          window.npDenyTurn
            ? { ...configuration, iceServers: [] }
            : configuration,
        );
      }
    };
  });
  const page = await context.newPage();
  page.on("websocket", (socket) => urls.push(socket.url()));
  await page.goto("/");
  await page.evaluate(async () => {
    const path = "/src/services/mediaTransport.ts";
    await import(path);
  });
  return page;
}

async function connect(
  page: Page,
  fixture: StudentFixture,
  publisher: boolean,
  relayOnly: boolean,
  color: string,
): Promise<MediaGrant> {
  return await page.evaluate(
    async ({ fixture, publisher, relayOnly, color }) => {
      const path = "/src/services/mediaTransport.ts";
      const sdk = (await import(
        path
      )) as typeof import("../../src/services/mediaTransport");
      const grant = await sdk.issueMediaGrant(
        fixture.attemptId,
        publisher
          ? {
              command_id: crypto.randomUUID(),
              purpose: "student",
              device_id: fixture.deviceId,
              lease_generation: fixture.generation,
            }
          : { command_id: crypto.randomUUID(), purpose: "invigilator" },
      );
      // Do not let statistics from a prior closed connection prove this phase.
      window.npPeers = [];
      const started = performance.now();
      let room: Room;
      try {
        room = await sdk.connectMedia(grant, relayOnly);
      } catch (error) {
        await sdk.releaseMediaGrant(grant.id);
        throw error;
      }
      window.npMedia = { room, grant, connectMs: performance.now() - started };
      if (publisher) {
        const canvas = document.createElement("canvas");
        canvas.width = 320;
        canvas.height = 240;
        const ctx = canvas.getContext("2d")!;
        ctx.fillStyle = color;
        ctx.fillRect(0, 0, 320, 240);
        const stream = canvas.captureStream(10);
        window.npMedia.stream = stream;
        let frame = 0;
        window.npMedia.animation = window.setInterval(() => {
          ctx.fillStyle = color;
          ctx.fillRect(0, 0, 320, 240);
          ctx.fillStyle = "white";
          ctx.fillRect((frame++ * 8) % 300, 10, 20, 20);
        }, 100);
        await room.localParticipant.publishTrack(
          new sdk.LocalVideoTrack(stream.getVideoTracks()[0]),
          { source: sdk.Track.Source.Camera },
        );
      } else {
        const video = document.createElement("video");
        video.autoplay = true;
        video.muted = true;
        video.width = 320;
        video.height = 240;
        // Synthetic fixture must actually be visible: adaptiveStream pauses hidden
        // elements. This does not change the preserved production UI.
        video.style.cssText =
          "position:fixed;top:10px;left:10px;z-index:9999;width:320px;height:240px";
        document.body.appendChild(video);
        window.npMedia.video = video;
        room.on(sdk.RoomEvent.TrackSubscribed, (track) => {
          track.attach(video);
        });
        // Tracks may already have subscribed while connectMedia awaited readiness.
        for (const participant of room.remoteParticipants.values()) {
          for (const publication of participant.trackPublications.values()) {
            if (publication.track) publication.track.attach(video);
          }
        }
      }
      return grant;
    },
    { fixture, publisher, relayOnly, color },
  );
}

async function release(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const active = window.npMedia;
    if (!active) return;
    for (const track of active.stream?.getTracks() ?? []) track.stop();
    if (active.animation) window.clearInterval(active.animation);
    await active.room.disconnect();
    const path = "/src/services/mediaTransport.ts";
    const sdk = (await import(
      path
    )) as typeof import("../../src/services/mediaTransport");
    await sdk.releaseMediaGrant(active.grant.id);
    window.npMedia = undefined;
  });
}

test("real isolated SFU video, forced relay and active staff revocation without URL bearer", async ({
  browser,
}) => {
  expect(students).toHaveLength(2);
  const staff = process.env.NP_MEDIA_STAFF_SESSION!;
  const urls: string[] = [];
  const measurements: unknown[] = [];
  const publishers = await Promise.all(
    students.map((student) => open(browser, student.session, urls)),
  );
  console.log("SFU fixture: publisher pages and SDK ready.");
  const viewers = await Promise.all([
    open(browser, staff, urls),
    open(browser, staff, urls),
  ]);
  console.log("SFU fixture: viewer pages and SDK ready.");
  try {
    // Negative control: valid application authority cannot fall back to direct
    // ICE when relay-only is requested and all TURN endpoints are removed.
    await publishers[0].evaluate(() => {
      window.npDenyTurn = true;
    });
    try {
      await expect(
        connect(publishers[0], students[0], true, true, "red"),
      ).rejects.toThrow(/connection|connect|timed out/i);
      const denied = await publishers[0].evaluate(() =>
        window.npPeers.map((peer) => ({
          policy: peer.getConfiguration().iceTransportPolicy,
          servers: peer.getConfiguration().iceServers?.length ?? 0,
        })),
      );
      expect(denied.length).toBeGreaterThan(0);
      expect(
        denied.every((peer) => peer.policy === "relay" && peer.servers === 0),
      ).toBe(true);
      measurements.push({
        negativeControl: "RELAY_WITHOUT_TURN_FAILED",
        peers: denied,
      });
    } finally {
      await publishers[0].evaluate(() => {
        window.npDenyTurn = false;
      });
    }
    for (const relayOnly of [false, true]) {
      console.log(
        `SFU fixture: connecting ${relayOnly ? "forced relay" : "default ICE"} phase.`,
      );
      const grants = await Promise.all(
        publishers.map((page, i) =>
          connect(page, students[i], true, relayOnly, i ? "blue" : "red"),
        ),
      );
      await Promise.all(
        viewers.map((page, i) =>
          connect(page, students[i], false, relayOnly, ""),
        ),
      );
      console.log("SFU fixture: publishers and viewers connected.");
      for (let i = 0; i < 2; i++) {
        await expect
          .poll(
            () =>
              viewers[i].evaluate(() => window.npMedia?.video?.videoWidth ?? 0),
            { timeout: 12000 },
          )
          .toBe(320);
        const state = await viewers[i].evaluate(() => ({
          identities: Array.from(
            window.npMedia!.room.remoteParticipants.keys(),
          ),
          room: window.npMedia!.room.name,
          sourceCount: Array.from(
            window.npMedia!.room.remoteParticipants.values(),
          ).reduce(
            (count, participant) =>
              count + participant.videoTrackPublications.size,
            0,
          ),
        }));
        expect(state.identities).toEqual([grants[i].id]);
        expect(state.identities).not.toContain(grants[1 - i].id);
        expect(state.sourceCount).toBe(1);
        const own = await publishers[i].evaluate(
          () => window.npMedia!.room.name,
        );
        expect(state.room).toBe(own);
        const other = await publishers[1 - i].evaluate(
          () => window.npMedia!.room.name,
        );
        expect(state.room).not.toBe(other);
        const sample = await viewers[i].evaluate(async () => {
          let bytesReceived = 0;
          let framesDecoded = 0;
          let candidateType = "unknown";
          let iceTransportPolicy = "unknown";
          let relayProtocol: string | null = null;
          let candidateAddress: string | null = null;
          let candidatePort: number | null = null;
          let turnUrlPresent = false;
          let roundTripSeconds: number | null = null;
          for (const peer of window.npPeers) {
            const stats = await peer.getStats();
            for (const report of stats.values()) {
              if (report.type === "inbound-rtp" && report.kind === "video") {
                bytesReceived += report.bytesReceived ?? 0;
                framesDecoded += report.framesDecoded ?? 0;
                const transport = stats.get(report.transportId);
                const pair = stats.get(transport?.selectedCandidatePairId);
                if (pair?.state === "succeeded") {
                  candidateType =
                    stats.get(pair.localCandidateId)?.candidateType ??
                    "unknown";
                  iceTransportPolicy =
                    peer.getConfiguration().iceTransportPolicy ?? "all";
                  const local = stats.get(pair.localCandidateId);
                  relayProtocol = local?.relayProtocol ?? null;
                  candidateAddress = local?.address ?? null;
                  candidatePort = local?.port ?? null;
                  // Do not log the URL or ICE credentials. This field belongs
                  // to the selected candidate of the current decoded stream.
                  turnUrlPresent =
                    typeof local?.url === "string" &&
                    /^turns?:/.test(local.url);
                  roundTripSeconds = pair.currentRoundTripTime ?? null;
                }
              }
            }
          }
          return {
            bytesReceived,
            framesDecoded,
            candidateType,
            iceTransportPolicy,
            relayProtocol,
            candidateAddress,
            candidatePort,
            turnUrlPresent,
            roundTripSeconds,
            connectMs: window.npMedia!.connectMs,
          };
        });
        expect(sample.framesDecoded).toBeGreaterThan(0);
        expect(sample.bytesReceived).toBeGreaterThan(0);
        measurements.push({ relayOnly, ...sample });
        if (relayOnly) {
          console.log(
            "Selected relay transport diagnostic: " + JSON.stringify(sample),
          );
          expect(sample.iceTransportPolicy).toBe("relay");
          // This is the selected transport of the CURRENT decoded video stream,
          // not any nominated candidate or a historical peer's cached statistics.
          // Docker hairpin NAT can expose a peer-reflexive alias of a TURN
          // allocation. Require selected TURN metadata AND effective relay-only
          // policy; the negative control above rules out direct fallback.
          expect(["relay", "prflx"]).toContain(sample.candidateType);
          expect(sample.relayProtocol).toBe("udp");
          expect(sample.turnUrlPresent).toBe(true);
        }
      }
      expect(
        urls.filter((url) => url.includes("/api/v1/media/")),
      ).not.toHaveLength(0);
      expect(
        urls.some((url) => /access_token=|cookie-authenticated|eyJ/.test(url)),
      ).toBe(false);
      if (!relayOnly) {
        await Promise.all([...viewers, ...publishers].map(release));
      } else {
        const admin = await open(
          browser,
          process.env.NP_MEDIA_ADMIN_SESSION!,
          urls,
        );
        const result = await admin.evaluate(async (scope) => {
          const csrf = await fetch("/api/v1/auth/csrf").then((r) => r.json());
          return (
            await fetch(`/api/v1/authorization/assignments/${scope}`, {
              method: "DELETE",
              headers: { "X-CSRF-Token": csrf.csrf_token },
            })
          ).status;
        }, process.env.NP_MEDIA_SCOPE_ID!);
        expect(result).toBe(204);
        for (const viewer of viewers) {
          await expect
            .poll(() => viewer.evaluate(() => window.npMedia?.room.state), {
              timeout: 8000,
            })
            .toBe("disconnected");
          const denied = await viewer.evaluate(
            async (id) => (await fetch(`/api/v1/media/grants/${id}`)).status,
            await viewer.evaluate(() => window.npMedia!.grant.id),
          );
          expect(denied).toBe(403);
        }
        // Students remain in their existing attempts/rooms; no automatic punishment.
        for (const publisher of publishers)
          expect(
            await publisher.evaluate(() => window.npMedia!.room.state),
          ).toBe("connected");
        await admin.context().close();
      }
    }
    await writeFile(
      "../../artifacts/test-results/media-measurement.json",
      JSON.stringify(
        {
          scope:
            "LOCAL_SYNTHETIC_TWO_STUDENT_TWO_VIEWER_DEFAULT_ICE_AND_FORCED_RELAY",
          capacity_30: "UNVERIFIED",
          production_ready: false,
          models: "NOT_ANALYZED",
          camera_resolution: { width: 320, height: 240, fps: 10 },
          measurements,
          credential_in_browser_url: false,
          active_staff_revocation: "PASS",
        },
        null,
        2,
      ) + "\n",
    );
  } finally {
    await Promise.all(
      [...publishers, ...viewers].map((page) => page.context().close()),
    );
  }
});
