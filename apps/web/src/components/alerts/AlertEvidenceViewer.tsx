import React from "react";
import { Camera, FileText, Lock, ShieldCheck, X } from "lucide-react";
import type { AlertEvidence } from "../../services/alertsService";

export function AlertEvidenceViewer({
  evidenceList,
  onClose,
}: {
  evidenceList: AlertEvidence[];
  onClose: () => void;
}) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Secure Evidence Inspector"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4"
    >
      <div className="glass-panel w-full max-w-2xl border border-white/20 bg-zinc-950 p-6 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto">
        <header className="flex items-center justify-between border-b border-white/10 pb-3">
          <div className="flex items-center gap-2">
            <Lock className="h-5 w-5 text-amber-400" />
            <h2 className="text-lg font-bold uppercase tracking-wider text-white">
              Authorized Evidence Records ({evidenceList.length})
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 hover:bg-white/10 rounded-sm text-white/70 hover:text-white"
            aria-label="Close evidence viewer"
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        {evidenceList.length === 0 ? (
          <p className="p-4 text-center text-sm text-white/50 italic border border-white/10">
            No attached evidence records for this alert.
          </p>
        ) : (
          <div className="space-y-4">
            {evidenceList.map((item, idx) => (
              <div
                key={item.id || idx}
                className="border border-white/15 bg-black/50 p-4 space-y-2 rounded-sm"
              >
                <div className="flex items-center justify-between text-xs text-white/60">
                  <span className="flex items-center gap-1 font-semibold uppercase text-cyan-300">
                    <Camera className="h-3.5 w-3.5" /> {item.evidence_type}
                  </span>
                  <span>Captured: {new Date(item.captured_at).toLocaleString()}</span>
                </div>

                <div className="text-xs font-mono text-white/80 bg-zinc-900 border border-white/10 p-2 break-all">
                  Ref: {item.storage_ref}
                </div>

                {item.confidence !== undefined && item.confidence !== null && (
                  <div className="text-xs text-white/80">
                    Detection Confidence:{" "}
                    <span className="font-bold text-amber-300">
                      {(item.confidence * 100).toFixed(1)}%
                    </span>
                  </div>
                )}

                {item.media_url && (
                  <div className="pt-2">
                    <span className="inline-flex items-center gap-1 text-xs text-emerald-400 border border-emerald-500/40 px-2 py-1 bg-emerald-950/40">
                      <ShieldCheck className="h-3 w-3" /> Tokenized Authorized Access URL Protected
                    </span>
                  </div>
                )}

                {item.metadata && Object.keys(item.metadata).length > 0 && (
                  <details className="text-xs pt-1">
                    <summary className="cursor-pointer text-white/50 hover:text-white">
                      View sensor telemetry & metadata
                    </summary>
                    <pre className="mt-2 p-2 bg-black/80 border border-white/10 text-white/70 overflow-x-auto text-[11px] font-mono">
                      {JSON.stringify(item.metadata, null, 2)}
                    </pre>
                  </details>
                )}
              </div>
            ))}
          </div>
        )}

        <footer className="flex justify-end pt-2 border-t border-white/10">
          <button
            onClick={onClose}
            className="border border-white/30 px-4 py-2 text-sm hover:bg-white/10 text-white"
          >
            Close
          </button>
        </footer>
      </div>
    </div>
  );
}
