import { expect, it, vi } from "vitest";
import type { MediaGrant } from "./mediaTransport";
import { browserViewerDependencies } from "./liveViewer";

const sdk = vi.hoisted(() => ({ connectMedia: vi.fn() }));
vi.mock("./mediaTransport", () => ({
  connectMedia: sdk.connectMedia,
  Track: {
    Kind: { Video: "video" },
    Source: { Camera: "camera", ScreenShare: "screen_share" },
  },
  RoomEvent: {
    TrackPublished: "published",
    TrackSubscribed: "subscribed",
    Disconnected: "disconnected",
  },
}));

it("opts out of automatic subscription and excludes/unsubscribes prohibited audio", async () => {
  const publication = (source: string, kind: string, subscribed: boolean) => ({
    source,
    kind,
    isSubscribed: subscribed,
    trackSid: source,
    isMuted: false,
    track: {
      streamState: "active",
      detach: vi.fn(),
      mediaStreamTrack: { stop: vi.fn() },
    },
    setSubscribed: vi.fn(),
    setVideoQuality: vi.fn(),
    setVideoFPS: vi.fn(),
  });
  const camera = publication("camera", "video", false),
    screen = publication("screen_share", "video", false),
    audio = publication("microphone", "audio", true);
  const room = {
    remoteParticipants: new Map([
      [
        "student",
        {
          connectionQuality: "good",
          trackPublications: new Map([
            ["camera", camera],
            ["screen", screen],
            ["audio", audio],
          ]),
        },
      ],
    ]),
    on: vi.fn(),
    off: vi.fn(),
    disconnect: vi.fn(),
  };
  sdk.connectMedia.mockResolvedValue(room);
  const grant = { can_subscribe: true } as MediaGrant;
  const viewer = await browserViewerDependencies().connect(grant);
  expect(sdk.connectMedia).toHaveBeenCalledWith(grant, false, false, false);
  expect(camera.setSubscribed).toHaveBeenCalledWith(true);
  expect(screen.setSubscribed).toHaveBeenCalledWith(true);
  expect(audio.setSubscribed).toHaveBeenCalledWith(false);
  expect(audio.track.detach).toHaveBeenCalledOnce();
  expect(viewer.snapshot().tracks.map((track) => track.source)).toEqual([
    "camera",
    "screen_share",
  ]);
  viewer.bandwidth(true);
  expect(camera.setVideoFPS).toHaveBeenCalledWith(5);
  expect(audio.setVideoFPS).not.toHaveBeenCalled();
  await viewer.disconnect();
  expect(room.disconnect).toHaveBeenCalledOnce();
});
