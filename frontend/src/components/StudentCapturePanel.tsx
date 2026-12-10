import { useEffect, useRef, useState } from "react";
import type { Attempt } from "../services/attemptService";
import {
  browserCaptureDependencies,
  StudentCapture,
  type CaptureSnapshot,
  type CaptureSource,
} from "../services/studentCapture";

const button = "np-btn disabled:opacity-40";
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
      className="w-full aspect-video bg-[#080B14] rounded-lg border border-[#303D52] object-contain"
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
      <label className="np-label block space-y-2">
        {label}
        <select
          aria-label={label}
          className="np-select"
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
      className="rounded-lg border border-[#303D52] bg-[#101625] p-5 space-y-4"
    >
      <h3 className="text-[16px] font-semibold text-[#F1F5F9]">Your camera and screen</h3>
      <p className="text-[14px] text-[#B8C4D6]">
        Only sources disclosed by the current policy are available during your
        active attempt on this device. Choose each source explicitly. Stop
        controls release its device. Screen sharing uses your browser picker and
        never restarts itself.
      </p>
      <p role="status" aria-live="polite" className="text-[14px] text-[#F1F5F9] font-medium">
        Connection: {state.transport}. {state.message}
      </p>
      <p className="text-[13px] text-[#94A3B8]">
        AI coverage: NOT_ANALYZED. Recording and identity verification are
        unavailable. Permission denial and network loss are not misconduct.
      </p>
      <div className="flex flex-wrap gap-3">
        <button className={button} onClick={() => void refreshDevices()}>
          Refresh device list
        </button>
        <button className="np-btn np-btn-danger" onClick={() => void controller.stopAll()}>
          Stop all capture
        </button>
      </div>
      {deviceError && <p role="alert" className="text-[14px] text-[#F87171]">{deviceError}</p>}
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="space-y-3">
          {selector("videoinput", "Camera device", camera, setCamera, "camera")}
          <p className="text-[14px] text-[#B8C4D6]">Camera: <strong className="text-[#F1F5F9]">{state.sources.camera}</strong></p>
          <div className="flex flex-wrap gap-3">
            <button
              className="np-btn np-btn-primary"
              disabled={
                !controller.allowed("camera") ||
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
          <p className="text-[14px] text-[#B8C4D6]">Screen: <strong className="text-[#F1F5F9]">{state.sources.screen_share}</strong></p>
          <div className="flex flex-wrap gap-3">
            <button
              className="np-btn np-btn-primary"
              disabled={
                !controller.allowed("screen_share") ||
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
        <p className="text-[14px] text-[#B8C4D6]">
          Supervised alternative selected. These standard capture sources are
          disabled; follow assigned staff instructions.
        </p>
      )}
      <p className="text-[13px] text-[#94A3B8]">
        To change a device, stop its source, select another device, then start
        it. A hidden device name does not prove a device is absent.
      </p>
    </section>
  );
}
