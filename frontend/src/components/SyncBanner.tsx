import { useEffect, useState } from "react";
import { useSync } from "../syncStatus";

const FINISHED_VISIBLE_MS = 10000;

// Top-of-page Gmail sync feedback: progress while running, then a result.
export function SyncBanner() {
  const { status, sawRunning } = useSync();
  const [dismissed, setDismissed] = useState<string | null>(null);
  const state = status?.state;
  // A new run (or a different outcome) must show again even after a dismissal.
  const token = status ? `${status.state}:${status.message}` : "";

  useEffect(() => {
    if (state !== "finished") return;
    const timer = window.setTimeout(() => setDismissed(token), FINISHED_VISIBLE_MS);
    return () => window.clearTimeout(timer);
  }, [state, token]);

  if (!status || status.state === "idle" || dismissed === token) return null;
  if (status.state === "finished" && !sawRunning) return null;

  if (status.state === "running") {
    const percent = status.total > 0 ? Math.round((status.done / status.total) * 100) : null;
    return (
      <div className="sync-banner" role="status">
        <div className="sync-banner-row">
          <strong>Syncing Gmail</strong>
          <span className="grow">
            {status.total > 0 ? `${status.done}/${status.total} emails · ` : ""}
            {status.new_jobs} new job(s) found
            {status.total === 0 && " · reading your inbox..."}
          </span>
          {percent !== null && <strong>{percent}%</strong>}
        </div>
        <div className="progress">
          <div className={`progress-bar ${percent === null ? "indeterminate" : ""}`} style={percent === null ? undefined : { width: `${percent}%` }} />
        </div>
      </div>
    );
  }

  return (
    <div className={`sync-banner ${status.state}`} role="status">
      <div className="sync-banner-row">
        <span className="grow">{status.message}</span>
        <button type="button" className="icon-button" aria-label="Dismiss" onClick={() => setDismissed(token)}>
          ×
        </button>
      </div>
    </div>
  );
}
