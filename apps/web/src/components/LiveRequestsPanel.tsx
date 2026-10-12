import { useCallback, useEffect, useRef, useState } from "react";
import type { Attempt } from "../services/attemptService";
import {
  acknowledgeLiveRequest,
  listLiveRequests,
  sendLiveRequest,
  type LiveRequest,
  type LiveRequestBody,
} from "../services/liveRequestService";
import { apiErrorMessage } from "../services/httpClient";

const button =
  "glass-button border border-white/20 px-3 py-2 text-sm disabled:opacity-40";

export default function LiveRequestsPanel({
  attempt,
  staff,
}: {
  attempt: Attempt;
  staff: boolean;
}) {
  const enabled =
    attempt.exam.policy.live_requests_allowed === true &&
    attempt.effective_state === "ACTIVE" &&
    attempt.acknowledgement_current;
  const [items, setItems] = useState<LiveRequest[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [offset, setOffset] = useState(0);
  const generation = useRef(0);
  const writing = useRef(false);
  const pending = useRef<LiveRequestBody | null>(null);
  const refresh = useCallback(async () => {
    if (writing.current) return;
    const stamp = ++generation.current;
    try {
      const result = await listLiveRequests(attempt.id, offset);
      if (stamp === generation.current) setItems(result.items);
    } catch (err) {
      if (stamp === generation.current) {
        setItems([]);
        setError(apiErrorMessage(err));
      }
    }
  }, [attempt.id, offset]);
  useEffect(() => {
    if (!enabled) {
      generation.current += 1;
      setItems([]);
      return;
    }
    void refresh();
    const timer = setInterval(() => {
      void refresh();
    }, 20000);
    return () => {
      generation.current += 1;
      clearInterval(timer);
    };
  }, [enabled, refresh]);

  async function send(kind: LiveRequestBody["kind"]) {
    if (!enabled || !staff || writing.current || !message.trim()) return;
    writing.current = true;
    setBusy(true);
    setError("");
    const text = message.trim();
    if (
      !pending.current ||
      pending.current.kind !== kind ||
      pending.current.message !== text
    ) {
      pending.current = {
        command_id: crypto.randomUUID(),
        kind,
        message: text,
      };
    }
    const stamp = ++generation.current;
    try {
      const sent = await sendLiveRequest(attempt.id, pending.current);
      if (stamp !== generation.current) return;
      pending.current = null;
      setMessage("");
      setItems((rows) =>
        [sent, ...rows.filter((row) => row.id !== sent.id)].slice(0, 20),
      );
      setOffset(0);
    } catch (err) {
      if (stamp === generation.current) setError(apiErrorMessage(err));
    } finally {
      writing.current = false;
      setBusy(false);
    }
  }

  async function acknowledge(id: string) {
    if (!enabled || staff || writing.current) return;
    writing.current = true;
    setBusy(true);
    setError("");
    try {
      const acknowledged = await acknowledgeLiveRequest(attempt.id, id);
      setItems((rows) =>
        rows.map((row) => (row.id === id ? acknowledged : row)),
      );
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      writing.current = false;
      setBusy(false);
    }
  }

  if (!attempt.exam.policy.live_requests_allowed) return null;
  return (
    <section
      className="p-4 border-t border-white/20 space-y-3"
      aria-label="Invigilator requests"
    >
      <h3 className="font-bold">Invigilator requests</h3>
      <p className="text-sm text-white/70">
        Re-verification requests ask for supervised review. Acknowledging
        receipt does not verify identity.
      </p>
      {!enabled && <p>Requests are available during an active attempt.</p>}
      {staff && (
        <>
          <label className="block">
            Message or reason
            <textarea
              className="block mt-2 w-full bg-black border border-white/20 p-3"
              maxLength={500}
              value={message}
              disabled={!enabled || busy}
              onChange={(e) => setMessage(e.target.value)}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              className={button}
              disabled={!enabled || busy || !message.trim()}
              onClick={() => {
                void send("message");
              }}
            >
              Send message
            </button>
            <button
              className={button}
              disabled={!enabled || busy || !message.trim()}
              onClick={() => {
                void send("reverification");
              }}
            >
              Request re-verification
            </button>
          </div>
        </>
      )}
      {error && (
        <p role="alert" className="text-red-200">
          {error}
        </p>
      )}
      {items.map((notice) => (
        <article
          key={notice.id}
          className="border border-white/10 p-3 space-y-2"
        >
          <p className="text-sm font-bold">
            {notice.kind === "reverification"
              ? "Supervised review requested"
              : "Message"}{" "}
            ·{" "}
            {notice.acknowledged_at
              ? "Receipt acknowledged"
              : "Awaiting receipt"}
          </p>
          <p className="break-words">{notice.message}</p>
          {!staff && (
            <button
              className={button}
              disabled={busy || !enabled || !!notice.acknowledged_at}
              onClick={() => {
                void acknowledge(notice.id);
              }}
            >
              Acknowledge receipt
            </button>
          )}
        </article>
      ))}
      {enabled && (
        <nav className="flex gap-2" aria-label="Request pages">
          <button
            className={button}
            disabled={busy || offset === 0}
            onClick={() => setOffset(Math.max(0, offset - 20))}
          >
            Newer requests
          </button>
          <button
            className={button}
            disabled={busy || items.length < 20}
            onClick={() => setOffset(offset + 20)}
          >
            Older requests
          </button>
        </nav>
      )}
    </section>
  );
}
