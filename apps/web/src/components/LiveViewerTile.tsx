import { useEffect, useRef, useState } from "react";
import type { RemoteTrack } from "livekit-client";
import {
  browserViewerDependencies,
  LiveViewer,
  type ViewerSnapshot,
} from "../services/liveViewer";
import type { Attempt } from "../services/attemptService";
import LiveRequestsPanel from "./LiveRequestsPanel";
import RecordingPanel from "./RecordingPanel";
import AIObservationPanel from "./AIObservationPanel";

const button =
  "glass-button border border-white/20 px-3 py-2 text-sm disabled:opacity-40";

function RemoteVideo({ track, label }: { track?: RemoteTrack; label: string }) {
  const element = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const video = element.current;
    if (!track || !video) return;
    track.attach(video);
    return () => {
      track.detach(video);
      video.srcObject = null;
    };
  }, [track]);
  return (
    <video
      ref={element}
      aria-label={label}
      autoPlay
      playsInline
      muted
      className="w-full aspect-video object-contain bg-black"
    />
  );
}

export default function LiveViewerTile({
  attempt,
  lowBandwidth,
  onClose,
}: {
  attempt: Attempt;
  lowBandwidth: boolean;
  onClose(): void;
}) {
  const container = useRef<HTMLElement>(null);
  const viewer = useRef<LiveViewer | null>(null);
  const [source, setSource] = useState<"camera" | "screen_share">("camera");
  const [snapshot, setSnapshot] = useState<ViewerSnapshot>({
    state: "OFF",
    message: "",
    quality: "Unknown",
    tracks: [],
  });
  const [fullscreenError, setFullscreenError] = useState("");
  useEffect(() => {
    const controller = new LiveViewer(attempt.id, browserViewerDependencies());
    viewer.current = controller;
    const unsubscribe = controller.subscribe(setSnapshot);
    void controller.start();
    return () => {
      unsubscribe();
      viewer.current = null;
      void controller.stop();
    };
  }, [attempt.id]);
  useEffect(() => {
    viewer.current?.setLowBandwidth(lowBandwidth);
  }, [lowBandwidth]);
  const video = snapshot.tracks.find((track) => track.source === source);
  const sourceState = (kind: string) => {
    const publication = snapshot.tracks.find((track) => track.source === kind);
    if (!publication) return "Not published";
    if (publication.muted) return "Muted";
    return publication.subscribed
      ? publication.streamState
      : "Waiting for subscription";
  };
  return (
    <section
      ref={container}
      aria-label={`Live attempt ${attempt.id}`}
      className="glass-panel bg-black border border-white/20 overflow-hidden min-w-0"
    >
      <div className="p-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-mono text-sm break-all">
          Student {attempt.student_id.slice(0, 8)}
        </h2>
        <span
          role="status"
          aria-label="Media connection"
          className={
            snapshot.state === "LIVE" ? "text-green-300" : "text-amber-300"
          }
        >
          {snapshot.state}
        </span>
      </div>
      <div className="flex flex-wrap gap-2 px-4 pb-3">
        <button
          className={button}
          aria-pressed={source === "camera"}
          onClick={() => setSource("camera")}
        >
          Camera
        </button>
        <button
          className={button}
          aria-pressed={source === "screen_share"}
          onClick={() => setSource("screen_share")}
        >
          Screen
        </button>
        <button
          className={button}
          onClick={async () => {
            try {
              if (document.fullscreenElement === container.current)
                await document.exitFullscreen();
              else await container.current?.requestFullscreen();
              setFullscreenError("");
            } catch {
              setFullscreenError("Full screen is unavailable in this browser.");
            }
          }}
        >
          Full screen
        </button>
        <button className={button} onClick={onClose}>
          Close viewer
        </button>
      </div>
      <div className="relative bg-black">
        <RemoteVideo
          track={video?.muted ? undefined : video?.track}
          label={`${source === "camera" ? "Camera" : "Screen"} preview for student ${attempt.student_id.slice(0, 8)}`}
        />
        {(!video?.track || video.muted) && (
          <p className="absolute inset-0 flex items-center justify-center text-white/70">
            {sourceState(source)}
          </p>
        )}
      </div>
      <div className="p-4 text-sm text-white/75 space-y-2">
        <p>
          Camera: {sourceState("camera")} · Screen:{" "}
          {sourceState("screen_share")}
        </p>
        <p>Connection quality: {snapshot.quality}</p>
        <p>{snapshot.message}</p>
        {fullscreenError && <p role="alert">{fullscreenError}</p>}
      </div>
      <AIObservationPanel key={`ai-${attempt.id}`} attemptId={attempt.id} />
      <LiveRequestsPanel key={attempt.id} attempt={attempt} staff />
      <RecordingPanel
        key={`recording-${attempt.id}`}
        attempt={attempt}
        student={false}
        canRecord
      />
    </section>
  );
}
