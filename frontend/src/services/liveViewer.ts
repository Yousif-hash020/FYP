import { isAxiosError } from "axios";
import type { RemoteTrack } from "livekit-client";
import type { MediaGrant } from "./mediaTransport";

export type ViewerSource = "camera" | "screen_share";
export type ViewerTrack = {
  id: string;
  source: ViewerSource;
  muted: boolean;
  subscribed: boolean;
  streamState: string;
  track?: RemoteTrack;
};
export type ViewerSnapshot = {
  state: "OFF" | "CONNECTING" | "LIVE" | "RECONNECTING" | "STOPPED" | "DENIED";
  message: string;
  quality: string;
  tracks: ViewerTrack[];
};
export interface ViewerRoom {
  snapshot(): Pick<ViewerSnapshot, "quality" | "tracks">;
  watch(change: () => void, loss: () => void): () => void;
  bandwidth(low: boolean): void;
  disconnect(): Promise<void>;
}
export interface ViewerDependencies {
  grant(attemptId: string, commandId: string): Promise<MediaGrant>;
  release(id: string): Promise<void>;
  connect(grant: MediaGrant): Promise<ViewerRoom>;
  now(): number;
}

export function browserViewerDependencies(): ViewerDependencies {
  return {
    now: Date.now,
    async grant(attemptId, commandId) {
      const sdk = await import("./mediaTransport");
      return sdk.issueMediaGrant(attemptId, {
        command_id: commandId,
        purpose: "invigilator",
      });
    },
    async release(id) {
      const sdk = await import("./mediaTransport");
      await sdk.releaseMediaGrant(id);
    },
    async connect(grant) {
      const sdk = await import("./mediaTransport");
      const { VideoQuality } = await import("livekit-client");
      const room = await sdk.connectMedia(grant, false, false, false);
      const videoSource = (source: string, kind: string) =>
        kind === sdk.Track.Kind.Video &&
        (source === sdk.Track.Source.Camera ||
          source === sdk.Track.Source.ScreenShare);
      const synchronizeSubscriptions = () => {
        for (const participant of room.remoteParticipants.values()) {
          for (const publication of participant.trackPublications.values()) {
            const permitted = videoSource(publication.source, publication.kind);
            if (publication.isSubscribed !== permitted)
              publication.setSubscribed(permitted);
            if (!permitted) {
              publication.track?.detach();
              publication.track?.mediaStreamTrack.stop();
            }
          }
        }
      };
      synchronizeSubscriptions();
      const publications = () =>
        [...room.remoteParticipants.values()].flatMap((p) =>
          [...p.trackPublications.values()].filter((pub) =>
            videoSource(pub.source, pub.kind),
          ),
        );
      return {
        snapshot() {
          const participants = [...room.remoteParticipants.values()];
          const quality = participants.length
            ? participants.map((p) => p.connectionQuality).join(", ")
            : "No publisher";
          return {
            quality,
            tracks: publications().map((pub) => ({
              id: pub.trackSid,
              source: pub.source as ViewerSource,
              muted: pub.isMuted,
              subscribed: pub.isSubscribed,
              streamState: pub.track?.streamState ?? "waiting",
              track: pub.track,
            })),
          };
        },
        watch(change, loss) {
          const events = [
            sdk.RoomEvent.ParticipantConnected,
            sdk.RoomEvent.ParticipantDisconnected,
            sdk.RoomEvent.TrackPublished,
            sdk.RoomEvent.TrackUnpublished,
            sdk.RoomEvent.TrackSubscribed,
            sdk.RoomEvent.TrackUnsubscribed,
            sdk.RoomEvent.TrackMuted,
            sdk.RoomEvent.TrackUnmuted,
            sdk.RoomEvent.TrackStreamStateChanged,
            sdk.RoomEvent.ConnectionQualityChanged,
            sdk.RoomEvent.TrackSubscriptionFailed,
          ];
          const changed = () => {
            synchronizeSubscriptions();
            change();
          };
          for (const event of events) room.on(event, changed);
          room.on(sdk.RoomEvent.Disconnected, loss);
          return () => {
            for (const event of events) room.off(event, changed);
            room.off(sdk.RoomEvent.Disconnected, loss);
          };
        },
        bandwidth(low) {
          for (const pub of publications()) {
            if (pub.kind === sdk.Track.Kind.Video) {
              pub.setVideoQuality(low ? VideoQuality.LOW : VideoQuality.HIGH);
              pub.setVideoFPS(low ? 5 : 15);
            }
          }
        },
        async disconnect() {
          await room.disconnect();
        },
      };
    },
  };
}

const empty = (): ViewerSnapshot => ({
  state: "OFF",
  message: "Select an active assigned attempt to view.",
  quality: "Unknown",
  tracks: [],
});

/** One private attempt room; no acquisition or publication of staff media. */
export class LiveViewer {
  private value = empty();
  private listeners = new Set<(value: ViewerSnapshot) => void>();
  private room?: ViewerRoom;
  private grant?: MediaGrant;
  private unwatch?: () => void;
  private timer?: ReturnType<typeof setTimeout>;
  private epoch = 0;
  private busy = false;
  private started = false;
  private low = true;
  private losses: number[] = [];

  constructor(
    private attemptId: string,
    private deps: ViewerDependencies,
  ) {}

  subscribe(listener: (value: ViewerSnapshot) => void) {
    this.listeners.add(listener);
    listener(this.value);
    return () => {
      this.listeners.delete(listener);
    };
  }

  private emit(state: ViewerSnapshot["state"], message: string) {
    this.value = {
      state,
      message,
      ...(state === "LIVE" && this.room
        ? this.room.snapshot()
        : { quality: "Unknown", tracks: [] }),
    };
    for (const listener of this.listeners) listener(this.value);
  }

  setLowBandwidth(low: boolean) {
    this.low = low;
    this.room?.bandwidth(low);
  }

  async start() {
    if (this.started) return;
    this.started = true;
    this.losses = [];
    await this.establish(++this.epoch);
  }

  private async release(room?: ViewerRoom, grant?: MediaGrant) {
    try {
      await room?.disconnect();
    } catch {
      /* Server guard still removes the bounded grant. */
    }
    if (grant) {
      try {
        await this.deps.release(grant.id);
      } catch {
        /* Original grant expiry remains authoritative. */
      }
    }
  }

  private async close() {
    clearTimeout(this.timer);
    this.unwatch?.();
    this.unwatch = undefined;
    const room = this.room,
      grant = this.grant;
    this.room = undefined;
    this.grant = undefined;
    await this.release(room, grant);
  }

  private async establish(epoch: number) {
    if (this.busy || epoch !== this.epoch || !this.started) return;
    this.busy = true;
    this.emit(
      this.value.state === "OFF" ? "CONNECTING" : "RECONNECTING",
      "Checking assigned live access…",
    );
    await this.close();
    let command = crypto.randomUUID();
    try {
      for (
        let retry = 0;
        retry < 3 && epoch === this.epoch && this.started;
        retry++
      ) {
        let grant: MediaGrant | undefined, room: ViewerRoom | undefined;
        try {
          grant = await this.deps.grant(this.attemptId, command);
          if (epoch !== this.epoch || !this.started) {
            await this.release(undefined, grant);
            return;
          }
          if (
            grant.attempt_id !== this.attemptId ||
            grant.purpose !== "invigilator" ||
            grant.can_publish ||
            !grant.can_subscribe ||
            grant.allowed_sources.length !== 0
          ) {
            await this.release(undefined, grant);
            this.started = false;
            this.emit("DENIED", "Live viewer capability is unavailable.");
            return;
          }
          room = await this.deps.connect(grant);
          const remaining = Date.parse(grant.expires_at) - this.deps.now();
          if (epoch !== this.epoch || !this.started) {
            await this.release(room, grant);
            return;
          }
          if (!Number.isFinite(remaining) || remaining <= 0)
            throw new Error("Grant expired");
          this.room = room;
          this.grant = grant;
          this.unwatch = room.watch(
            () => {
              room!.bandwidth(this.low);
              this.emit("LIVE", "Live media; no AI analysis or recording.");
            },
            () => {
              const now = this.deps.now();
              this.losses = this.losses.filter((at) => now - at < 60000);
              this.losses.push(now);
              if (this.losses.length > 3) {
                this.started = false;
                this.emit(
                  "STOPPED",
                  "Repeated connection loss. Close the viewer and select View to retry.",
                );
                void this.close();
              } else {
                // Defer until a synchronous disconnect callback has unwound.
                this.emit(
                  "RECONNECTING",
                  "Connection lost; rechecking assigned access.",
                );
                clearTimeout(this.timer);
                this.timer = setTimeout(() => {
                  void this.establish(epoch);
                }, 0);
              }
            },
          );
          room.bandwidth(this.low);
          this.emit("LIVE", "Live media; no AI analysis or recording.");
          this.timer = setTimeout(
            () => {
              void this.establish(epoch);
            },
            Math.max(0, remaining - 7000),
          );
          return;
        } catch (error) {
          await this.release(room, grant);
          if (epoch !== this.epoch || !this.started) return;
          // A lost response may already have committed; keep its command until a
          // known grant is released. Terminal authority failures never reconnect.
          if (grant) command = crypto.randomUUID();
          if (
            isAxiosError(error) &&
            [400, 401, 403, 404, 409, 422].includes(error.response?.status ?? 0)
          ) {
            this.started = false;
            this.emit("DENIED", "Live access ended or is no longer assigned.");
            return;
          }
        }
      }
      if (epoch === this.epoch && this.started) {
        this.started = false;
        this.emit(
          "STOPPED",
          "Connection failed after three attempts. Select View to retry.",
        );
      }
    } finally {
      this.busy = false;
    }
  }

  async stop() {
    this.started = false;
    this.epoch += 1;
    this.emit("STOPPED", "Live viewer stopped.");
    await this.close();
  }
}
