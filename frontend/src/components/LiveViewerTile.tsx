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

const button = "np-btn disabled:opacity-40";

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
      className="w-full aspect-video object-contain bg-[#080B14]"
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
      className="np-card overflow-hidden min-w-0"
    >
      <div className="p-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-mono text-[14px] font-semibold text-[#F1F5F9] break-all">
          Student {attempt.student_id.slice(0, 8)}
        </h2>
        <span
          role="status"
          aria-label="Media connection"
          className={`np-badge ${
            snapshot.state === "LIVE" ? "np-badge-success" : "np-badge-warning"
          }`}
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
      <div className="relative bg-[#080B14]">
        <RemoteVideo
          track={video?.muted ? undefined : video?.track}
          label={`${source === "camera" ? "Camera" : "Screen"} preview for student ${attempt.student_id.slice(0, 8)}`}
        />
        {(!video?.track || video.muted) && (
          <p className="absolute inset-0 flex items-center justify-center text-[14px] text-[#B8C4D6]">
            {sourceState(source)}
          </p>
        )}
      </div>
      <div className="p-4 text-[14px] text-[#B8C4D6] space-y-2">
        <p>
          Camera: {sourceState("camera")} · Screen:{" "}
          {sourceState("screen_share")}
        </p>
        <p>Connection quality: {snapshot.quality}</p>
        <p>{snapshot.message}</p>
        {fullscreenError && <p role="alert" className="text-[#F87171]">{fullscreenError}</p>}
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
