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

const input = "np-input";
const button = "np-btn disabled:opacity-40";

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
    <div className="space-y-6 w-full max-w-5xl">
      <header>
        <h1 className="np-page-title">Recording evidence</h1>
        <p className="text-[#B8C4D6] text-[14px] mt-1.5">
          Review recorded sources within your assigned scope. Capture integrity
          does not establish source authenticity or misconduct.
        </p>
      </header>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void load();
        }}
        className="np-card p-5 flex flex-wrap items-end gap-3"
      >
        <label className="np-label flex-1 min-w-48">
          Recording ID
          <input
            className={input + " mt-1.5"}
            required
            value={id}
            maxLength={36}
            pattern="[0-9a-fA-F-]{36}"
            onChange={(event) => setId(event.target.value)}
          />
        </label>
        <button className="np-btn np-btn-primary" disabled={busy}>
          Load evidence
        </button>
      </form>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-400/35 bg-red-500/10 p-3.5 text-[14px] text-[#F87171]"
        >
          {error}
        </p>
      )}
      {row && (
        <section
          aria-label="Recording detail"
          className="np-card p-6 space-y-4"
        >
          <h2 className="np-section-title">
            {row.source.replace("_share", "")} recording
          </h2>
          <p role="status" className="text-[14px] font-medium text-[#60A5FA]">
            {row.state} · {row.segment_count} segment(s)
          </p>
          <p className="text-[13px] font-mono text-[#B8C4D6] break-all">Attempt {row.attempt_id}</p>
          <p className="text-[14px] text-[#F1F5F9]">
            Retain until {new Date(row.retention_until).toLocaleString()} ·
            Legal hold: {row.legal_hold ? "Active" : "None"}
          </p>
          <p className="text-[14px] text-[#94A3B8]">Source authenticity: not attested · Analysis: not analyzed</p>
          {row.error_code && <p className="text-[14px] text-[#F87171]">{row.error_code}</p>}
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
                className="np-btn np-btn-danger"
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
              className="np-btn np-btn-primary"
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
                className="rounded-lg border border-[#303D52] bg-[#101625] p-4 space-y-2"
              >
                <p className="text-[14px] text-[#F1F5F9]">
                  {(segment.end_ms / 1000).toFixed(1)} seconds ·{" "}
                  {(segment.bytes / 1024).toFixed(1)} KB · Captured{" "}
                  {new Date(segment.captured_at).toLocaleString()}
                </p>
                <p className="break-all text-[13px] font-mono text-[#94A3B8]">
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
            <div className="space-y-3">
              <video
                key={replay.id}
                src={replay.path}
                controls
                muted
                autoPlay
                className="w-full max-h-96 bg-[#080B14] rounded-lg border border-[#303D52]"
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
              <p className="text-[13px] text-[#94A3B8]">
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
