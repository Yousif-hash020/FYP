import { useContext, useEffect, useRef, useState } from "react";
import { AuthContext } from "../context/AuthContext";
import type { AuthorizationContext } from "../services/authorizationService";
import {
  recording,
  recordingCommand,
  evidenceSegments,
  replaySegment,
  type Recording,
  type Segment,
  type Replay,
} from "../services/evidenceService";
import { apiErrorMessage } from "../services/httpClient";

const input = "w-full bg-black border border-white/20 p-3 text-white";
const button =
  "glass-button border border-white/20 px-4 py-2 disabled:opacity-40";

export default function EvidenceReview() {
  const auth = useContext(AuthContext);
  const context = auth.authorization as AuthorizationContext | null;
  const [id, setId] = useState(
    new URLSearchParams(window.location.search).get("recording") ?? "",
  );
  const [row, setRow] = useState<Recording | null>(null);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  const canReview =
    row &&
    context?.assignments.some(
      (assignment) =>
        assignment.role === "reviewer" &&
        ((assignment.scope_type === "exam" &&
          assignment.scope_id === row.exam_id) ||
          (assignment.scope_type === "attempt" &&
            assignment.scope_id === row.attempt_id)),
    );
  const canManage =
    row &&
    context?.assignments.some(
      (assignment) =>
        (assignment.role === "university_admin" ||
          assignment.role === "exam_admin") &&
        (assignment.scope_type === "institution" ||
          assignment.scope_id === row.exam_id),
    );
  useEffect(
    () => () => {
      generation.current += 1;
    },
    [],
  );
  useEffect(() => {
    if (!replay) return;
    const timeout = setTimeout(
      () => setReplay(null),
      Math.max(0, Date.parse(replay.expires_at) - Date.now()),
    );
    return () => clearTimeout(timeout);
  }, [replay]);
  useEffect(() => {
    if (!canReview) setReplay(null);
  }, [canReview]);
  async function load() {
    const active = ++generation.current;
    setBusy(true);
    setRow(null);
    setSegments([]);
    setReplay(null);
    setError("");
    try {
      const value = await recording(id.trim());
      if (active === generation.current) setRow(value);
    } catch (e) {
      if (active === generation.current) setError(apiErrorMessage(e));
    } finally {
      if (active === generation.current) setBusy(false);
    }
  }
  async function operation(action: "hold" | "delete") {
    if (!row) return;
    setBusy(true);
    setReplay(null);
    try {
      setRow(await recordingCommand(row, action, !row.legal_hold));
      setError("");
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-6 max-w-5xl">
      <header>
        <h1 className="text-3xl font-semibold">Recording evidence</h1>
        <p className="text-white/65 mt-2">
          Review recorded sources within your assigned scope. Capture integrity
          does not establish source authenticity or misconduct.
        </p>
      </header>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void load();
        }}
        className="flex flex-wrap gap-3"
      >
        <label className="flex-1 min-w-48">
          Recording ID
          <input
            className={input}
            required
            value={id}
            maxLength={36}
            pattern="[0-9a-fA-F-]{36}"
            onChange={(event) => setId(event.target.value)}
          />
        </label>
        <button className={button} disabled={busy}>
          Load evidence
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {row && (
        <section
          aria-label="Recording detail"
          className="glass-panel p-5 space-y-3"
        >
          <h2 className="text-xl font-semibold">
            {row.source.replace("_share", "")} recording
          </h2>
          <p role="status">
            {row.state} · {row.segment_count} segment(s)
          </p>
          <p className="break-all">Attempt {row.attempt_id}</p>
          <p>
            Retain until {new Date(row.retention_until).toLocaleString()} ·
            Legal hold: {row.legal_hold ? "Active" : "None"}
          </p>
          <p>Source authenticity: not attested · Analysis: not analyzed</p>
          {row.error_code && <p>{row.error_code}</p>}
          {canManage && (
            <div className="flex gap-3 flex-wrap">
              <button
                className={button}
                disabled={busy || ["DELETING", "DELETED"].includes(row.state)}
                onClick={() => {
                  void operation("hold");
                }}
              >
                {row.legal_hold ? "Release legal hold" : "Place legal hold"}
              </button>
              <button
                className={button}
                disabled={
                  busy ||
                  row.legal_hold ||
                  Date.parse(row.retention_until) > Date.now() ||
                  !["COMPLETE", "PARTIAL", "FAILED"].includes(row.state)
                }
                onClick={() => {
                  if (
                    window.confirm(
                      "Permanently delete this expired recording and its retained evidence? This cannot be undone.",
                    )
                  )
                    void operation("delete");
                }}
              >
                Delete expired evidence
              </button>
            </div>
          )}
          {canReview && (
            <button
              className={button}
              disabled={
                busy ||
                row.source === "retired" ||
                !["COMPLETE", "PARTIAL"].includes(row.state)
              }
              onClick={async () => {
                setBusy(true);
                setReplay(null);
                try {
                  setSegments(await evidenceSegments(row.id));
                  setError("");
                } catch (e) {
                  setSegments([]);
                  setError(apiErrorMessage(e));
                } finally {
                  setBusy(false);
                }
              }}
            >
              Load playable segments
            </button>
          )}
          <ul className="space-y-3">
            {segments.map((segment) => (
              <li
                key={segment.id}
                className="border border-white/10 p-3 space-y-2"
              >
                <p>
                  {(segment.end_ms / 1000).toFixed(1)} seconds ·{" "}
                  {(segment.bytes / 1024).toFixed(1)} KB · Captured{" "}
                  {new Date(segment.captured_at).toLocaleString()}
                </p>
                <p className="break-all text-sm text-white/65">
                  SHA-256 {segment.sha256}
                </p>
                <button
                  className={button}
                  disabled={busy || !canReview}
                  onClick={async () => {
                    setBusy(true);
                    setReplay(null);
                    try {
                      setReplay(await replaySegment(row.id, segment.id));
                      setError("");
                    } catch (e) {
                      setError(apiErrorMessage(e));
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Play verified segment
                </button>
              </li>
            ))}
          </ul>
          {replay && (
            <div className="space-y-2">
              <video
                key={replay.id}
                src={replay.path}
                controls
                muted
                autoPlay
                className="w-full max-h-96 bg-black"
                aria-label="Verified recording replay"
                onError={() =>
                  setError(
                    "Replay is unavailable or its authorization expired.",
                  )
                }
              />
              <button className={button} onClick={() => setReplay(null)}>
                Stop replay
              </button>
              <p>
                Replay authorization expires at{" "}
                {new Date(replay.expires_at).toLocaleTimeString()}.
              </p>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
