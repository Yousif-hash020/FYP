import { Room } from "livekit-client";
export {
  LocalAudioTrack,
  LocalVideoTrack,
  RoomEvent,
  Track,
} from "livekit-client";
import type { components } from "./generated/api";
import { httpClient } from "./httpClient";

export type MediaGrant = components["schemas"]["MediaGrant"];
export type MediaGrantRequest = components["schemas"]["MediaGrantRequest"];

async function csrf() {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return { "X-CSRF-Token": data.csrf_token };
}

export async function issueMediaGrant(
  attemptId: string,
  body: MediaGrantRequest,
): Promise<MediaGrant> {
  return (
    await httpClient.post<MediaGrant>(
      `/media/attempts/${encodeURIComponent(attemptId)}/grants`,
      body,
      { headers: await csrf() },
    )
  ).data;
}

export async function releaseMediaGrant(id: string): Promise<void> {
  await httpClient.delete(`/media/grants/${encodeURIComponent(id)}`, {
    headers: await csrf(),
  });
}

export async function connectMedia(
  grant: MediaGrant,
  relayOnly = false,
  preserveUserTracks = false,
): Promise<Room> {
  const uuid = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}";
  const expiresAt = Date.parse(grant.expires_at);
  if (
    !new RegExp(`^${uuid}$`).test(grant.id) ||
    grant.signaling_path !== `/api/v1/media/grants/${grant.id}/rtc` ||
    grant.status !== "ISSUED" ||
    !Number.isFinite(expiresAt) ||
    expiresAt <= Date.now()
  ) {
    throw new Error("Media grant is unavailable");
  }
  const url = new URL(
    grant.signaling_path.slice(0, -4),
    window.location.origin,
  );
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  const room = new Room({
    // Capture owns native tracks across bounded recovery. Ordinary callers keep
    // the SDK default cleanup; capture still stops every owned track itself.
    stopLocalTrackOnUnpublish: !preserveUserTracks,
    singlePeerConnection: false,
    adaptiveStream: true,
    dynacast: true,
    publishDefaults: {
      videoCodec: "vp8",
      videoEncoding: { maxBitrate: 500000, maxFramerate: 10 },
    },
  });
  // A rejected capability must never drive an unbounded SDK fallback/retry loop.
  let timeout: number | undefined;
  const deadline = new Promise<never>((_, reject) => {
    timeout = window.setTimeout(
      () => reject(new Error("Media connection timed out")),
      8000,
    );
  });
  try {
    // NOT a credential/JWT. Pinned build transform removes SDK bearer-query writes;
    // current session cookie + exact Origin authorize the gateway, never this marker.
    await Promise.race([
      deadline,
      room.connect(url.toString(), "cookie-authenticated", {
        autoSubscribe: grant.can_subscribe,
        rtcConfig: relayOnly ? { iceTransportPolicy: "relay" } : {},
        maxRetries: 1,
        websocketTimeout: 5000,
        peerConnectionTimeout: 5000,
      }),
    ]);
    return room;
  } catch (error) {
    await room.disconnect();
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}
