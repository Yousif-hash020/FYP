import { useEffect, useState } from "react";
import {
  latestObservation,
  type FrameObservation,
} from "../services/observationService";

export default function AIObservationPanel({
  attemptId,
}: {
  attemptId: string;
}) {
  const [frame, setFrame] = useState<FrameObservation | null>(null);
  const [state, setState] = useState("Loading observations…");
  useEffect(() => {
    let controller: AbortController | null = null;
    let busy = false;
    let disposed = false;
    setFrame(null);
    setState("Loading observations…");
    const refresh = async () => {
      if (busy || disposed || document.hidden) return;
      busy = true;
      controller = new AbortController();
      try {
        const result = await latestObservation(attemptId, controller.signal);
        if (disposed || controller.signal.aborted) return;
        setFrame(result);
        setState(
          result ? "Stored AI observation" : "No AI observations received",
        );
      } catch {
        if (disposed || controller.signal.aborted) return;
        setFrame(null);
        setState("AI observations unavailable");
      } finally {
        busy = false;
      }
    };
    const visibility = () => {
      if (document.hidden) {
        controller?.abort();
        setFrame(null);
        setState("Observation updates paused");
      } else void refresh();
    };
    void refresh();
    const timer = setInterval(() => void refresh(), 5000);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      disposed = true;
      controller?.abort();
      clearInterval(timer);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [attemptId]);
  const available = (name: "phone" | "person" | "head_pose") =>
    frame?.status === "OBSERVED" &&
    (Object.keys(frame.capabilities ?? {}).length === 0 ||
      frame.capabilities?.[name] === "OBSERVED");
  const phones = frame?.objects.filter((item) => item.label === "phone") ?? [];
  return (
    <section
      aria-label="AI observations"
      className="border-t border-[#303D52] p-4 text-[14px] space-y-2.5"
    >
      <p role="status" aria-label="AI observation state" className="font-medium text-[#F1F5F9]">
        {state}
      </p>
      <dl className="grid grid-cols-2 gap-2.5 text-[#B8C4D6]">
        <dt className="text-[#94A3B8]">Phone</dt>
        <dd>
          {available("phone")
            ? phones.length
              ? "Phone observed · ownership unknown"
              : "No phone observed"
            : "Unknown · analysis unavailable"}
        </dd>
        <dt className="text-[#94A3B8]">People</dt>
        <dd>
          {available("person")
            ? `${frame?.person_count} observed`
            : "Unknown · analysis unavailable"}
        </dd>
        <dt className="text-[#94A3B8]">Head orientation</dt>
        <dd>
          {available("head_pose") && frame?.pose
            ? frame.pose.gaze
            : "Unknown · unvalidated or unavailable"}
        </dd>
      </dl>
      {frame && (
        <p className="text-[13px] text-[#94A3B8]">
          Media time:{" "}
          {((frame.pts * frame.timebase_num) / frame.timebase_den).toFixed(2)}s.{" "}
          This stored observation does not establish current stream activity.
        </p>
      )}
      <p className="text-[13px] text-[#94A3B8]">
        AI observations require human review and do not establish misconduct.
      </p>
    </section>
  );
}
