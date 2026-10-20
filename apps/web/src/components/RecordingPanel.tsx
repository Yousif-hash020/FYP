import { useEffect, useState } from "react";
import type { Attempt } from "../services/attemptService";
import {
  recordingList,
  recordingStatus,
  startRecording,
  recordingCommand,
  type Recording,
  type Notice,
} from "../services/evidenceService";
import { apiErrorMessage } from "../services/httpClient";

export default function RecordingPanel({
  attempt,
  student,
  canRecord = false,
}: {
  attempt: Attempt;
  student: boolean;
  canRecord?: boolean;
}) {
  const [rows, setRows] = useState<Recording[]>([]);
  const [notices, setNotices] = useState<Notice[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const enabled = attempt.exam.policy.recording_allowed;
  useEffect(() => {
    if (!enabled) return;
    let live = true;
    const refresh = async () => {
      try {
        if (student) {
          const values = await recordingStatus(attempt.id);
          if (live) setNotices(values);
        } else {
          const values = await recordingList(attempt.id, attempt.exam.id);
          if (live) setRows(values);
        }
        if (live) setError("");
      } catch (e) {
        if (live) {
          setRows([]);
          setNotices([]);
          setError(apiErrorMessage(e));
        }
      }
    };
    void refresh();
    const interval = setInterval(() => {
      void refresh();
    }, 5000);
    return () => {
      live = false;
      clearInterval(interval);
    };
  }, [attempt.id, attempt.exam.id, enabled, student]);
  if (!enabled) return null;
  async function start(source: Recording["source"]) {
    setBusy(true);
    try {
      const row = await startRecording(
        attempt.id,
        attempt.current_policy_version,
        source,
      );
      setRows((values) => [
        row,
        ...values.filter((value) => value.id !== row.id),
      ]);
      setError("");
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section
      aria-label="Recording"
      className="border border-amber-400/30 p-4 space-y-3"
    >
      <h3 className="font-semibold">Disclosed recording</h3>
      {student ? (
        <p role="status">
          {error
            ? "Recording status unavailable"
            : notices.length
              ? notices
                  .map((notice) => `${notice.source}: ${notice.state}`)
                  .join(" · ")
              : "No active recording reported"}
        </p>
      ) : (
        <>
          <p>
            Each request records up to 20 seconds of one published source.
            Missing or interrupted media is reported.
          </p>
          {canRecord &&
            (["camera", "microphone", "screen_share"] as const).map(
              (source) => {
                const allowed =
                  source === "camera"
                    ? attempt.exam.policy.camera_required
                    : source === "microphone"
                      ? attempt.exam.policy.microphone_required
                      : attempt.exam.policy.screen_required;
                return (
                  allowed && (
                    <button
                      key={source}
                      className="glass-button px-3 py-2 border border-white/20"
                      disabled={
                        busy ||
                        attempt.effective_state !== "ACTIVE" ||
                        !attempt.acknowledgement_current ||
                        rows.some(
                          (row) =>
                            row.source === source &&
                            ["REQUESTED", "RECORDING"].includes(row.state),
                        )
                      }
                      onClick={() => {
                        void start(source);
                      }}
                    >
                      Record {source.replace("_share", "")}
                    </button>
                  )
                );
              },
            )}
          <ul className="space-y-2">
            {rows.map((row) => (
              <li key={row.id}>
                <a
                  href={`/app/evidence?recording=${encodeURIComponent(row.id)}`}
                  className="underline"
                >
                  {row.source}: {row.state}
                </a>
                {canRecord &&
                  ["REQUESTED", "RECORDING"].includes(row.state) && (
                    <button
                      className="glass-button ml-3 px-3 py-2"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          const updated = await recordingCommand(row, "stop");
                          setRows((values) =>
                            values.map((value) =>
                              value.id === row.id ? updated : value,
                            ),
                          );
                        } catch (e) {
                          setError(apiErrorMessage(e));
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Stop recording
                    </button>
                  )}
              </li>
            ))}
          </ul>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
