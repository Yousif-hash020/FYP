import { AxiosError } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  LiveViewer,
  type ViewerDependencies,
  type ViewerRoom,
  type ViewerSnapshot,
} from "./liveViewer";
import type { MediaGrant } from "./mediaTransport";

const attempt = "2bda1914-2e72-42c5-9405-24e7ceaf51aa";
const grant = (): MediaGrant => ({
  id: crypto.randomUUID(),
  attempt_id: attempt,
  purpose: "invigilator",
  expires_at: new Date(Date.now() + 30000).toISOString(),
  status: "ISSUED",
  signaling_path: "/api/v1/media/grants/test/rtc",
  can_publish: false,
  can_subscribe: true,
  allowed_sources: [],
  coverage: "NOT_ANALYZED",
  recording: "NOT_IMPLEMENTED",
});
const authorityError = () =>
  new AxiosError("Denied", "ERR_BAD_REQUEST", undefined, undefined, {
    status: 403,
    statusText: "Forbidden",
    data: { code: "AUTHORIZATION_DENIED" },
    headers: {},
    config: { headers: {} } as never,
  });

function fixture() {
  let lost = () => {};
  const room: ViewerRoom = {
    snapshot: vi.fn(() => ({ quality: "good", tracks: [] })),
    watch: vi.fn((_change, loss) => {
      lost = loss;
      return vi.fn();
    }),
    bandwidth: vi.fn(),
    disconnect: vi.fn(async () => {}),
  };
  const deps: ViewerDependencies = {
    grant: vi.fn(async () => grant()),
    release: vi.fn(async () => {}),
    connect: vi.fn(async () => room),
    now: Date.now,
  };
  const viewer = new LiveViewer(attempt, deps);
  let snapshot: ViewerSnapshot | undefined;
  viewer.subscribe((value) => {
    snapshot = value;
  });
  return { deps, room, viewer, snapshot: () => snapshot!, loss: () => lost() };
}

describe("private assigned live viewer", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("opens a subscribe-only viewer, changes bandwidth and disposes its room/grant", async () => {
    const f = fixture();
    await f.viewer.start();
    expect(f.deps.grant).toHaveBeenCalledWith(attempt, expect.any(String));
    expect(f.snapshot().state).toBe("LIVE");
    expect(f.room.bandwidth).toHaveBeenLastCalledWith(true);
    f.viewer.setLowBandwidth(false);
    expect(f.room.bandwidth).toHaveBeenLastCalledWith(false);
    await f.viewer.stop();
    expect(f.room.disconnect).toHaveBeenCalledTimes(1);
    expect(f.deps.release).toHaveBeenCalledTimes(1);
    expect(f.snapshot().tracks).toEqual([]);
    await vi.advanceTimersByTimeAsync(60000);
    expect(f.deps.grant).toHaveBeenCalledTimes(1);
  });

  it("rejects publisher capabilities and does not connect", async () => {
    const f = fixture();
    vi.mocked(f.deps.grant).mockResolvedValue({
      ...grant(),
      purpose: "student",
      can_publish: true,
    });
    await f.viewer.start();
    expect(f.snapshot().state).toBe("DENIED");
    expect(f.deps.connect).not.toHaveBeenCalled();
    expect(f.deps.release).toHaveBeenCalledTimes(1);
  });

  it("rejects a grant for another attempt before joining its room", async () => {
    const f = fixture();
    vi.mocked(f.deps.grant).mockResolvedValue({
      ...grant(),
      attempt_id: crypto.randomUUID(),
    });
    await f.viewer.start();
    expect(f.snapshot().state).toBe("DENIED");
    expect(f.deps.connect).not.toHaveBeenCalled();
    expect(f.deps.release).toHaveBeenCalledTimes(1);
  });

  it("rechecks assignment after loss and removes all tracks on revocation", async () => {
    const f = fixture();
    await f.viewer.start();
    vi.mocked(f.deps.grant).mockRejectedValue(authorityError());
    f.loss();
    await vi.advanceTimersByTimeAsync(0);
    expect(f.snapshot().state).toBe("DENIED");
    expect(f.snapshot().tracks).toEqual([]);
    expect(f.room.disconnect).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(60000);
    expect(f.deps.grant).toHaveBeenCalledTimes(2);
  });

  it("bounds transient connection failures and uses a new command after each known release", async () => {
    const f = fixture();
    vi.mocked(f.deps.connect).mockRejectedValue(new Error("Connection lost"));
    await f.viewer.start();
    expect(f.snapshot().state).toBe("STOPPED");
    expect(f.deps.grant).toHaveBeenCalledTimes(3);
    expect(
      new Set(vi.mocked(f.deps.grant).mock.calls.map((call) => call[1])).size,
    ).toBe(3);
    expect(f.deps.release).toHaveBeenCalledTimes(3);
  });

  it("reuses the idempotency command after a lost issuance response", async () => {
    const f = fixture();
    vi.mocked(f.deps.grant).mockRejectedValueOnce(new Error("Response lost"));
    await f.viewer.start();
    expect(f.snapshot().state).toBe("LIVE");
    const calls = vi.mocked(f.deps.grant).mock.calls;
    expect(calls[1][1]).toBe(calls[0][1]);
    await f.viewer.stop();
  });

  it("stops repeated successful reconnects instead of looping indefinitely", async () => {
    const f = fixture();
    await f.viewer.start();
    for (let i = 0; i < 4; i++) {
      f.loss();
      await vi.advanceTimersByTimeAsync(0);
    }
    expect(f.snapshot().state).toBe("STOPPED");
    expect(f.deps.grant).toHaveBeenCalledTimes(4);
    await vi.advanceTimersByTimeAsync(60000);
    expect(f.deps.grant).toHaveBeenCalledTimes(4);
  });

  it("renews before original expiry and releases a connection completing after stop", async () => {
    const f = fixture();
    await f.viewer.start();
    await vi.advanceTimersByTimeAsync(23000);
    expect(f.deps.grant).toHaveBeenCalledTimes(2);
    expect(f.room.disconnect).toHaveBeenCalledTimes(1);
    await f.viewer.stop();

    const late = fixture();
    let resolve: (room: ViewerRoom) => void = () => {};
    vi.mocked(late.deps.connect).mockImplementation(
      () =>
        new Promise((r) => {
          resolve = r;
        }),
    );
    const opening = late.viewer.start();
    await vi.advanceTimersByTimeAsync(0);
    await late.viewer.stop();
    resolve(late.room);
    await opening;
    expect(late.snapshot().state).toBe("STOPPED");
    expect(late.room.disconnect).toHaveBeenCalledTimes(1);
    expect(late.deps.release).toHaveBeenCalledTimes(1);
  });
});
