import type { Attempt } from "./attemptService";
import type {
  issueMediaGrant,
  releaseMediaGrant,
  MediaGrant,
} from "./mediaTransport";

export type CaptureSource = "camera" | "microphone" | "screen_share";
export type SourceState =
  | "OFF"
  | "REQUESTING"
  | "PREVIEW"
  | "PUBLISHING"
  | "MUTED"
  | "DENIED"
  | "UNAVAILABLE";
export type CaptureSnapshot = {
  sources: Record<CaptureSource, SourceState>;
  streams: Partial<Record<CaptureSource, MediaStream>>;
  transport: "OFF" | "CONNECTING" | "LIVE" | "RECOVERING" | "STOPPED";
  message: string;
};
export interface CaptureRoom {
  publish(source: CaptureSource, track: MediaStreamTrack): Promise<void>;
  muteMicrophone(track: MediaStreamTrack, muted: boolean): Promise<void>;
  unpublish(track: MediaStreamTrack): Promise<void>;
  disconnect(): Promise<void>;
  watchLoss(callback: () => void): () => void;
}
export interface CaptureDependencies {
  devices: Pick<
    MediaDevices,
    "getUserMedia" | "getDisplayMedia" | "enumerateDevices"
  >;
  grant: typeof issueMediaGrant;
  release: typeof releaseMediaGrant;
  connect(grant: MediaGrant): Promise<CaptureRoom>;
  now(): number;
}
export type CaptureContext = {
  attempt: Attempt;
  deviceId: string;
  ownedLease: boolean;
};
const sources: CaptureSource[] = ["camera", "microphone", "screen_share"];
const off = (): CaptureSnapshot => ({
  sources: { camera: "OFF", microphone: "OFF", screen_share: "OFF" },
  streams: {},
  transport: "OFF",
  message: "Capture starts only when you choose a source.",
});

export function captureAllowed(context: CaptureContext, source: CaptureSource) {
  const a = context.attempt;
  return (
    context.ownedLease &&
    a.effective_state === "ACTIVE" &&
    a.acknowledgement_current &&
    a.path === "standard" &&
    (source === "camera"
      ? a.exam.policy.camera_required
      : source === "microphone"
        ? a.exam.policy.microphone_required
        : a.exam.policy.screen_required)
  );
}

export function browserCaptureDependencies(): CaptureDependencies {
  return {
    devices: navigator.mediaDevices,
    async grant(...args) {
      // Load the SDK before issuing the short-lived grant, only after a source
      // was explicitly acquired. Ordinary application navigation needs no SDK.
      const { issueMediaGrant } = await import("./mediaTransport");
      return issueMediaGrant(...args);
    },
    async release(...args) {
      const { releaseMediaGrant } = await import("./mediaTransport");
      return releaseMediaGrant(...args);
    },
    now: Date.now,
    async connect(grant) {
      const { connectMedia, Track, RoomEvent, LocalAudioTrack } =
        await import("./mediaTransport");
      const room = await connectMedia(grant, false, true);
      const microphones = new Map<
        MediaStreamTrack,
        InstanceType<typeof LocalAudioTrack>
      >();
      return {
        async publish(source, track) {
          const kind =
            source === "camera"
              ? Track.Source.Camera
              : source === "microphone"
                ? Track.Source.Microphone
                : Track.Source.ScreenShare;
          if (source === "microphone") {
            // SDK wrapping resets raw track.enabled. Capture the user's intent
            // first and mute the user-owned SDK track before any publication.
            const muted = !track.enabled;
            const audio = new LocalAudioTrack(track, undefined, true);
            microphones.set(track, audio);
            if (muted) await audio.mute();
            await room.localParticipant.publishTrack(audio, { source: kind });
          } else {
            await room.localParticipant.publishTrack(track, { source: kind });
          }
        },
        async muteMicrophone(track, muted) {
          const audio = microphones.get(track);
          if (audio) await (muted ? audio.mute() : audio.unmute());
        },
        async unpublish(track) {
          await room.localParticipant.unpublishTrack(
            microphones.get(track) ?? track,
            false,
          );
          microphones.delete(track);
        },
        async disconnect() {
          await room.disconnect(false);
          microphones.clear();
        },
        watchLoss(callback) {
          // Take ownership of recovery before the SDK's automatic reconnect loop.
          room.on(RoomEvent.Reconnecting, callback);
          room.on(RoomEvent.SignalReconnecting, callback);
          room.on(RoomEvent.Disconnected, callback);
          return () => {
            room.off(RoomEvent.Reconnecting, callback);
            room.off(RoomEvent.SignalReconnecting, callback);
            room.off(RoomEvent.Disconnected, callback);
          };
        },
      };
    },
  };
}

function denied(error: unknown) {
  const status = (error as { response?: { status?: number } })?.response
    ?.status;
  return (
    status !== undefined && [400, 401, 403, 404, 409, 410, 422].includes(status)
  );
}
class IneligibleGrant extends Error {}

/** Owns only explicitly acquired browser tracks; no storage, recording or inference. */
export class StudentCapture {
  private state = off();
  private context?: CaptureContext;
  private epoch = 0;
  private requests: Record<CaptureSource, number> = {
    camera: 0,
    microphone: 0,
    screen_share: 0,
  };
  private room?: CaptureRoom;
  private grant?: MediaGrant;
  private unwatch?: () => void;
  private published = new Set<MediaStreamTrack>();
  private renewal?: ReturnType<typeof setTimeout>;
  private expiry?: ReturnType<typeof setTimeout>;
  private deadline?: ReturnType<typeof setTimeout>;
  private retryTimer?: ReturnType<typeof setTimeout>;
  private cancelRetry?: () => void;
  private job?: Promise<void>;
  private serverOffset = 0;
  private losses: number[] = [];
  private lossDuringJob = false;
  private microphoneMuted = false;

  constructor(
    private deps: CaptureDependencies,
    private notify: (snapshot: CaptureSnapshot) => void,
  ) {}

  snapshot() {
    return {
      ...this.state,
      sources: { ...this.state.sources },
      streams: { ...this.state.streams },
    };
  }
  private emit() {
    this.notify(this.snapshot());
  }
  private clock() {
    return this.deps.now() + this.serverOffset;
  }
  private hasTracks() {
    return Object.values(this.state.streams).some(Boolean);
  }
  private key(c: CaptureContext) {
    const a = c.attempt;
    return [
      a.id,
      c.deviceId,
      c.ownedLease,
      a.effective_state,
      a.lease_generation,
      a.current_policy_version,
      a.acknowledgement_current,
      a.path,
      a.exam.end_at,
      a.exam.policy.camera_required,
      a.exam.policy.microphone_required,
      a.exam.policy.screen_required,
    ].join("|");
  }

  configure(context: CaptureContext) {
    if (this.context && this.key(this.context) !== this.key(context))
      void this.stopAll(
        "Attempt, lease or policy changed. Choose sources again after eligibility is restored.",
      );
    this.context = context;
    this.serverOffset =
      Date.parse(context.attempt.server_time) - this.deps.now();
    this.armDeadline();
  }

  private armDeadline() {
    clearTimeout(this.deadline);
    const remaining =
      Date.parse(this.context?.attempt.exam.end_at ?? "") - this.clock();
    if (!Number.isFinite(remaining) || remaining <= 0) {
      void this.stopAll("The exam deadline has passed.");
      return;
    }
    this.deadline = setTimeout(
      () => void this.stopAll("The exam deadline has passed."),
      Math.min(remaining, 2147483647),
    );
  }

  async devices() {
    if (!this.deps.devices?.enumerateDevices) return [];
    return (await this.deps.devices.enumerateDevices()).filter((d) =>
      ["videoinput", "audioinput"].includes(d.kind),
    );
  }

  async start(source: CaptureSource, deviceId?: string) {
    const context = this.context;
    if (
      !context ||
      !captureAllowed(context, source) ||
      this.clock() >= Date.parse(context.attempt.exam.end_at)
    ) {
      this.state.message =
        "This source is not eligible under the current attempt lease and policy.";
      this.emit();
      return;
    }
    if (
      this.state.streams[source] ||
      this.state.sources[source] === "REQUESTING"
    )
      return;
    this.armDeadline();
    const request = ++this.requests[source];
    const epoch = this.epoch;
    this.state.sources[source] = "REQUESTING";
    this.state.message =
      "Waiting for your browser choice. You can cancel capture here.";
    this.emit();
    let stream: MediaStream | undefined;
    try {
      // Invoke the native picker before any awaited work to retain user activation.
      const devices = this.deps.devices;
      if (!devices)
        throw new DOMException("Media devices unavailable", "NotFoundError");
      stream =
        source === "screen_share"
          ? await devices.getDisplayMedia({
              video: { frameRate: { ideal: 5, max: 10 } },
              audio: false,
            })
          : await devices.getUserMedia(
              source === "camera"
                ? {
                    video: {
                      ...(deviceId ? { deviceId: { exact: deviceId } } : {}),
                      width: { ideal: 640 },
                      height: { ideal: 480 },
                      frameRate: { ideal: 10, max: 15 },
                    },
                    audio: false,
                  }
                : {
                    video: false,
                    audio: {
                      ...(deviceId ? { deviceId: { exact: deviceId } } : {}),
                      echoCancellation: true,
                      noiseSuppression: true,
                      channelCount: 1,
                    },
                  },
            );
      if (epoch !== this.epoch || request !== this.requests[source]) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const track =
        source === "microphone"
          ? stream.getAudioTracks()[0]
          : stream.getVideoTracks()[0];
      if (!track || track.readyState === "ended")
        throw new DOMException("No usable track", "NotFoundError");
      // Never retain incidental screen audio or another unapproved track.
      stream
        .getTracks()
        .filter((t) => t !== track)
        .forEach((t) => {
          t.stop();
          stream!.removeTrack(t);
        });
      track.addEventListener("ended", () => void this.stop(source), {
        once: true,
      });
      this.state.streams[source] = stream;
      this.state.sources[source] = "PREVIEW";
      this.emit();
      await this.syncTransport();
    } catch (error) {
      if (epoch !== this.epoch || request !== this.requests[source]) {
        stream?.getTracks().forEach((t) => t.stop());
        return;
      }
      stream?.getTracks().forEach((t) => t.stop());
      delete this.state.streams[source];
      const name = (error as { name?: string })?.name;
      this.state.sources[source] = [
        "NotAllowedError",
        "SecurityError",
      ].includes(name ?? "")
        ? "DENIED"
        : "UNAVAILABLE";
      this.state.message =
        source === "screen_share"
          ? "Screen selection cancelled or unavailable. Choose Share screen to try again."
          : "Permission denied or device unavailable. Check browser/device settings, then choose the source again.";
      this.emit();
    }
  }

  muteMicrophone(muted: boolean) {
    const stream = this.state.streams.microphone;
    if (!stream) return;
    this.microphoneMuted = muted;
    stream.getAudioTracks().forEach((t) => {
      t.enabled = !muted;
      void this.room?.muteMicrophone(t, muted).catch(() => void this.recover());
    });
    this.state.sources.microphone = muted
      ? "MUTED"
      : this.published.has(stream.getAudioTracks()[0])
        ? "PUBLISHING"
        : "PREVIEW";
    this.emit();
  }

  async stop(source: CaptureSource) {
    if (source === "microphone") this.microphoneMuted = false;
    ++this.requests[source];
    const stream = this.state.streams[source];
    delete this.state.streams[source];
    this.state.sources[source] = "OFF";
    stream?.getTracks().forEach((t) => {
      t.stop();
      this.published.delete(t);
    });
    this.emit();
    if (!this.hasTracks()) {
      if (sources.some((s) => this.state.sources[s] === "REQUESTING")) {
        this.state.transport = "OFF";
        this.emit();
        await this.closeTransport();
        return;
      }
      await this.stopAll("Capture stopped. No device is retained.");
      return;
    }
    if (this.room && stream) {
      try {
        await Promise.all(
          stream.getTracks().map((t) => this.room!.unpublish(t)),
        );
      } catch {
        void this.recover();
      }
    }
  }

  private async closeTransport() {
    clearTimeout(this.renewal);
    clearTimeout(this.expiry);
    this.unwatch?.();
    this.unwatch = undefined;
    const room = this.room,
      grant = this.grant;
    this.room = undefined;
    this.grant = undefined;
    this.published.clear();
    await Promise.allSettled([
      room?.disconnect(),
      grant ? this.deps.release(grant.id) : undefined,
    ]);
  }

  async stopAll(message = "Capture stopped.") {
    this.microphoneMuted = false;
    ++this.epoch;
    this.lossDuringJob = false;
    sources.forEach((s) => ++this.requests[s]);
    clearTimeout(this.deadline);
    clearTimeout(this.retryTimer);
    this.cancelRetry?.();
    this.cancelRetry = undefined;
    Object.values(this.state.streams).forEach((s) =>
      s?.getTracks().forEach((t) => t.stop()),
    );
    this.state = { ...off(), transport: "STOPPED", message };
    this.emit();
    await this.closeTransport();
  }

  private delay(ms: number) {
    return new Promise<void>((resolve) => {
      this.cancelRetry = resolve;
      this.retryTimer = setTimeout(() => {
        this.cancelRetry = undefined;
        resolve();
      }, ms);
    });
  }

  private async syncTransport() {
    if (this.job) {
      await this.job;
      if (
        this.hasTracks() &&
        (!this.room ||
          Object.values(this.state.streams).some((s) =>
            s?.getTracks().some((t) => !this.published.has(t)),
          ))
      )
        await this.syncTransport();
      return;
    }
    const epoch = this.epoch;
    this.job = this.establish(epoch).finally(() => {
      this.job = undefined;
      if (this.lossDuringJob && epoch === this.epoch) {
        this.lossDuringJob = false;
        void this.recover();
      }
    });
    await this.job;
  }

  private async establish(epoch: number) {
    // Three total tries per recovery, capped by grant expiry and native-track cleanup.
    // A lost HTTP response can hide a committed grant. Retry that same command
    // so the server's idempotency check returns it instead of creating a conflict.
    let grantCommandId = crypto.randomUUID();
    for (let attempt = 0; attempt < 3; attempt++) {
      if (epoch !== this.epoch || !this.hasTracks()) return;
      const context = this.context;
      if (
        !context ||
        sources.some(
          (s) => this.state.streams[s] && !captureAllowed(context, s),
        ) ||
        this.clock() >= Date.parse(context.attempt.exam.end_at)
      ) {
        await this.stopAll("Capture eligibility ended.");
        return;
      }
      this.state.transport = attempt ? "RECOVERING" : "CONNECTING";
      this.state.message = attempt
        ? "Connection uncertain; retrying within the recovery budget."
        : "Connecting authorized media. Preview stays local until publication succeeds.";
      this.emit();
      let incomingGrant: MediaGrant | undefined,
        incomingRoom: CaptureRoom | undefined;
      try {
        if (!this.room) {
          incomingGrant = await this.deps.grant(context.attempt.id, {
            command_id: grantCommandId,
            purpose: "student",
            device_id: context.deviceId,
            lease_generation: context.attempt.lease_generation,
          });
          if (epoch !== this.epoch || !this.hasTracks()) {
            await this.deps.release(incomingGrant.id).catch(() => undefined);
            return;
          }
          const remaining = Date.parse(incomingGrant.expires_at) - this.clock();
          if (
            incomingGrant.attempt_id !== context.attempt.id ||
            incomingGrant.purpose !== "student" ||
            !incomingGrant.can_publish ||
            incomingGrant.can_subscribe ||
            incomingGrant.status !== "ISSUED" ||
            !Number.isFinite(remaining) ||
            remaining < 10000 ||
            remaining > 31000 ||
            sources.some(
              (s) =>
                this.state.streams[s] &&
                !incomingGrant!.allowed_sources.includes(s),
            )
          )
            throw new IneligibleGrant();
          incomingRoom = await this.deps.connect(incomingGrant);
          if (epoch !== this.epoch || !this.hasTracks()) {
            await Promise.allSettled([
              incomingRoom.disconnect(),
              this.deps.release(incomingGrant.id),
            ]);
            return;
          }
          this.room = incomingRoom;
          this.grant = incomingGrant;
          this.unwatch = this.room.watchLoss(() => void this.recover());
          const connectedRemaining =
            Date.parse(incomingGrant.expires_at) - this.clock();
          if (connectedRemaining <= 0) throw new IneligibleGrant();
          this.expiry = setTimeout(
            () =>
              void this.stopAll(
                "The media grant expired. Choose sources again.",
              ),
            connectedRemaining,
          );
          this.renewal = setTimeout(
            () => void this.rotate(epoch),
            Math.max(0, connectedRemaining - 10000),
          );
        }
        const room = this.room;
        for (const source of sources) {
          const stream = this.state.streams[source];
          if (!stream) continue;
          const track = stream.getTracks()[0];
          if (track.readyState === "ended") {
            await this.stop(source);
            if (epoch !== this.epoch) return;
            continue;
          }
          if (source === "microphone") track.enabled = !this.microphoneMuted;
          if (!this.published.has(track)) await room.publish(source, track);
          if (epoch !== this.epoch) return;
          if (
            stream !== this.state.streams[source] ||
            this.state.streams[source]?.getTracks()[0]?.readyState === "ended"
          ) {
            await room.unpublish(track);
            continue;
          }
          if (source === "microphone") {
            await room.muteMicrophone(track, this.microphoneMuted);
            if (epoch !== this.epoch) return;
            if (
              stream !== this.state.streams[source] ||
              this.state.streams[source]?.getTracks()[0]?.readyState === "ended"
            ) {
              await room.unpublish(track);
              continue;
            }
            track.enabled = !this.microphoneMuted;
          }
          this.published.add(track);
          this.state.sources[source] =
            source === "microphone" && this.microphoneMuted
              ? "MUTED"
              : "PUBLISHING";
        }
        this.state.transport = "LIVE";
        this.state.message =
          "Live media connected. No recording or AI analysis is configured.";
        this.emit();
        return;
      } catch (error) {
        const knownGrant = incomingGrant ?? this.grant;
        if (incomingRoom && incomingRoom !== this.room)
          await incomingRoom.disconnect().catch(() => undefined);
        if (incomingGrant && incomingGrant !== this.grant) {
          await this.deps.release(incomingGrant.id).catch(() => undefined);
        }
        await this.closeTransport();
        if (knownGrant) grantCommandId = crypto.randomUUID();
        if (epoch !== this.epoch) return;
        if (
          error instanceof IneligibleGrant ||
          denied(error) ||
          attempt === 2
        ) {
          await this.stopAll(
            denied(error) || error instanceof IneligibleGrant
              ? "Media authorization was denied. All capture stopped; refresh the attempt before retrying."
              : "Network recovery exhausted. All capture stopped; choose sources again when connected.",
          );
          return;
        }
        this.state.transport = "RECOVERING";
        this.state.message =
          "Media connection uncertain. Recovery is bounded; this is not misconduct.";
        this.emit();
        await this.delay(attempt === 0 ? 500 : 1500);
      }
    }
  }

  private async rotate(epoch: number) {
    if (epoch !== this.epoch || !this.hasTracks()) return;
    await this.closeTransport();
    if (epoch === this.epoch) await this.syncTransport();
  }
  private async recover() {
    if (!this.room || !this.hasTracks()) return;
    if (this.job) {
      this.lossDuringJob = true;
      return;
    }
    const now = this.deps.now();
    this.losses = this.losses.filter((t) => now - t < 60000);
    if (this.losses.length >= 3) {
      await this.stopAll(
        "Repeated connection losses. All capture stopped; choose sources again when stable.",
      );
      return;
    }
    this.losses.push(now);
    const epoch = this.epoch;
    this.state.transport = "RECOVERING";
    this.state.message = "Connection uncertain; attempting bounded recovery.";
    this.emit();
    await this.rotate(epoch);
  }
}
