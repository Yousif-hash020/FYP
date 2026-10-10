import { afterEach, expect, it, vi } from "vitest";
import { httpClient } from "./httpClient";
import {
  connectMedia,
  issueMediaGrant,
  releaseMediaGrant,
  type MediaGrant,
} from "./mediaTransport";

const fixture = vi.hoisted(() => ({
  connect: vi.fn().mockResolvedValue(undefined),
  disconnect: vi.fn().mockResolvedValue(undefined),
  options: [] as unknown[],
}));
vi.mock("livekit-client", () => ({
  Room: class {
    constructor(options: unknown) {
      fixture.options.push(options);
    }
    connect = fixture.connect;
    disconnect = fixture.disconnect;
  },
  LocalVideoTrack: class {},
  RoomEvent: {},
  Track: {},
}));

function grant(): MediaGrant {
  const id = "11111111-1111-4111-8111-111111111111";
  return {
    id,
    attempt_id: "22222222-2222-4222-8222-222222222222",
    purpose: "invigilator",
    expires_at: new Date(Date.now() + 30000).toISOString(),
    status: "ISSUED",
    signaling_path: `/api/v1/media/grants/${id}/rtc`,
    can_publish: false,
    can_subscribe: true,
    allowed_sources: [],
    coverage: "NOT_ANALYZED",
    recording: "NOT_IMPLEMENTED",
  };
}
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  fixture.connect.mockClear();
  fixture.disconnect.mockClear();
  fixture.options.length = 0;
});

it("uses CSRF-safe typed grant/release commands without a bearer", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic-csrf" },
  });
  const post = vi
    .spyOn(httpClient, "post")
    .mockResolvedValue({ data: grant() });
  const remove = vi.spyOn(httpClient, "delete").mockResolvedValue({});
  const body = { command_id: grant().id, purpose: "invigilator" as const };
  await issueMediaGrant("opaque/id", body);
  await releaseMediaGrant("opaque/id");
  expect(post).toHaveBeenCalledWith(
    "/media/attempts/opaque%2Fid/grants",
    body,
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
  expect(remove).toHaveBeenCalledWith("/media/grants/opaque%2Fid", {
    headers: { "X-CSRF-Token": "synthetic-csrf" },
  });
});

it("constructs only same-origin signaling with a non-credential marker and bounded defaults", async () => {
  const item = grant();
  await connectMedia(item, true);
  expect(fixture.connect).toHaveBeenCalledWith(
    `ws://${window.location.host}/api/v1/media/grants/${item.id}`,
    "cookie-authenticated",
    {
      autoSubscribe: true,
      rtcConfig: { iceTransportPolicy: "relay" },
      maxRetries: 1,
      websocketTimeout: 5000,
      peerConnectionTimeout: 5000,
    },
  );
  expect(fixture.options).toEqual([
    expect.objectContaining({
      singlePeerConnection: false,
      adaptiveStream: true,
    }),
  ]);
});

it.each([
  { signaling_path: "https://other.invalid/rtc" },
  {
    signaling_path:
      "/api/v1/media/grants/11111111-1111-4111-8111-111111111111/rtc?access_token=x",
  },
  { status: "REVOKED" as const },
  { expires_at: "not-a-time" },
  { expires_at: new Date(0).toISOString() },
  { id: "other/id" },
])(
  "rejects forged/expired media descriptors before SDK connect: %j",
  async (change) => {
    await expect(connectMedia({ ...grant(), ...change })).rejects.toThrow(
      "Media grant is unavailable",
    );
    expect(fixture.connect).not.toHaveBeenCalled();
  },
);

it("stops SDK resources on connection failure", async () => {
  fixture.connect.mockRejectedValueOnce(
    new Error("synthetic transport unavailable"),
  );
  await expect(connectMedia(grant())).rejects.toThrow(
    "synthetic transport unavailable",
  );
  expect(fixture.disconnect).toHaveBeenCalledOnce();
});

it("rejects a hanging SDK connect at the bounded deadline and releases resources", async () => {
  vi.useFakeTimers();
  fixture.connect.mockImplementationOnce(() => new Promise(() => {}));
  const connecting = connectMedia(grant());
  const rejected = expect(connecting).rejects.toThrow(
    "Media connection timed out",
  );
  await vi.advanceTimersByTimeAsync(8000);
  await rejected;
  expect(fixture.disconnect).toHaveBeenCalledOnce();
  expect(vi.getTimerCount()).toBe(0);
});
