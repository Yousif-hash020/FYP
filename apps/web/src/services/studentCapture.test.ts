import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Attempt } from "./attemptService";
import type { MediaGrant } from "./mediaTransport";
import {
  StudentCapture,
  type CaptureContext,
  type CaptureDependencies,
  type CaptureRoom,
} from "./studentCapture";

class TestTrack extends EventTarget {
  enabled = true;
  readyState = "live";
  stop = vi.fn(() => {
    this.readyState = "ended";
  });
  constructor(public kind: string) {
    super();
  }
  end() {
    this.readyState = "ended";
    this.dispatchEvent(new Event("ended"));
  }
}
class TestStream {
  constructor(public tracks: TestTrack[]) {}
  getTracks() {
    return this.tracks;
  }
  getVideoTracks() {
    return this.tracks.filter((t) => t.kind === "video");
  }
  getAudioTracks() {
    return this.tracks.filter((t) => t.kind === "audio");
  }
  removeTrack(track: TestTrack) {
    this.tracks = this.tracks.filter((t) => t !== track);
  }
}
function stream(kind = "video") {
  return new TestStream([new TestTrack(kind)]) as unknown as MediaStream;
}
function track(s: MediaStream) {
  return s.getTracks()[0] as unknown as TestTrack;
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}
function context(): CaptureContext {
  return {
    deviceId: "22222222-2222-4222-8222-222222222222",
    ownedLease: true,
    attempt: {
      id: "11111111-1111-4111-8111-111111111111",
      effective_state: "ACTIVE",
      state: "ACTIVE",
      lease_generation: 4,
      acknowledgement_current: true,
      current_policy_version: 1,
      path: "standard",
      server_time: new Date().toISOString(),
      exam: {
        end_at: new Date(Date.now() + 3600000).toISOString(),
        policy: {
          camera_required: true,
          screen_required: true,
        },
      },
    } as Attempt,
  };
}
function grant(): MediaGrant {
  const id = crypto.randomUUID();
  return {
    id,
    attempt_id: context().attempt.id,
    purpose: "student",
    expires_at: new Date(Date.now() + 30000).toISOString(),
    status: "ISSUED",
    signaling_path: `/api/v1/media/grants/${id}/rtc`,
    can_publish: true,
    can_subscribe: false,
    allowed_sources: ["camera", "screen_share"],
    coverage: "NOT_ANALYZED",
    recording: "NOT_IMPLEMENTED",
  };
}
type TestRoom = CaptureRoom & {
  lose(): void;
  publish: ReturnType<typeof vi.fn>;
  disconnect: ReturnType<typeof vi.fn>;
  unpublish: ReturnType<typeof vi.fn>;
};
let deps: CaptureDependencies;
let controller: StudentCapture;
let rooms: TestRoom[];
const flush = async () => {
  for (let i = 0; i < 20; i++) await Promise.resolve();
};
beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-10-11T18:00:00Z"));
  rooms = [];
  deps = {
    now: Date.now,
    devices: {
      getUserMedia: vi.fn(async (c: MediaStreamConstraints) =>
        stream(c.audio ? "audio" : "video"),
      ),
      getDisplayMedia: vi.fn(async () => stream()),
      enumerateDevices: vi.fn(async () => []),
    },
    grant: vi.fn(async () => grant()),
    release: vi.fn(async () => undefined),
    connect: vi.fn(async () => {
      let loss: (() => void) | undefined;
      const room: TestRoom = {
        publish: vi.fn(async () => undefined),
        unpublish: vi.fn(async () => undefined),
        disconnect: vi.fn(async () => undefined),
        watchLoss: (fn) => {
          loss = fn;
          return () => {
            loss = undefined;
          };
        },
        lose: () => loss?.(),
      };
      rooms.push(room);
      return room;
    }),
  };
  controller = new StudentCapture(deps, () => undefined);
  controller.configure(context());
});
afterEach(async () => {
  await controller.stopAll();
  vi.useRealTimers();
});

it("requests no native permission or grant until an explicit start", () => {
  expect(deps.devices.getUserMedia).not.toHaveBeenCalled();
  expect(deps.grant).not.toHaveBeenCalled();
});
it.each(["lease", "state", "acknowledgement", "supervised", "policy"])(
  "does not acquire camera when %s is ineligible",
  async (reason) => {
    const c = context();
    if (reason === "lease") c.ownedLease = false;
    if (reason === "state") c.attempt.effective_state = "READY";
    if (reason === "acknowledgement") c.attempt.acknowledgement_current = false;
    if (reason === "supervised") c.attempt.path = "supervised";
    if (reason === "policy") c.attempt.exam.policy.camera_required = false;
    controller.configure(c);
    await controller.start("camera");
    expect(deps.devices.getUserMedia).not.toHaveBeenCalled();
    expect(deps.grant).not.toHaveBeenCalled();
  },
);
it("acquires only selected camera and sends the existing device/lease in its grant", async () => {
  await controller.start("camera", "selected-camera");
  expect(deps.devices.getUserMedia).toHaveBeenCalledWith(
    expect.objectContaining({
      audio: false,
      video: expect.objectContaining({
        deviceId: { exact: "selected-camera" },
      }),
    }),
  );
  expect(deps.grant).toHaveBeenCalledWith(
    context().attempt.id,
    expect.objectContaining({
      purpose: "student",
      device_id: context().deviceId,
      lease_generation: 4,
    }),
  );
  expect(controller.snapshot().sources.camera).toBe("PUBLISHING");
});
it("rejects an unrecognized capture source before asking for any permission", async () => {
  await controller.start("microphone" as never);
  expect(deps.devices.getUserMedia).not.toHaveBeenCalled();
  expect(deps.devices.getDisplayMedia).not.toHaveBeenCalled();
  expect(deps.grant).not.toHaveBeenCalled();
});
it("opens screen picker synchronously with no audio before awaiting any grant", async () => {
  const pending = controller.start("screen_share");
  expect(deps.devices.getDisplayMedia).toHaveBeenCalledWith(
    expect.objectContaining({ audio: false }),
  );
  expect(deps.grant).not.toHaveBeenCalled();
  await pending;
});
it.each([
  "NotAllowedError",
  "SecurityError",
  "NotFoundError",
  "NotReadableError",
])("handles native %s without media publication", async (name) => {
  vi.mocked(deps.devices.getUserMedia).mockRejectedValue(
    new DOMException("synthetic", name),
  );
  await controller.start("camera");
  expect(deps.grant).not.toHaveBeenCalled();
  expect(controller.snapshot().streams.camera).toBeUndefined();
  expect(controller.snapshot().sources.camera).toBe(
    ["NotAllowedError", "SecurityError"].includes(name)
      ? "DENIED"
      : "UNAVAILABLE",
  );
});
it.each(["camera", "screen_share"] as const)(
  "drops incidental %s audio before publication or preview",
  async (source) => {
    const audio = new TestTrack("audio"),
      video = new TestTrack("video");
    vi.mocked(
      source === "camera"
        ? deps.devices.getUserMedia
        : deps.devices.getDisplayMedia,
    ).mockResolvedValue(
      new TestStream([video, audio]) as unknown as MediaStream,
    );
    await controller.start(source);
    expect(audio.stop).toHaveBeenCalledOnce();
    expect(rooms[0].publish).toHaveBeenCalledTimes(1);
    expect(controller.snapshot().streams[source]?.getTracks()).toEqual([video]);
  },
);
it("cleans a stream without the requested usable video track", async () => {
  const s = stream("audio");
  vi.mocked(deps.devices.getUserMedia).mockResolvedValue(s);
  await controller.start("camera");
  expect(track(s).stop).toHaveBeenCalled();
  expect(deps.grant).not.toHaveBeenCalled();
});
it("serializes duplicate pending permission actions", async () => {
  const p = deferred<MediaStream>();
  vi.mocked(deps.devices.getUserMedia).mockReturnValue(p.promise);
  const first = controller.start("camera");
  await controller.start("camera");
  expect(deps.devices.getUserMedia).toHaveBeenCalledOnce();
  p.resolve(stream());
  await first;
});
it.each(["source", "all"])(
  "stops a late permission result after %s cancellation",
  async (which) => {
    const p = deferred<MediaStream>();
    vi.mocked(deps.devices.getUserMedia).mockReturnValue(p.promise);
    const start = controller.start("camera");
    await (which === "source"
      ? controller.stop("camera")
      : controller.stopAll());
    const s = stream();
    p.resolve(s);
    await start;
    expect(track(s).stop).toHaveBeenCalledOnce();
    expect(deps.grant).not.toHaveBeenCalled();
  },
);
it("releases a grant arriving after page cleanup without connecting", async () => {
  const p = deferred<MediaGrant>();
  vi.mocked(deps.grant).mockReturnValue(p.promise);
  const start = controller.start("camera");
  await flush();
  await controller.stopAll();
  const g = grant();
  p.resolve(g);
  await start;
  expect(deps.release).toHaveBeenCalledWith(g.id);
  expect(deps.connect).not.toHaveBeenCalled();
});
it("disconnects and releases a room arriving after page cleanup", async () => {
  const p = deferred<CaptureRoom>();
  vi.mocked(deps.connect).mockReturnValue(p.promise);
  const start = controller.start("camera");
  await flush();
  await controller.stopAll();
  const late = {
    publish: vi.fn(),
    unpublish: vi.fn(),
    watchLoss: vi.fn(),
    disconnect: vi.fn(async () => undefined),
  };
  p.resolve(late);
  await start;
  expect(late.disconnect).toHaveBeenCalledOnce();
  expect(deps.release).toHaveBeenCalledOnce();
});
it("stops camera immediately while retaining a separately selected screen", async () => {
  await controller.start("camera");
  await controller.start("screen_share");
  const state = controller.snapshot();
  await controller.stop("camera");
  expect(track(state.streams.camera!).stop).toHaveBeenCalled();
  expect(track(state.streams.screen_share!).stop).not.toHaveBeenCalled();
  expect(rooms[0].disconnect).not.toHaveBeenCalled();
});
it("renews a camera capability without re-opening native permission or retaining audio", async () => {
  await controller.start("camera");
  const camera = controller.snapshot().streams.camera!;
  await vi.advanceTimersByTimeAsync(20000);
  expect(deps.grant).toHaveBeenCalledTimes(2);
  expect(deps.release).toHaveBeenCalledTimes(1);
  expect(rooms[0].disconnect).toHaveBeenCalledOnce();
  expect(track(camera).stop).not.toHaveBeenCalled();
  expect(deps.devices.getUserMedia).toHaveBeenCalledOnce();
  expect(controller.snapshot().sources.camera).toBe("PUBLISHING");
  expect(camera.getAudioTracks()).toEqual([]);
});
it("browser Stop sharing ends screen capture and never silently opens another picker", async () => {
  await controller.start("camera");
  await controller.start("screen_share");
  const s = controller.snapshot().streams.screen_share!;
  track(s).end();
  await flush();
  await vi.advanceTimersByTimeAsync(20000);
  expect(controller.snapshot().streams.screen_share).toBeUndefined();
  expect(controller.snapshot().sources.camera).toBe("PUBLISHING");
  expect(deps.devices.getDisplayMedia).toHaveBeenCalledOnce();
});
it.each([401, 403, 409])(
  "stops all capture immediately on grant denial %s without retry",
  async (status) => {
    vi.mocked(deps.grant).mockRejectedValue({ response: { status } });
    const s = stream();
    vi.mocked(deps.devices.getUserMedia).mockResolvedValue(s);
    await controller.start("camera");
    expect(track(s).stop).toHaveBeenCalled();
    expect(deps.grant).toHaveBeenCalledOnce();
    expect(controller.snapshot().transport).toBe("STOPPED");
  },
);
it.each(["attempt", "purpose", "subscribe", "sources", "expiry"])(
  "rejects a mis-scoped %s grant and releases it",
  async (reason) => {
    const g = grant();
    if (reason === "attempt") g.attempt_id = crypto.randomUUID();
    if (reason === "purpose") g.purpose = "invigilator";
    if (reason === "subscribe") g.can_subscribe = true;
    if (reason === "sources") g.allowed_sources = [];
    if (reason === "expiry")
      g.expires_at = new Date(Date.now() + 5000).toISOString();
    vi.mocked(deps.grant).mockResolvedValue(g);
    await controller.start("camera");
    expect(deps.connect).not.toHaveBeenCalled();
    expect(deps.release).toHaveBeenCalledWith(g.id);
    expect(controller.snapshot().streams.camera).toBeUndefined();
  },
);
it("exhausts three failed connection attempts and stops native devices", async () => {
  vi.mocked(deps.connect).mockRejectedValue(new Error("synthetic offline"));
  const start = controller.start("camera");
  await vi.runAllTimersAsync();
  await start;
  expect(deps.connect).toHaveBeenCalledTimes(3);
  expect(deps.release).toHaveBeenCalledTimes(3);
  expect(controller.snapshot().transport).toBe("STOPPED");
  expect(
    new Set(vi.mocked(deps.grant).mock.calls.map((call) => call[1].command_id))
      .size,
  ).toBe(3);
});
it("retries a lost grant response with the same command without reacquiring capture", async () => {
  const committed = grant();
  vi.mocked(deps.grant)
    .mockRejectedValueOnce(new Error("Response lost after server commit"))
    .mockResolvedValueOnce(committed);
  const starting = controller.start("camera");
  await flush();
  await vi.advanceTimersByTimeAsync(500);
  await starting;
  const calls = vi.mocked(deps.grant).mock.calls;
  expect(calls).toHaveLength(2);
  expect(calls[1]).toEqual(calls[0]);
  expect(deps.connect).toHaveBeenCalledWith(committed);
  expect(deps.devices.getUserMedia).toHaveBeenCalledOnce();
  expect(controller.snapshot().sources.camera).toBe("PUBLISHING");
});
it("uses a fresh command after releasing a connected grant whose publication failed", async () => {
  const connect = vi.mocked(deps.connect).getMockImplementation()!;
  vi.mocked(deps.connect).mockImplementationOnce(async (issued) => {
    const room = await connect(issued);
    vi.mocked(room.publish).mockRejectedValueOnce(
      new Error("Publication failed"),
    );
    return room;
  });
  const starting = controller.start("camera");
  await flush();
  await vi.advanceTimersByTimeAsync(500);
  await starting;
  const calls = vi.mocked(deps.grant).mock.calls;
  expect(calls).toHaveLength(2);
  expect(calls[1][1].command_id).not.toBe(calls[0][1].command_id);
  expect(deps.release).toHaveBeenCalledOnce();
  expect(deps.devices.getUserMedia).toHaveBeenCalledOnce();
  expect(controller.snapshot().sources.camera).toBe("PUBLISHING");
});
it("recovers a temporary network loss with a new grant without reacquiring permission", async () => {
  await controller.start("camera");
  const camera = controller.snapshot().streams.camera!;
  rooms[0].lose();
  await flush();
  expect(deps.grant).toHaveBeenCalledTimes(2);
  expect(controller.snapshot().transport).toBe("LIVE");
  expect(track(camera).stop).not.toHaveBeenCalled();
  expect(deps.devices.getUserMedia).toHaveBeenCalledOnce();
});
it("does not claim live publication for a track stopped without a native ended event", async () => {
  await controller.start("camera");
  const camera = controller.snapshot().streams.camera!;
  track(camera).stop(); // Programmatic MediaStreamTrack.stop() does not fire ended.
  rooms[0].lose();
  await flush();
  expect(controller.snapshot().sources.camera).toBe("OFF");
  expect(controller.snapshot().streams.camera).toBeUndefined();
  expect(controller.snapshot().transport).toBe("STOPPED");
  expect(rooms[1].publish).not.toHaveBeenCalled();
  expect(deps.devices.getUserMedia).toHaveBeenCalledOnce();
});
it("bounds repeated connection flapping within one minute", async () => {
  await controller.start("camera");
  for (let i = 0; i < 4; i++) {
    rooms.at(-1)!.lose();
    await flush();
  }
  expect(controller.snapshot().transport).toBe("STOPPED");
  expect(deps.grant).toHaveBeenCalledTimes(4);
});
it.each(["generation", "policy", "state"])(
  "stops all tracks when attempt %s changes",
  async (reason) => {
    await controller.start("camera");
    const camera = controller.snapshot().streams.camera!;
    const c = context();
    if (reason === "generation") c.attempt.lease_generation++;
    if (reason === "policy") c.attempt.current_policy_version++;
    if (reason === "state") c.attempt.effective_state = "SUBMITTED";
    controller.configure(c);
    expect(track(camera).stop).toHaveBeenCalled();
    expect(controller.snapshot().transport).toBe("STOPPED");
  },
);
it("stops and rejects a late permission result at the server-clock exam deadline", async () => {
  const c = context();
  c.attempt.exam.end_at = new Date(Date.now() + 3000).toISOString();
  controller.configure(c);
  const p = deferred<MediaStream>();
  vi.mocked(deps.devices.getUserMedia).mockReturnValue(p.promise);
  const start = controller.start("camera");
  await vi.advanceTimersByTimeAsync(3000);
  const s = stream();
  p.resolve(s);
  await start;
  expect(track(s).stop).toHaveBeenCalled();
  expect(deps.grant).not.toHaveBeenCalled();
  expect(controller.allowed("camera")).toBe(false);
  expect(controller.allowed("screen_share")).toBe(false);
  await controller.start("camera");
  expect(deps.devices.getUserMedia).toHaveBeenCalledTimes(1);
});
it("keeps deadline controls ineligible when timer rounding precedes the wall-clock tick", async () => {
  const initial = Date.now();
  const c = context();
  c.attempt.exam.end_at = new Date(initial + 3000).toISOString();
  controller.configure(c);
  deps.now = () => initial + 2999;
  expect(controller.allowed("camera")).toBe(true);
  await vi.advanceTimersByTimeAsync(3000);
  expect(controller.snapshot().transport).toBe("STOPPED");
  expect(controller.allowed("camera")).toBe(false);
  expect(controller.allowed("screen_share")).toBe(false);
  await controller.start("camera");
  expect(deps.devices.getUserMedia).not.toHaveBeenCalled();
});
it("ignores heartbeat revision changes while preserving current capture", async () => {
  await controller.start("camera");
  const camera = controller.snapshot().streams.camera!;
  const c = context();
  c.attempt.revision = 15;
  controller.configure(c);
  expect(track(camera).stop).not.toHaveBeenCalled();
});
it("stopping camera does not cancel an independently pending screen choice", async () => {
  const camera = deferred<MediaStream>(),
    screen = deferred<MediaStream>();
  vi.mocked(deps.devices.getUserMedia).mockReturnValue(camera.promise);
  vi.mocked(deps.devices.getDisplayMedia).mockReturnValue(screen.promise);
  const first = controller.start("camera"),
    second = controller.start("screen_share");
  await controller.stop("camera");
  const cameraStream = stream(),
    screenStream = stream();
  camera.resolve(cameraStream);
  screen.resolve(screenStream);
  await Promise.all([first, second]);
  expect(track(cameraStream).stop).toHaveBeenCalled();
  expect(track(screenStream).stop).not.toHaveBeenCalled();
  expect(controller.snapshot().sources.screen_share).toBe("PUBLISHING");
});
it("exposes only camera devices and rejects an audio-capable grant", async () => {
  vi.mocked(deps.devices.enumerateDevices).mockResolvedValue([
    { kind: "videoinput", deviceId: "camera" },
    { kind: "audioinput", deviceId: "not-exposed" },
  ] as MediaDeviceInfo[]);
  expect(await controller.devices()).toEqual([
    { kind: "videoinput", deviceId: "camera" },
  ]);
  vi.mocked(deps.grant).mockResolvedValue({
    ...grant(),
    allowed_sources: ["camera", "microphone"] as never,
  });
  await controller.start("camera");
  expect(deps.connect).not.toHaveBeenCalled();
  expect(controller.snapshot().transport).toBe("STOPPED");
});
