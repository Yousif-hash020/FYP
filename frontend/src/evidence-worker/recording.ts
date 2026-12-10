import { Room, RoomEvent, Track, type RemoteTrack } from "livekit-client";

declare global {
  interface Window {
    recordingOutcome?: "COMPLETE" | "PARTIAL" | "FAILED";
    recordingPhase?:
      "PLAN" | "CONNECT" | "TRACK" | "CODEC" | "RECORD" | "UPLOAD";
  }
}

// This page runs only in the private worker's disposable browser. It never
// requests physical camera, microphone or display permissions.
async function record() {
  window.recordingPhase = "PLAN";
  const path = window.location.pathname;
  const planResponse = await fetch(`${path}/plan`);
  if (!planResponse.ok) throw new Error("Recording authority unavailable");
  const plan = (await planResponse.json()) as {
    source: "camera" | "screen_share";
    deadline: string;
  };
  if (!["camera", "screen_share"].includes(plan.source))
    throw new Error("Video source required");
  const source = {
    camera: Track.Source.Camera,
    screen_share: Track.Source.ScreenShare,
  }[plan.source];
  const deadline = Date.parse(plan.deadline) - 600;
  const room = new Room({
    adaptiveStream: false,
    singlePeerConnection: false,
    reconnectPolicy: { nextRetryDelayInMs: () => null },
  });
  let timer: ReturnType<typeof setTimeout> | undefined;
  let media: MediaRecorder | undefined;
  let video: HTMLVideoElement | undefined;
  let endedEarly = false;
  try {
    const track = new Promise<RemoteTrack>((resolve, reject) => {
      room.on(RoomEvent.TrackSubscribed, (remote, publication) => {
        if (publication.source === source && remote.kind === Track.Kind.Video)
          resolve(remote);
        else {
          publication.setSubscribed(false);
          remote.detach();
          remote.mediaStreamTrack.stop();
        }
      });
      timer = setTimeout(() => reject(new Error("Source unavailable")), 8000);
    });
    const signal = new URL(path, window.location.origin);
    signal.protocol = signal.protocol === "https:" ? "wss:" : "ws:";
    const subscribeVideo = () => {
      for (const participant of room.remoteParticipants.values()) {
        for (const publication of participant.trackPublications.values()) {
          const allowed =
            publication.kind === Track.Kind.Video &&
            publication.source === source;
          if (publication.isSubscribed !== allowed)
            publication.setSubscribed(allowed);
        }
      }
    };
    room.on(RoomEvent.TrackPublished, subscribeVideo);
    window.recordingPhase = "CONNECT";
    await room.connect(signal.toString(), "cookie-authenticated", {
      autoSubscribe: false,
      maxRetries: 0,
      websocketTimeout: 5000,
      peerConnectionTimeout: 5000,
    });
    subscribeVideo();
    window.recordingPhase = "TRACK";
    const remote = await track;
    if (timer) clearTimeout(timer);
    if (Date.now() + 1000 >= deadline)
      throw new Error("Recording window ended");
    if (remote.kind === Track.Kind.Video) {
      video = document.createElement("video");
      video.muted = true;
      video.autoplay = true;
      remote.attach(video);
      document.body.append(video);
      await video.play();
    }
    window.recordingPhase = "CODEC";
    const mimeType = "video/webm;codecs=vp8";
    if (
      remote.kind !== Track.Kind.Video ||
      remote.mediaStreamTrack.kind !== "video"
    )
      throw new Error("Recording requires a video track");
    if (!MediaRecorder.isTypeSupported(mimeType))
      throw new Error("Codec unavailable");
    media = new MediaRecorder(new MediaStream([remote.mediaStreamTrack]), {
      mimeType,
      videoBitsPerSecond: 512000,
    });
    const chunks: Blob[] = [];
    const capturedAt = new Date().toISOString();
    const began = performance.now();
    const complete = new Promise<void>((resolve, reject) => {
      media!.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      media!.onstop = () => resolve();
      media!.onerror = () => reject(new Error("Recorder failed"));
      room.once(RoomEvent.Disconnected, () => {
        if (media?.state === "recording") {
          endedEarly = true;
          media.stop();
        }
      });
      remote.mediaStreamTrack.addEventListener(
        "ended",
        () => {
          if (media?.state === "recording") {
            endedEarly = true;
            media.stop();
          }
        },
        { once: true },
      );
    });
    window.recordingPhase = "RECORD";
    media.start();
    timer = setTimeout(
      () => {
        if (media?.state === "recording") media.stop();
      },
      Math.max(0, deadline - Date.now()),
    );
    await complete;
    const elapsed = Math.floor(performance.now() - began);
    const blob = new Blob(chunks, { type: mimeType });
    if (!blob.size || blob.size > 16 * 1024 * 1024 || elapsed < 500) {
      throw new Error("Recording size or duration invalid");
    }
    window.recordingPhase = "UPLOAD";
    const response = await fetch(`${path}/segment`, {
      method: "POST",
      body: blob,
      headers: { "X-Captured-At": capturedAt, "X-Elapsed-Ms": String(elapsed) },
    });
    if (!response.ok) throw new Error("Private evidence commit failed");
    window.recordingOutcome = endedEarly ? "PARTIAL" : "COMPLETE";
  } finally {
    if (timer) clearTimeout(timer);
    if (media?.state === "recording") media.stop();
    await room.disconnect();
    video?.remove();
  }
}

record().catch(() => {
  window.recordingOutcome = "FAILED";
});
