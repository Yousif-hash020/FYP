import React from "react";
import { createRoot } from "react-dom/client";
import {
  Room,
  RoomEvent,
  Track,
  LocalVideoTrack,
  type RemoteTrack,
} from "livekit-client";
import {
  connectMedia,
  issueMediaGrant,
  releaseMediaGrant,
  type MediaGrant,
} from "../../src/services/mediaTransport";
import AIObservationPanel from "../../src/components/AIObservationPanel";

const query = new URLSearchParams(location.search);
const attempt = query.get("attempt")!;
const student = query.get("role") === "student";
let room: Room | undefined;
let grant: MediaGrant | undefined;
let camera: LocalVideoTrack | undefined;
let screen: LocalVideoTrack | undefined;
const sources: MediaStream[] = [];
const animations: number[] = [];
const events: string[] = [];
const remoteVideos = new Map<RemoteTrack, HTMLVideoElement>();
let status = "OFF";

function detach(track: RemoteTrack) {
  track.detach();
  remoteVideos.get(track)?.remove();
  remoteVideos.delete(track);
}

function attach(track: RemoteTrack) {
  if (track.kind !== Track.Kind.Video)
    throw new Error("Unexpected audio in video-only fixture");
  if (document.querySelector(`video[data-sid="${track.sid}"]`)) return;
  const video = track.attach() as HTMLVideoElement;
  video.dataset.sid = track.sid;
  video.dataset.source = track.source;
  video.autoplay = true;
  video.muted = true;
  video.style.cssText = "width:320px;height:205px;background:#111";
  remoteVideos.set(track, video);
  document.getElementById("videos")!.appendChild(video);
}

function synthetic(source: Track.Source, color: string) {
  const canvas = document.createElement("canvas");
  canvas.width = 320;
  canvas.height = 205;
  const ctx = canvas.getContext("2d")!;
  let tick = 0;
  function draw() {
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "white";
    ctx.fillRect((tick++ * 8) % 300, 20, 20, 20);
    ctx.fillText(`SYNTHETIC ${source} ${tick}`, 20, 100);
  }
  draw();
  animations.push(window.setInterval(draw, 100));
  const stream = canvas.captureStream(10);
  sources.push(stream);
  return new LocalVideoTrack(stream.getVideoTracks()[0]);
}

async function disconnect() {
  for (const timer of animations.splice(0)) clearInterval(timer);
  for (const source of sources.splice(0))
    for (const track of source.getTracks()) track.stop();
  if (room) await room.disconnect();
  if (grant) await releaseMediaGrant(grant.id);
  room = undefined;
  grant = undefined;
  camera = undefined;
  screen = undefined;
  document.querySelectorAll("video").forEach((element) => element.remove());
  remoteVideos.clear();
  status = "OFF";
}

async function connect() {
  await disconnect();
  grant = await issueMediaGrant(
    attempt,
    student
      ? {
          command_id: crypto.randomUUID(),
          purpose: "student",
          device_id: query.get("device")!,
          lease_generation: Number(query.get("generation")),
        }
      : { command_id: crypto.randomUUID(), purpose: "invigilator" },
  );
  try {
    room = await connectMedia(grant);
    room.on(RoomEvent.TrackSubscribed, (track) => {
      attach(track);
      events.push("subscribed:" + track.source);
    });
    room.on(RoomEvent.TrackUnsubscribed, detach);
    room.on(RoomEvent.Disconnected, () => {
      for (const track of remoteVideos.keys()) detach(track);
      status = "DISCONNECTED";
      events.push("disconnected");
    });
    for (const participant of room.remoteParticipants.values()) {
      for (const publication of participant.trackPublications.values()) {
        if (publication.track) attach(publication.track);
      }
    }
    if (student) {
      camera = synthetic(Track.Source.Camera, "#185ab4");
      screen = synthetic(Track.Source.ScreenShare, "#117344");
      await room.localParticipant.publishTrack(camera, {
        source: Track.Source.Camera,
      });
      await room.localParticipant.publishTrack(screen, {
        source: Track.Source.ScreenShare,
      });
    }
    status = "CONNECTED";
    events.push("connected");
  } catch (error) {
    await disconnect();
    throw error;
  }
  return { grantId: grant.id, status };
}

function snapshot() {
  return {
    status,
    grantId: grant?.id,
    participants: room?.remoteParticipants.size ?? 0,
    localSources: [
      ...(room?.localParticipant.trackPublications.values() ?? []),
    ].map((p) => p.source),
    videos: [...document.querySelectorAll("video")].map((video) => ({
      source: video.dataset.source,
      width: video.videoWidth,
      height: video.videoHeight,
      frames: video.getVideoPlaybackQuality().totalVideoFrames,
    })),
    events: [...events],
  };
}

const api = {
  connect,
  disconnect,
  snapshot,
  stopCamera: async () => {
    if (room && camera) await room.localParticipant.unpublishTrack(camera);
  },
};
Object.assign(window, { sprint25: api });

createRoot(document.getElementById("root")!).render(
  <main style={{ fontFamily: "sans-serif", padding: 24 }}>
    <h1>Sprint 25 synthetic lifecycle fixture</h1>
    <p>
      Deterministic canvas video; no physical camera, microphone or model
      inference.
    </p>
    <p>{student ? "Student publisher" : "Authorized invigilator"}</p>
    <button onClick={() => void connect()}>Connect synthetic video</button>
    <button onClick={() => void disconnect()}>Disconnect and release</button>
    <div id="videos" />
    {!student && <AIObservationPanel attemptId={attempt} />}
  </main>,
);
