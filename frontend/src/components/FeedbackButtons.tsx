import { useState } from "react";
import { api } from "../api";
import { Feedback, REASONS, Stage } from "../types";

interface FeedbackResult {
  feedback: Feedback | null;
  reasons: string[];
  stage: Stage | null;
}

interface Props {
  jobId: string;
  feedback: Feedback | null;
  reasons: string[];
  // stage is set when the decision also moved the job in the pipeline (👎 discards it).
  onChange: (feedback: Feedback | null, reasons: string[], stage?: Stage) => void;
  showReasons?: boolean;
}

// 👍 / 👎 toggles plus optional reason chips. Reasons refine a decision (they
// teach the learning module *what* you liked or disliked) and never change it.
export function FeedbackButtons({ jobId, feedback, reasons, onChange, showReasons = true }: Props) {
  const [busy, setBusy] = useState(false);

  async function save(next: Feedback | null, nextReasons: string[]) {
    setBusy(true);
    try {
      const result = await api<FeedbackResult>(`/api/feedback/${encodeURIComponent(jobId)}`, {
        method: "POST",
        body: JSON.stringify({ feedback: next, reasons: nextReasons }),
      });
      onChange(next, nextReasons, result.stage ?? undefined);
    } catch {
      window.alert("Could not save the feedback. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const toggle = (value: Feedback) => save(feedback === value ? null : value, []);
  const toggleReason = (reason: string) =>
    feedback &&
    save(feedback, reasons.includes(reason) ? reasons.filter((item) => item !== reason) : [...reasons, reason]);

  return (
    <div className="feedback" onClick={(event) => event.stopPropagation()}>
      <div className="feedback-buttons">
        <button
          type="button"
          disabled={busy}
          className={`fb fb-good ${feedback === "INTERESTING" ? "active" : ""}`}
          onClick={() => toggle("INTERESTING")}
          title="Interesting"
        >
          👍
        </button>
        <button
          type="button"
          disabled={busy}
          className={`fb fb-bad ${feedback === "NOT_INTERESTING" ? "active" : ""}`}
          onClick={() => toggle("NOT_INTERESTING")}
          title="Not interesting"
        >
          👎
        </button>
      </div>
      {showReasons && feedback && (
        <div className="chips">
          <span className="muted small">Why?</span>
          {REASONS[feedback].map((reason) => (
            <button
              key={reason.value}
              type="button"
              disabled={busy}
              className={`chip ${reasons.includes(reason.value) ? "active" : ""}`}
              onClick={() => toggleReason(reason.value)}
            >
              {reason.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
