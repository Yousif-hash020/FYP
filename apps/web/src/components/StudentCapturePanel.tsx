import { useEffect, useRef, useState } from "react";
import type { Attempt } from "../services/attemptService";
import {
  browserCaptureDependencies,
  captureAllowed,
  StudentCapture,
  type CaptureSnapshot,
  type CaptureSource,
} from "../services/studentCapture";

const button =
  "glass-button border border-white/20 px-4 py-2 text-xs uppercase tracking-widest disabled:opacity-40";
function Preview({ stream, label }: { stream?: MediaStream; label: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const video = ref.current;
    if (video) {
      video.srcObject = stream ?? null;
      if (stream) void video.play().catch(() => undefined);
    }
    return () => {
      if (video) video.srcObject = null;
    };
  }, [stream]);
  return (
    <video
      ref={ref}
      aria-label={label}
      autoPlay
      muted
      playsInline
      className="w-full aspect-video bg-black border border-white/20 object-contain"
    />
  );
}

export default function StudentCapturePanel({
  attempt,
  deviceId,
  ownedLease,
}: {
  attempt: Attempt;
  deviceId: string;
  ownedLease: boolean;
}) {
  const [snapshot, setSnapshot] = useState<CaptureSnapshot>();
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [camera, setCamera] = useState("");
  const [deviceError, setDeviceError] = useState("");
  const [controller] = useState(
    () => new StudentCapture(browserCaptureDependencies(), setSnapshot),
  );
  useEffect(() => {
    controller.configure({ attempt, deviceId, ownedLease });
    setSnapshot(controller.snapshot());
  }, [controller, attempt, deviceId, ownedLease]);
  useEffect(
    () => () => {
      void controller.stopAll("Capture stopped because the page closed.");
    },
    [controller],
  );
  const state = snapshot ?? controller.snapshot();
  const context = { attempt, deviceId, ownedLease };
  async function refreshDevices() {
    try {
      setDevices(await controller.devices());
      setDeviceError("");
    } catch {
      setDeviceError(
        "Device list unavailable. Your browser may hide device names until you allow access.",
      );
    }
  }
  async function start(source: CaptureSource) {
    await controller.start(source, source === "camera" ? camera : undefined);
    await refreshDevices();
  }
  function selector(
    kind: "videoinput",
    label: string,
    value: string,
    change: (value: string) => void,
    source: CaptureSource,
  ) {
    return (
      <label className="block space-y-2">
        {label}
        <select
          aria-label={label}
          className="bg-black border border-white/20 p-3 w-full text-white"
          value={value}
          disabled={
            !!state.streams[source] || state.sources[source] === "REQUESTING"
          }
          onChange={(e) => change(e.target.value)}
        >
          <option value="">Browser default</option>
          {devices
            .filter((d) => d.kind === kind)
            .map((d, i) => (
              <option key={d.deviceId || i} value={d.deviceId}>
                {d.label || `${label} ${i + 1}`}
              </option>
            ))}
        </select>
      </label>
    );
  }
  return (
    <section
      aria-label="Student media capture"
      className="border border-white/20 p-4 space-y-4"
    >
      <h3 className="uppercase font-bold">Your camera and screen</h3>
      <p className="text-sm text-white/60">
        Only sources disclosed by the current policy are available during your
        active attempt on this device. Choose each source explicitly. Stop
        controls release its device. Screen sharing uses your browser picker and
        never restarts itself.
      </p>
      <p role="status" aria-live="polite">
        Connection: {state.transport}. {state.message}
      </p>
      <p className="text-sm text-white/60">
        AI coverage: NOT_ANALYZED. Recording and identity verification are
        unavailable. Permission denial and network loss are not misconduct.
      </p>
      <div className="flex flex-wrap gap-3">
        <button className={button} onClick={() => void refreshDevices()}>
          Refresh device list
        </button>
        <button className={button} onClick={() => void controller.stopAll()}>
          Stop all capture
        </button>
      </div>
      {deviceError && <p role="alert">{deviceError}</p>}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="space-y-3">
          {selector("videoinput", "Camera device", camera, setCamera, "camera")}
          <p>Camera: {state.sources.camera}</p>
          <div className="flex flex-wrap gap-3">
            <button
              className={button}
              disabled={
                !captureAllowed(context, "camera") ||
                !!state.streams.camera ||
                state.sources.camera === "REQUESTING"
              }
              onClick={() => void start("camera")}
            >
              Start camera
            </button>
            <button
              className={button}
              onClick={() => void controller.stop("camera")}
            >
              Stop camera
            </button>
          </div>
          <Preview stream={state.streams.camera} label="Local camera preview" />
        </div>
        <div className="space-y-3">
          <p>Screen: {state.sources.screen_share}</p>
          <div className="flex flex-wrap gap-3">
            <button
              className={button}
              disabled={
                !captureAllowed(context, "screen_share") ||
                !!state.streams.screen_share ||
                state.sources.screen_share === "REQUESTING"
              }
              onClick={() => void start("screen_share")}
            >
              Share screen
            </button>
            <button
              className={button}
              onClick={() => void controller.stop("screen_share")}
            >
              Stop screen sharing
            </button>
          </div>
          <Preview
            stream={state.streams.screen_share}
            label="Local screen preview"
          />
        </div>
      </div>
      {attempt.path === "supervised" && (
        <p>
          Supervised alternative selected. These standard capture sources are
          disabled; follow assigned staff instructions.
        </p>
      )}
      <p className="text-xs text-white/50">
        To change a device, stop its source, select another device, then start
        it. A hidden device name does not prove a device is absent.
      </p>
    </section>
  );
}
